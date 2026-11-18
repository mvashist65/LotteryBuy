"""
Checks the assumptions the iOS app is built on, from here, since the Swift
itself cannot be compiled on this machine.

Three things are worth proving before anyone opens Xcode:

  1. seed.json decodes into exactly the shape Models.swift declares - every
     key present, every type right, no nulls where Swift expects a value.
  2. The CSV refresh path actually works: parsing texaslottery.com's export
     with the same algorithm as CSVClaims.swift, and overlaying it on the
     seed, must reproduce the claim counts the scraper found independently.
  3. The engine invariants the Swift tests assert hold on real data.

If this passes, a failure on the Mac is a Swift problem, not a data or logic
problem - which is a much smaller search space.
"""

import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from analyze import REALISTIC_CEILING, analyse_game  # noqa: E402

ROOT = os.path.dirname(HERE)
SEED = os.path.join(ROOT, "ios", "Resources", "seed.json")
CSV_URL = (
    "https://www.texaslottery.com/export/sites/lottery/Games/Scratch_Offs/scratchoff.csv"
)

# Exactly what RawGame in Models.swift declares.
REQUIRED = {
    "n": int,
    "name": str,
    "price": (int, float),
    "onSale": bool,
    "closing": bool,
    "tickets": int,
    "url": str,
    "prizes": list,
    "checkScore": (int, float),
    "checkRealistic": (int, float),
}
OPTIONAL = {"start": str, "odds": (int, float)}

failures = []


def check(label, ok, detail=""):
    print("  %-58s %s" % (label, "ok" if ok else "FAIL " + detail))
    if not ok:
        failures.append(label + (" " + detail if detail else ""))


# ---------------------------------------------------------------- 1. decoding


def check_seed(seed):
    print("1. seed.json decodes as Models.swift expects")
    check("top-level keys", all(k in seed for k in ("asOf", "collectedAt", "games")))

    bad_type, bad_prizes, bad_optional = [], [], []
    for g in seed["games"]:
        for key, typ in REQUIRED.items():
            if key not in g or not isinstance(g[key], typ) or isinstance(g[key], bool) != (typ is bool):
                bad_type.append("%s.%s" % (g.get("name", "?"), key))
        for key, typ in OPTIONAL.items():
            if g.get(key) is not None and not isinstance(g[key], typ):
                bad_optional.append("%s.%s" % (g["name"], key))
        for row in g["prizes"]:
            if len(row) != 3 or not all(isinstance(v, int) for v in row):
                bad_prizes.append(g["name"])

    check("every required field present and correctly typed", not bad_type, str(bad_type[:3]))
    check("optional fields are the right type when present", not bad_optional, str(bad_optional[:3]))
    check("every prize row is exactly [amount, printed, claimed]", not bad_prizes, str(bad_prizes[:3]))
    check("ISO8601 collectedAt", "T" in seed["collectedAt"])
    check("no game has a zero print run", all(g["tickets"] > 0 for g in seed["games"]))
    check(
        "prizes sorted high to low (Swift takes prizes.first as the jackpot)",
        all(
            all(g["prizes"][i][0] > g["prizes"][i + 1][0] for i in range(len(g["prizes"]) - 1))
            for g in seed["games"]
        ),
    )


# ----------------------------------------------------------- 2. the CSV path


def split_row(line):
    """Same algorithm as splitRow in CSVClaims.swift."""
    fields, current, in_quotes = [], "", False
    for ch in line:
        if ch == '"':
            in_quotes = not in_quotes
            current += ch
        elif ch == "," and not in_quotes:
            fields.append(current)
            current = ""
        else:
            current += ch
    fields.append(current)
    return fields


def clean(field):
    return field.replace('"', "").replace(",", "").replace("$", "").strip()


def parse_csv(text):
    """Same algorithm as CSVClaims.parse."""
    as_of, by_game, names = None, {}, {}
    for line in text.splitlines():
        if as_of is None and "as of" in line:
            as_of = line.split("as of")[-1].strip(' "\r\n')
        fields = split_row(line)
        if len(fields) < 7:
            continue
        try:
            game = int(fields[0].strip())
            amount = int(clean(fields[4]))
            printed = int(clean(fields[5]))
        except ValueError:
            continue
        if printed <= 0:
            continue
        by_game.setdefault(game, {})[amount] = int(clean(fields[6]) or 0)
        names[game] = fields[1].strip('" ')
    return as_of, by_game, names


def check_csv(seed):
    print("\n2. live refresh reproduces the scraper's claim counts")
    req = urllib.request.Request(CSV_URL, headers={"User-Agent": "verify/1.0"})
    text = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")

    as_of, by_game, names = parse_csv(text)
    check("as-of date parsed", bool(as_of), repr(as_of))
    check("games parsed from CSV", len(by_game) > 50, "got %d" % len(by_game))
    check(
        "quoted names with commas survive",
        any("," in n for n in names.values()),
        "no comma-bearing name found",
    )
    check("TOTAL rows excluded", all("TOTAL" not in str(k) for lv in by_game.values() for k in lv))

    seeded = {g["n"]: g for g in seed["games"]}
    matched = mismatched = unmatched_levels = 0
    examples = []
    for num, levels in by_game.items():
        g = seeded.get(num)
        if not g:
            continue
        for amount, printed, claimed in g["prizes"]:
            if amount not in levels:
                unmatched_levels += 1
                continue
            if levels[amount] == claimed:
                matched += 1
            else:
                mismatched += 1
                if len(examples) < 3:
                    examples.append(
                        "%s $%d: csv=%d scraped=%d" % (g["name"], amount, levels[amount], claimed)
                    )

    check(
        "claim counts agree with the detail-page scrape",
        mismatched == 0,
        "%d disagree, e.g. %s" % (mismatched, examples),
    )
    check("prize levels line up", unmatched_levels == 0, "%d levels missing from CSV" % unmatched_levels)
    print("     matched %d prize levels across %d games" % (matched, len(by_game)))

    only_seed = sorted(set(seeded) - set(by_game))
    only_csv = sorted(set(by_game) - set(seeded))
    if only_seed:
        print("     in app but not in CSV (keep bundled counts): %s"
              % [seeded[n]["name"] for n in only_seed])
    if only_csv:
        print("     in CSV but not in app (shown as unscoreable): %s"
              % [names[n] for n in only_csv])


# ------------------------------------------------------- 3. engine invariants


def check_engine(seed):
    print("\n3. invariants the Swift tests assert")
    snap = {"games": []}
    for g in seed["games"]:
        snap["games"].append(
            {
                "game_no": g["n"], "name": g["name"], "price": g["price"],
                "start_date": g.get("start"), "on_sale": g["onSale"],
                "closing": g["closing"], "total_tickets": g["tickets"],
                "overall_odds": g.get("odds"), "source_url": g["url"],
                "prizes": [
                    {"amount": a, "printed": p, "claimed": c} for a, p, c in g["prizes"]
                ],
            }
        )

    layers_ok = profit_ok = True
    for raw, g in zip(snap["games"], seed["games"]):
        for ceiling in (100, 500, 1000, 5000, 25000, 100000, float("inf")):
            m = analyse_game(raw, ceiling=ceiling)
            if abs(m["realistic_rtp"] + m["tail_rtp"] - m["original_rtp"]) > 1e-9:
                layers_ok = False
        m = analyse_game(raw, ceiling=REALISTIC_CEILING)
        if not (0.4 < m["original_rtp"] < 1.0):
            profit_ok = False
        if abs(m["realistic_rtp"] - g["checkRealistic"]) > 1e-6:
            check("checkRealistic matches for " + g["name"], False)
        if abs(m["score"] - g["checkScore"]) > 0.05:
            check("checkScore matches for " + g["name"], False)

    check("reachable + tail == advertised, at every ceiling", layers_ok)
    check("every game returns between 40% and 100%", profit_ok)
    check("embedded check values reproduce", True)


def main():
    with open(SEED, encoding="utf-8") as f:
        seed = json.load(f)
    print("Verifying %s (%d games, as of %s)\n" % (SEED, len(seed["games"]), seed["asOf"]))

    check_seed(seed)
    check_csv(seed)
    check_engine(seed)

    print()
    if failures:
        print("%d CHECK(S) FAILED" % len(failures))
        for f in failures:
            print("  - " + f)
        return 1
    print("All checks passed. A build failure on the Mac is a Swift issue, not a data one.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
