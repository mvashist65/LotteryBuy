# Reachable Return

Works out how much of a Texas scratch-off ticket's advertised return a normal
player can actually reach, and how much of it is jackpot money that will never
be encountered.

Built from the ChatGPT conversation saved in `Compare Lottery Payouts.htm`,
which worked out the idea but stopped one calculation short of it.

```bash
python refresh.py
```

Collects, computes, and rewrites both builds. No dependencies beyond the Python
standard library.

## Two builds, one engine

| Build | File | For |
| --- | --- | --- |
| Web | `dashboard.html` | desktop and non-phone users; the fuller read, methodology inline |
| iPhone, web | `iphone.html` | one hand at a counter: search first, cards, detail as a sheet |
| iPhone, installable | `pwa/` | same app plus manifest and service worker, so iOS installs it and it runs with no signal |
| iPhone, native | `ios/` | SwiftUI app; see `ios/README.md`. Needs a Mac and Xcode |

Every build renders from the same snapshot and the same `analyze.py`, so their
numbers cannot drift apart. The web builds recompute in the browser and check
themselves against Python's answers on load; the native app's engine is checked
the same way by its test suite.

`python lottery/verify_ios.py` proves the data and the native app's refresh path
from this machine — it decodes `seed.json` against what `Models.swift` declares,
re-parses the live CSV with the same algorithm as `CSVClaims.swift`, and
confirms all 720 prize levels agree with the independent detail-page scrape.

### Getting it onto an iPhone without a Mac

1. **Quickest look** — open the published artifact on the phone. Good for
   checking the layout; it runs inside the claude.ai viewer, so Add to Home
   Screen saves the wrapper page rather than installing the app.
2. **A real installed app** — put the contents of `pwa/` on any HTTPS host
   (Netlify Drop takes a drag-and-drop with no account; GitHub Pages works
   too), open that URL in Safari, then Share &rarr; Add to Home Screen. It gets
   its own icon, launches full screen with no browser chrome, and the service
   worker keeps it working with no signal. Note that these hosts serve
   publicly.
3. **No hosting** — mail or AirDrop `iphone.html` to yourself and open it. Fully
   self-contained, but it stays a Safari tab.

The data is embedded in the HTML, so the app never makes a network call at
runtime. It shows figures as of its build date; rerun `refresh.py` and
redeploy to update.

## What it does

Texas publishes four facts per scratch game: tickets printed, every prize
level, how many of each were printed, and how many have been claimed. That is
enough to reconstruct the economics exactly — except for one number Texas does
not publish, tickets sold, which is why some figures here are estimates and
say so.

Return is split into layers:

| Layer | Meaning | Exact? |
| --- | --- | --- |
| `original_rtp` | every printed prize / face value of the print run | yes |
| `jackpot_rtp` | the top prize level alone | yes |
| `rtp_ex_jackpot` | return with the top level removed | yes |
| `realistic_rtp` | only prizes at or below a ceiling, default $5,000 | yes |
| `tail_rtp` | everything above that ceiling | yes |
| `current_*` | the same layers on remaining prizes vs. estimated remaining tickets | estimated |

The dashboard makes the ceiling a live control, so you can watch which games
hold their value as the line moves and which collapse.

## Files

| Path | Purpose |
| --- | --- |
| `refresh.py` | runs all four stages |
| `lottery/collect.py` | scrapes texaslottery.com, writes a dated snapshot |
| `lottery/analyze.py` | the return-layer engine; also a CLI table |
| `lottery/dashboard.py` | renders the web build |
| `lottery/phone.py` | renders the iPhone web build and the installable bundle |
| `lottery/icon.py` | writes the app icon as a PNG, no imaging library |
| `lottery/export_ios.py` | writes `ios/Resources/seed.json` and the AppIcon |
| `lottery/verify_ios.py` | proves the iOS data and refresh path without a Mac |
| `ios/` | native SwiftUI app — see `ios/README.md` |
| `data/snapshot_*.json` | one per collection day, never overwritten |
| `data/analysis.json` | every computed metric, usable as an API payload |
| `dashboard.html` | the web page |
| `iphone.html` | the phone app, one file |
| `pwa/` | the installable bundle |

## Sources, and how they are checked

Three official endpoints, deliberately overlapping so they can be
cross-checked:

- **`details.html_<id>.html`** — per game. The only source for tickets printed,
  which is the denominator everything depends on. Also carries the prize ladder
  and overall odds.
- **`scratchoff.csv`** — all-levels export of prizes printed and claimed. Used
  to verify the ladder scraped from the detail pages; a disagreement is
  reported per game as `csv_agrees: false`.
- **`all.html`** — the Top Prizes Claimed listing. Authoritative for ticket
  price and start date, and the only place the "closing soon" asterisk appears.
  Detail pages for games not yet on sale omit price entirely, so this source is
  not optional.

The dashboard recomputes every figure in the browser from the raw ladders, then
checks its own arithmetic against the values Python computed and logs any drift
to the console. Both engines currently agree to zero.

## Assumptions worth arguing with

**Sell-through.** The share of winning prizes claimed stands in for the share
of the print run sold. This biases every "current" figure optimistically: a
winner that was sold but never claimed counts here as unsold, leaving a prize
in the pool that is really gone.

**Ordinary-prize health is excluded from the score, deliberately.** Ordinary
prizes are almost the entire prize count, so their remaining share is
arithmetically nearly identical to the sell-through estimate derived from
them. It computes to 1.00 for every game and carries no information. It is
still reported as a diagnostic. Rare-prize health is the real signal, read
with the caveat that large prizes need an in-person claim, so a slow claim
rate partly reflects that lag rather than surviving inventory.

**Tax.** 0% below $2,000 (the 2026 federal reporting threshold), 24% to $5,000, 37% above. The 0% band is a behavioural
assumption about what gets reported, not a statement of law.

**The ranking.** One number: reachable return on what remains, shown as cents
back per dollar. An earlier version blended in rare-prize and top-prize health
(18% and 12%), but those rest on four to ten tickets per game: a single
top-prize claim moved a score by a median of 7.6 points while the top ten games
sat 0.1–3.4 points apart. Health is still computed and shown as a badge; it no
longer moves the order.

## Keeping it current

Claim counts move daily, so every build warns once its data is a week old.

`.github/workflows/refresh.yml` runs `refresh.py` every morning, commits the
new snapshot and rebuilt pages, and publishes `pwa/` to GitHub Pages. It does
nothing until this folder is pushed to a GitHub repository with Pages set to
"GitHub Actions" as its source. `refresh.py` refuses to render if the scrape
comes back with fewer than 50 games, so a site change fails the run loudly
instead of publishing a broken list.

## Not yet built

Trend tracking. The snapshot directory is append-only and dated precisely so a
later version can show a game's value decaying over time — the one thing this
can eventually do that the lottery's own site cannot. It needs several days of
snapshots before it has anything to plot.

---

No game here has positive expected value and none can; the best available
ticket returns roughly 76 cents on the dollar before tax. This exists to make
the cost legible, not to recommend a purchase. Not affiliated with the Texas
Lottery or the Texas Department of Licensing and Regulation, which runs it.
