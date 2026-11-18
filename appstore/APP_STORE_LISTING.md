# App Store listing — ScratchWise

Everything to paste into App Store Connect, field by field, plus the
submission checklist. Character limits are Apple's; every entry below is
already inside them.

## Name and identity

| Field | Value |
| --- | --- |
| App name (30 chars max) | `ScratchWise` (11) — if taken, use `ScratchWise: Scratch-Off Odds` (29). Renamed from "Reachable" on 2026-11-18 |
| Subtitle (30 chars max) | `What a ticket really returns` (28) |
| Bundle ID | `com.madhuvashist.reachable` (set 2026-11-16). Previously: `com.reachable.app` in `ios/project.yml` is a placeholder — register your own (e.g. `com.madhuvashist.reachable`) under developer.apple.com → Certificates → Identifiers, update `project.yml`, rerun `xcodegen generate`. |
| Primary category | Reference |
| Secondary category | Finance |
| Price | Free |

## Promotional text (170 chars max — editable without a new build)

> Every Texas scratch-off, ranked by what a normal player can actually win
> back — computed from the state's own published prize data, refreshed from
> the official claim counts.

(168 characters)

## Description (4,000 chars max)

> A scratch ticket advertises a return. Most of that number is jackpot money
> you will never see.
>
> ScratchWise splits every Texas scratch-off's return into what a normal
> player can actually reach and what is locked in a handful of top prizes,
> then ranks all the games by what remains today — not what was printed at
> launch.
>
> Texas publishes four facts for every scratch game: how many tickets were
> printed, every prize level, how many of each were printed, and how many
> have been claimed. That is enough to reconstruct the economics of every
> game on the shelf. ScratchWise does that arithmetic and shows you the
> result.
>
> WHAT YOU SEE
> — Every current game ranked by what it actually returns to a normal player
> — How much of each dollar comes back at prizes you could realistically hit
> — What each game costs you per $100 played, today
> — The full prize ladder with live odds: how many of each prize are left
>   and the chance of hitting one right now
> — Which games still have their big prizes, and which are being sold after
>   every top prize is already gone
>
> MAKE IT YOURS
> — Slide the reach ceiling ($100 to no limit) and watch which games hold
>   their value and which collapse
> — Sort by most returned, best jackpot odds, or ticket price
> — Filter by ticket price, hide closing games, or view everything after
>   federal tax
>
> STRAIGHT WITH YOU
> Structural figures — advertised return, tail, jackpot dependency — are
> exact. Anything describing what is left today rests on an estimate of
> unsold tickets, and the app says so wherever it applies. The methodology
> is one tap away and written in plain English, including what the numbers
> cannot tell you.
>
> Prize data ships inside the app, so it works fully offline. Pull to
> refresh fetches the latest claim counts directly from the Texas Lottery's
> own daily export — one request to the official source, nothing in between.
> No account, no ads, no tracking. The app collects nothing.
>
> An honest note: no scratch game has positive expected value, and none can.
> The best ticket in Texas still returns about 76 cents on the dollar before
> tax. ScratchWise exists to make the cost legible, not to recommend a
> purchase. If you play, know exactly what you are buying.
>
> Not affiliated with or endorsed by the Texas Lottery or the Texas
> Department of Licensing and Regulation, which runs it. For ages 18 and up.

## Keywords (100 chars max, comma-separated, no spaces needed)

> scratch off,lottery,texas,odds,scratcher,prizes,expected value,tickets,rtp,winning,scratch

(91 characters. Don't repeat words from the app name/subtitle — Apple
indexes those for free.)

## URLs (both required)

| Field | Value |
| --- | --- |
| Support URL | `https://YOUR-SITE.netlify.app/support.html` |
| Privacy Policy URL | `https://YOUR-SITE.netlify.app/privacy.html` |

Both pages are now in the `pwa/` folder — re-drop the folder on Netlify (or
redeploy however you hosted it) and substitute your actual site name. Tip:
in Netlify → Site settings you can rename the random site to something like
`reachable-return.netlify.app` first.

## Privacy nutrition label (App Store Connect → App Privacy)

Answer: **Data Not Collected.** The app has no accounts, no analytics, no
third-party SDKs, and stores nothing off the device. Its only network
request is one unauthenticated GET to texaslottery.com for the public claim
counts CSV. That is the whole answer — select "No" for every data type.

## Age rating questionnaire

Answer honestly, item by item:

- Simulated gambling: **None** (nothing in the app simulates play)
- Real gambling with real currency: **No** (it sells nothing and links only
  to the official lottery site)
- Contests/sweepstakes: **No**
- All violence/mature/medical items: **None**

Because the subject matter is lottery, if a "gambling references/themes"
style question appears in the current questionnaire, answer that references
are present. Expect the computed rating to land at 17+/18+ — accept it; it
matches the "18 or older to play" line already in the app. If the
questionnaire yields 4+, manually restricting to 17+ is a reasonable choice
for review smoothness.

## App Review notes (paste into the Review Information box)

> ScratchWise is an informational reference app. It computes the expected
> return of Texas Lottery scratch-off games from the Texas Lottery's
> own published data (prize structures, print runs, and daily
> claim counts, all public). It does not sell lottery tickets, facilitate
> any gambling or wagering, take payments, or offer prizes. Its single
> network request fetches the public claim-counts CSV from
> texaslottery.com. The only outbound links go to official texaslottery.com
> game pages. There are no accounts — no demo credentials are needed; every
> feature is visible on launch. The app states in its footer and
> methodology screen that it is not affiliated with the Texas Lottery
> or the Texas Department of Licensing and Regulation, that no game has positive expected value, and that it exists
> to make the cost of play legible rather than to encourage it.

## Screenshots

The five in `appstore/screenshots/` are 1290 × 2796 — an accepted size for
the required 6.9-inch iPhone slot. Upload in this order:

1. `01-list.png` — the ranked list
2. `02-detail.png` — prize ladder with live odds
3. `03-ceiling.png` — the reach slider at $500
4. `04-aftertax.png` — the after-tax view
5. `05-method.png` — the methodology sheet

They were rendered from the web build, which shares its layout, data, and
palette with the native app. After your first successful Xcode build, if
you'd like pixel-native versions instead: run the app in the iPhone 16 Pro
Max simulator and press ⌘S on each screen — but review generally proceeds
fine with these.

## Export compliance

"Does your app use encryption?" — **Standard encryption only (HTTPS)**,
which qualifies for the exemption. In `project.yml` this can be answered
permanently by adding `INFOPLIST_KEY_ITSAppUsesNonExemptEncryption: NO` to
the target settings so App Store Connect never asks per-build.

## Submission checklist, in order

1. Enroll in the Apple Developer Program ($99/yr) at
   developer.apple.com/programs — approval usually takes about a day.
2. Rename the Netlify site (optional), re-drop `pwa/` so `support.html` and
   `privacy.html` go live, and note the two URLs.
3. Register your real bundle ID; update `ios/project.yml`; `xcodegen
   generate`.
4. First build in Xcode: fix any remaining compile complaints, **run the
   test suite (⌘U)**, then run it on your own iPhone for a day.
5. Refresh data so the shipped seed is current: `python refresh.py &&
   python lottery/export_ios.py`, rebuild.
6. In App Store Connect: My Apps → "+" → New App. Fill every field from
   this document.
7. Upload screenshots.
8. In Xcode: select "Any iOS Device (arm64)" → Product → Archive →
   Distribute App → App Store Connect → Upload.
9. Back in App Store Connect: attach the build, complete App Privacy and
   the age rating, paste the review notes, submit for review.
10. First-app reviews typically answer within a couple of days. If rejected,
    read the message calmly — first submissions often bounce once on a
    metadata detail, and it is fixable without code changes. Bring the
    rejection text back here and we'll address it.

## After approval — the standing commitment

New Texas games launch every few weeks and cannot be scored until the
bundled seed knows their print runs. About monthly: `python refresh.py &&
python lottery/export_ios.py`, bump `MARKETING_VERSION` in
`ios/project.yml`, rebuild, archive, submit. Updates clear review much
faster than first submissions.
