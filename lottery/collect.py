"""
Texas Lottery scratch-off collector.

Pulls every currently-listed scratch ticket game from texaslottery.com and
writes a dated JSON snapshot to data/.  Snapshots are append-only history:
one file per day, never overwritten, so the analyzer can later show how a
game's economics decayed over time.

Two official sources are used and cross-checked:

  1. details.html_<id>.html  - per-game page. Carries the total number of
     tickets printed ("There are approximately N* tickets in X"), the
     overall odds, and the full prize ladder with claimed counts.
  2. scratchoff.csv          - all-levels export of prizes printed/claimed.
     Used purely to verify (1); the site publishes both from the same
     backend and they should agree.

The ticket count from (1) is the critical number: without it there is no
denominator, and every RTP figure is guesswork.
"""

import json
import os
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from html import unescape

BASE = "https://www.texaslottery.com"
INDEX = BASE + "/export/sites/lottery/Games/Scratch_Offs/index.html"
CSV = BASE + "/export/sites/lottery/Games/Scratch_Offs/scratchoff.csv"
ALL = BASE + "/export/sites/lottery/Games/Scratch_Offs/all.html"

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")

UA = "LotteryValueAnalyzer/1.0 (personal research; contact via repo owner)"
DELAY = 0.6  # be polite; ~80 pages at 0.6s is under a minute


def fetch(url, retries=3, allow_missing=False):
    """Return page text, or None for a 404 when allow_missing is set.

    The index links a couple of detail pages that no longer exist (the site
    lists 79 but the CSV export carries 77 live games), so a missing page is
    expected rather than fatal.
    """
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and allow_missing:
                return None
            if attempt == retries - 1:
                raise
            print("  retry %d for %s (%s)" % (attempt + 1, url, exc), file=sys.stderr)
            time.sleep(2 * (attempt + 1))
        except Exception as exc:
            if attempt == retries - 1:
                raise
            print("  retry %d for %s (%s)" % (attempt + 1, url, exc), file=sys.stderr)
            time.sleep(2 * (attempt + 1))


def flatten(raw):
    """Collapse HTML to pipe-delimited text so the tables can be regexed."""
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    t = re.sub(r"<[^>]+>", "|", t)
    t = unescape(t)
    return re.sub(r"[|\s]*\|[|\s]*", "|", t)


def num(s):
    return int(s.replace(",", "").replace("$", "").strip())


def parse_detail(raw):
    """Extract one game from its detail page. Returns None if unparseable."""
    t = flatten(raw)

    m = re.search(r"Game No\.\s*(\d+)\s*-\s*([^|]+)", t)
    if not m:
        return None
    game_no, name = int(m.group(1)), m.group(2).strip()

    m = re.search(r"approximately\s+([\d,]+)\*?\s+tickets", t)
    total_tickets = num(m.group(1)) if m else None

    m = re.search(r"[Oo]verall odds[^|]*?1 in ([\d.]+)", t)
    overall_odds = float(m.group(1)) if m else None

    m = re.search(r"Ticket Price[^|]*\|\s*\$?([\d.,]+)", t)
    price = float(m.group(1).replace(",", "")) if m else None

    m = re.search(r"Start Date[^|]*\|\s*([\d/]+)", t)
    start_date = m.group(1) if m else None

    # Prize ladder lives after the "No. Prizes Claimed" header as repeating
    # triples: $amount | printed | claimed  ("---" means zero claimed).
    prizes = []
    seg = t.split("No. Prizes Claimed", 1)
    if len(seg) == 2:
        for pm in re.finditer(
            r"\|\$([\d,]+)\|([\d,]+|---)\|([\d,]+|---)", seg[1]
        ):
            amount = num(pm.group(1))
            printed = 0 if pm.group(2) == "---" else num(pm.group(2))
            claimed = 0 if pm.group(3) == "---" else num(pm.group(3))
            if printed:
                prizes.append(
                    {"amount": amount, "printed": printed, "claimed": claimed}
                )
        # the table is followed by marketing copy ("$2,500,000 Top Prize!"),
        # so stop at the first non-monotonic amount
        cleaned = []
        for p in prizes:
            if cleaned and p["amount"] >= cleaned[-1]["amount"]:
                break
            cleaned.append(p)
        prizes = cleaned

    if not prizes or not total_tickets:
        return None

    return {
        "game_no": game_no,
        "name": name,
        "price": price,
        "start_date": start_date,
        "total_tickets": total_tickets,
        "overall_odds": overall_odds,
        "prizes": sorted(prizes, key=lambda p: -p["amount"]),
    }


def parse_price_table(raw):
    """{game_no: (start_date, price, closing)} from the Top Prizes Claimed page.

    Detail pages for games that have not gone on sale yet omit both the
    ticket price and the start date, so this listing is the authoritative
    source for those two fields across every game. The listing also marks
    games entering closing procedures with an asterisk, which matters: Texas
    keeps selling a game while it closes, including after every top prize
    has already been claimed.
    """
    t = flatten(raw)
    rows = re.findall(
        r"\|(\d{4})\|(\d{2}/\d{2}/\d{2})\|\$([\d,]+)\|([^|]*)\|", t
    )
    return {
        int(g): (d, float(p.replace(",", "")), "*" in flag)
        for g, d, p, flag in rows
    }


def parse_csv(text):
    """{game_no: {amount_or_TOTAL: (printed, claimed)}} plus price."""
    import csv as _csv

    out = {}
    rows = list(_csv.reader(text.splitlines()))
    for r in rows:
        if len(r) < 7 or not r[0].strip().isdigit():
            continue
        gno = int(r[0])
        g = out.setdefault(gno, {"name": r[1], "price": float(r[3]), "levels": {}})
        g["levels"][r[4]] = (num(r[5]), num(r[6]) if r[6].strip() else 0)
    return out


def collect():
    print("Fetching index ...")
    idx = fetch(INDEX)
    urls = sorted(
        set(
            re.findall(
                r'href="(/export/sites/lottery/Games/Scratch_Offs/details\.html_\d+\.html)"',
                idx,
            )
        )
    )
    print("  %d game detail pages listed" % len(urls))

    as_of = None
    m = re.search(r"Prizes Claimed as of ([A-Za-z]+ \d+, \d{4})", flatten(idx))
    if m:
        as_of = m.group(1)

    print("Fetching price/start-date listing ...")
    price_table = parse_price_table(fetch(ALL))
    print("  %d games listed with price and start date" % len(price_table))

    print("Fetching all-levels CSV ...")
    csv_text = fetch(CSV)
    m = re.search(r"as of (\d{2}/\d{2}/\d{4})", csv_text[:200])
    csv_as_of = m.group(1) if m else None
    csv_games = parse_csv(csv_text)

    games, failures, missing, ended = [], [], [], []
    for i, path in enumerate(urls, 1):
        raw = fetch(BASE + path, allow_missing=True)
        if raw is None:
            missing.append(path)
            print("  [%2d/%d] 404 (delisted) %s" % (i, len(urls), path))
            time.sleep(DELAY)
            continue
        g = parse_detail(raw)
        if g is None:
            failures.append(path)
            print("  [%2d/%d] UNPARSED %s" % (i, len(urls), path))
        else:
            g["source_url"] = BASE + path

            # the listing is authoritative for price and start date
            listed = price_table.get(g["game_no"])
            if listed:
                g["start_date"], g["price"], g["closing"] = listed
            else:
                # On its end-of-game date Texas takes a game off the listing
                # but can leave its detail link on the index for a while. It
                # is no longer sold, and it has no price, start date or
                # closing flag here, so treat it like any other ended game.
                ended.append({"game_no": g["game_no"], "name": g["name"]})
                print(
                    "  [%2d/%d] %-40s ENDED (off the listing), skipped"
                    % (i, len(urls), g["name"][:40])
                )
                time.sleep(DELAY)
                continue

            # cross-check prize counts against the CSV export
            ref = csv_games.get(g["game_no"])
            if ref:
                if g["price"] is None:
                    g["price"] = ref["price"]
                g["csv_agrees"] = _agrees(g, ref)
            else:
                # brand new games appear on the site before the CSV export
                # picks them up; nothing to cross-check against yet
                g["csv_agrees"] = None

            g["on_sale"] = _on_sale(g["start_date"])
            games.append(g)
            print(
                "  [%2d/%d] %-40s $%-4s %10s tickets  %s"
                % (
                    i,
                    len(urls),
                    g["name"][:40],
                    int(g["price"] or 0),
                    "{:,}".format(g["total_tickets"]),
                    "ok"
                    if g["csv_agrees"]
                    else ("not yet on sale" if not g["on_sale"] else "CSV MISMATCH"),
                )
            )
        time.sleep(DELAY)

    snapshot = {
        "source": "texaslottery.com",
        # Every game number the CSV carried at collection time. Some are games
        # that have dropped off the index but linger in the export; recording
        # them lets a client tell "expired, never scoreable" apart from
        # "launched after this build".
        "csv_games": sorted(csv_games.keys()),
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "prizes_claimed_as_of": as_of,
        "csv_as_of": csv_as_of,
        "game_count": len(games),
        "unparsed": failures,
        "missing_pages": missing,
        "ended": ended,
        "games": games,
    }

    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, "snapshot_%s.json" % date.today().isoformat())
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=1)
    latest = os.path.join(DATA, "latest.json")
    with open(latest, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=1)

    print("\nWrote %s (%d games, %d unparsed)" % (path, len(games), len(failures)))
    return snapshot


def _on_sale(start_date):
    """Has this game actually reached retail yet? mm/dd/yy in the listing."""
    if not start_date:
        return True
    try:
        return datetime.strptime(start_date, "%m/%d/%y").date() <= date.today()
    except ValueError:
        return True


def _agrees(game, ref):
    """Do the detail-page prize counts match the CSV export?"""
    lvls = ref["levels"]
    for p in game["prizes"]:
        key = str(p["amount"])
        if key in lvls and lvls[key][0] != p["printed"]:
            return False
    return True


if __name__ == "__main__":
    collect()
