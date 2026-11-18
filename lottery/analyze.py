"""
Lottery value engine.

Turns a raw snapshot into the metrics that describe what a player actually
experiences, rather than the headline RTP a game advertises.

The central idea: advertised return is inflated by prizes nobody will ever
encounter. A $50 ticket carrying four $5,000,000 jackpots holds several
points of RTP that, for any realistic amount of play, is indistinguishable
from zero. So return is decomposed into layers:

  original_rtp     every printed prize / total ticket face value
  jackpot_rtp      the top prize level alone
  rtp_ex_jackpot   original minus the top level
  realistic_rtp    only prizes at or below a ceiling (default $5,000)
  tail_rtp         everything above that ceiling

Each layer is then recomputed on *remaining* prizes against *estimated
remaining tickets*, which is what a buyer today actually faces.

Every figure that depends on unsold inventory is an estimate and is marked
as one. Texas publishes prizes printed and prizes claimed; it does not
publish tickets sold.
"""

import json
import os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")

# ---------------------------------------------------------------- assumptions

REALISTIC_CEILING = 5000  # prizes above this are tail, not player experience

TIERS = [
    ("small", 0, 100, "$100 or less"),
    ("common", 101, 1000, "$101 - $1,000"),
    ("significant", 1001, 5000, "$1,001 - $5,000"),
    ("large", 5001, 100000, "$5,001 - $100,000"),
    ("jackpot_class", 100001, float("inf"), "above $100,000"),
]

# Federal tax bands. $2,000 is the 2026 W-2G reporting threshold. Gambling winnings are ordinary income on the full amount;
# Texas levies no state income tax. Small prizes are modelled at 0% because
# they are neither withheld nor, in practice, reported - a behavioural
# assumption, not a legal one, and adjustable.
TAX_BANDS = [(2000, 0.00), (5000, 0.24), (float("inf"), 0.37)]


def tax_rate_for(amount, bands=TAX_BANDS):
    for ceiling, rate in bands:
        if amount <= ceiling:
            return rate
    return bands[-1][1]


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def _p_at_least_one(remaining_prizes, remaining_tickets, tickets_bought):
    """1 - (1-p)^k: chance of meeting a tier at least once."""
    if remaining_tickets <= 0 or remaining_prizes <= 0:
        return 0.0
    p = min(remaining_prizes / remaining_tickets, 1.0)
    return 1 - (1 - p) ** tickets_bought


# ------------------------------------------------------------------- metrics


def analyse_game(g, ceiling=REALISTIC_CEILING, tax_bands=TAX_BANDS):
    n = g["total_tickets"]
    price = g["price"]
    face = n * price  # what players pay in if the whole print run sells
    prizes = g["prizes"]

    printed_value = sum(p["amount"] * p["printed"] for p in prizes)
    printed_count = sum(p["printed"] for p in prizes)
    claimed_count = sum(p["claimed"] for p in prizes)

    top = prizes[0]

    def val(sel):
        return sum(p["amount"] * p["printed"] for p in prizes if sel(p["amount"]))

    original_rtp = printed_value / face
    jackpot_rtp = top["amount"] * top["printed"] / face
    realistic_rtp = val(lambda a: a <= ceiling) / face
    tail_rtp = val(lambda a: a > ceiling) / face

    # --- what is left, and against how many tickets ------------------------
    #
    # Texas does not publish tickets sold. The standard estimator assumes
    # winning tickets are claimed at roughly the rate tickets are sold, so the
    # share of winners claimed proxies the share of the print run sold. This
    # biases the estimate optimistically: winners sold but never claimed count
    # here as unsold, leaving phantom prizes in the pool.
    sold_fraction = claimed_count / printed_count if printed_count else 0.0
    est_remaining_tickets = max(n * (1 - sold_fraction), 1)
    remaining_face = est_remaining_tickets * price

    def rem(sel):
        return sum(
            p["amount"] * (p["printed"] - p["claimed"])
            for p in prizes
            if sel(p["amount"])
        )

    current_rtp = rem(lambda a: True) / remaining_face
    current_realistic_rtp = rem(lambda a: a <= ceiling) / remaining_face
    current_jackpot_rtp = (
        top["amount"] * (top["printed"] - top["claimed"]) / remaining_face
    )

    # --- health: which prizes are outlasting the sell-through? -------------
    #
    # A caution about what can and cannot be measured here. Ordinary prizes
    # make up virtually the entire prize count, so their remaining fraction
    # is arithmetically almost identical to (1 - sold_fraction): the sold
    # proxy is *derived* from them. Ordinary health therefore comes out at
    # 1.00 for every game and carries no information. It is reported below
    # as a diagnostic only, and deliberately kept out of the score.
    #
    # The genuine signal is in the rare prizes, whose claim rate is measured
    # independently of the count-weighted proxy. Read it with one caveat:
    # large prizes must be claimed in person at a claim centre, so a slow
    # claim rate partly reflects that lag rather than surviving inventory.
    unsold = max(1 - sold_fraction, 0.02)

    ordinary_printed = val(lambda a: a <= ceiling)
    ordinary_remaining = rem(lambda a: a <= ceiling)
    ordinary_frac = ordinary_remaining / ordinary_printed if ordinary_printed else 0.0
    ordinary_health = ordinary_frac / unsold  # ~1.00 by construction

    rare_printed = val(lambda a: a > 1000)
    rare_remaining = rem(lambda a: a > 1000)
    rare_frac = rare_remaining / rare_printed if rare_printed else 0.0
    rare_health = rare_frac / unsold  # 1.0 neutral, >1 rare prizes surviving

    top_left = top["printed"] - top["claimed"]
    top_frac = top_left / top["printed"] if top["printed"] else 0.0
    top_health = top_frac / unsold

    # --- probability the player actually meets each layer ------------------
    tiers = {}
    for name, lo, hi, label in TIERS:

        def sel(a, lo=lo, hi=hi):
            return lo <= a <= hi

        cnt_p = sum(p["printed"] for p in prizes if sel(p["amount"]))
        cnt_r = sum(p["printed"] - p["claimed"] for p in prizes if sel(p["amount"]))
        tier_claim_rate = (cnt_p - cnt_r) / cnt_p if cnt_p else 0.0
        tiers[name] = {
            "label": label,
            "rtp": val(sel) / face,
            "current_rtp": rem(sel) / remaining_face,
            "printed": cnt_p,
            "remaining": cnt_r,
            # <1 means this tier is being claimed more slowly than the game
            # is selling through, so its prizes are over-represented in what
            # is left on the shelf
            "relative_depletion": (
                tier_claim_rate / sold_fraction if sold_fraction else None
            ),
            "p_per_1000": _p_at_least_one(
                cnt_r, est_remaining_tickets, 1000 / price
            ),
        }

    # --- tax ---------------------------------------------------------------
    def after_tax(sel):
        return sum(
            p["amount"]
            * (1 - tax_rate_for(p["amount"], tax_bands))
            * (p["printed"] - p["claimed"])
            for p in prizes
            if sel(p["amount"])
        )

    after_tax_rtp = after_tax(lambda a: True) / remaining_face
    after_tax_realistic_rtp = after_tax(lambda a: a <= ceiling) / remaining_face

    # --- ranking score ------------------------------------------------------
    #
    # Reachable return on what remains, as cents back per dollar: 0-100.
    # Nothing else goes in. An earlier version blended in rare-prize and
    # top-prize health, but those rest on a handful of tickets per game: one
    # top-prize claim moved a score by a median of 7.6 points while the top
    # ten games sat 0.1-3.4 points apart, so the order was mostly noise - and
    # it rewarded jackpot survival, the very thing this tool says a player
    # will not reach. Health is still reported as a diagnostic and shown as a
    # badge; it does not move the ranking.
    dependency = jackpot_rtp / original_rtp if original_rtp else 0.0
    score = 100 * current_realistic_rtp

    return {
        "game_no": g["game_no"],
        "name": g["name"],
        "price": price,
        "start_date": g["start_date"],
        "on_sale": g.get("on_sale", True),
        # Texas keeps selling a game through closing, including after every
        # top prize is gone, so this flag belongs next to any value figure
        "closing": g.get("closing", False),
        "top_prizes_gone": top_left == 0,
        "total_tickets": n,
        "overall_odds": g["overall_odds"],
        "source_url": g.get("source_url"),
        "top_prize": top["amount"],
        "top_printed": top["printed"],
        "top_remaining": top_left,
        # structural, end-of-production, exact
        "original_rtp": original_rtp,
        "jackpot_rtp": jackpot_rtp,
        "rtp_ex_jackpot": original_rtp - jackpot_rtp,
        "realistic_rtp": realistic_rtp,
        "tail_rtp": tail_rtp,
        "jackpot_dependency": dependency,
        # current, estimated, depends on unsold inventory
        "est_sold_fraction": sold_fraction,
        "est_remaining_tickets": est_remaining_tickets,
        "current_rtp": current_rtp,
        "current_realistic_rtp": current_realistic_rtp,
        "current_jackpot_rtp": current_jackpot_rtp,
        "after_tax_rtp": after_tax_rtp,
        "after_tax_realistic_rtp": after_tax_realistic_rtp,
        "ordinary_health": ordinary_health,
        "rare_health": rare_health,
        "top_health": top_health,
        "ordinary_remaining_frac": ordinary_frac,
        "rare_remaining_frac": rare_frac,
        # player-facing
        "ev_per_ticket": current_rtp * price,
        "realistic_ev_per_ticket": current_realistic_rtp * price,
        "loss_per_100": 100 * (1 - current_rtp),
        "realistic_loss_per_100": 100 * (1 - current_realistic_rtp),
        "after_tax_loss_per_100": 100 * (1 - after_tax_rtp),
        "p_any_prize": _clamp(
            sum(p["printed"] - p["claimed"] for p in prizes) / est_remaining_tickets,
            0,
            1,
        ),
        "top_prize_odds": (est_remaining_tickets / top_left) if top_left else None,
        "tiers": tiers,
        "prizes": prizes,
        "score": score,
    }


def analyse(snapshot, ceiling=REALISTIC_CEILING, tax_bands=TAX_BANDS):
    games = [analyse_game(g, ceiling, tax_bands) for g in snapshot["games"]]
    games.sort(key=lambda g: -g["score"])
    return {
        "as_of": snapshot.get("csv_as_of") or snapshot.get("prizes_claimed_as_of"),
        "collected_at": snapshot["collected_at"],
        "generated_at": date.today().isoformat(),
        "realistic_ceiling": ceiling,
        "tax_bands": [[None if c == float("inf") else c, r] for c, r in tax_bands],
        "games": games,
    }


def load_latest():
    with open(os.path.join(DATA, "latest.json"), encoding="utf-8") as f:
        return json.load(f)


def main():
    result = analyse(load_latest())
    out = os.path.join(DATA, "analysis.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)

    print("Texas scratch-offs, prizes claimed as of %s\n" % result["as_of"])
    hdr = "%-3s %-28s %5s %7s %7s %7s %7s %7s %5s %5s" % (
        "#",
        "Game",
        "Price",
        "Orig",
        "ExJack",
        "Realis",
        "NowReal",
        "AftTax",
        "Rare",
        "Score",
    )
    print(hdr)
    print("-" * len(hdr))
    for i, g in enumerate(result["games"][:20], 1):
        print(
            "%-3d %-28s %5s %6.2f%% %6.2f%% %6.2f%% %6.2f%% %6.2f%% %5.2f %5.1f%s"
            % (
                i,
                g["name"][:28],
                "$%d" % g["price"],
                100 * g["original_rtp"],
                100 * g["rtp_ex_jackpot"],
                100 * g["realistic_rtp"],
                100 * g["current_realistic_rtp"],
                100 * g["after_tax_realistic_rtp"],
                g["rare_health"],
                g["score"],
                ("" if g["on_sale"] else "  [not on sale yet]")
                + ("  [closing]" if g["closing"] else "")
                + ("  [top prizes gone]" if g["top_prizes_gone"] else ""),
            )
        )
    print(
        "\nOrig/ExJack/Realis are exact end-of-production structure."
        "\nNowReal/AftTax/Rare depend on estimated unsold inventory."
    )
    print("Wrote %s" % out)


if __name__ == "__main__":
    main()
