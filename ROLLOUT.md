# Rolling out ScratchWise

The order below is deliberate: each phase is useful on its own, proves
something the next phase depends on, and costs nothing until the phase that
can't avoid it.

## Phase 0 — on your phone today, no Apple anything (10 minutes)

The PWA is the same app as the native build, and it ships now.

1. Go to https://app.netlify.com/drop (no account needed) and drag the
   `pwa/` folder onto the page. It hands back an HTTPS URL. GitHub Pages
   works too if you'd rather have a stable home.
2. Open that URL in **Safari** on the iPhone, then Share → **Add to Home
   Screen**. It gets its own icon, launches full screen, and the service
   worker keeps it working with no signal.
3. Note the host serves publicly — fine here, nothing in the app is private.

Rerun `python refresh.py` and re-drop the folder whenever you want fresher
numbers. Use this for a week; it will tell you whether the native app is
worth the Apple paperwork.

## Phase 1 — first native build (the real test)

The Swift code has never been through a compiler, so treat the first build
as a short debugging session. On the Mac:

```bash
brew install xcodegen
cd ios
xcodegen generate
open Reachable.xcodeproj
```

**Run the tests before running the app** — they check the Swift engine
against the scores Python computed for all 78 games, so they catch a broken
port immediately:

```bash
xcodebuild test -scheme Reachable -destination 'platform=iOS Simulator,name=iPhone 15'
```

(Pick whatever simulator your Xcode has if iPhone 15 isn't listed.)

Then put it on your own phone: plug the iPhone in, select it as the run
destination, set your team under **Signing & Capabilities**, and press Run.
Two tiers:

- **Free Apple ID** — works immediately, but the app signature expires
  after **7 days**; re-run from Xcode to renew. Good enough to evaluate.
- **Apple Developer Program ($99/yr)** — the install lasts a year, and it
  unlocks TestFlight and the App Store. Enroll at
  https://developer.apple.com/programs/ (takes a day or so to approve).

First run on the phone also needs Settings → General → VPN & Device
Management → trust your developer certificate.

### Fixed in the pre-flight review (2026-08-24)

Four things were corrected before this first build so it goes smoother:

- `Engine.swift` — the local helper `printedValue(where:)` shadowed the
  `printedValue` accumulator in the same scope; renamed to
  `printedValueWhere` / `remainingValueWhere`.
- `ContentView.swift` — `ForEach(…, id: \.element.game.id)` used a key path
  into a tuple, which Swift key paths cannot express; rows are now a proper
  `Identifiable` struct carrying their rank.
- `GameDetailView.swift` — same tuple-key-path problem with `id: \.0`; now
  iterates indices.
- `Models.swift` — the exporter writes fractional-seconds timestamps, which
  the default `ISO8601DateFormatter` rejects; decoding now tries both.

Expect possibly a few more type-inference complaints in the view builders —
that's normal for uncompiled SwiftUI; fix and go.

## Phase 2 — TestFlight (once the paid account exists)

For handing it to family and friends without cables:

1. In App Store Connect, create the app record. **Change the bundle ID
   first** — `com.reachable.app` in `ios/project.yml` is a placeholder;
   register something you own, e.g. `com.madhuvashist.reachable`, under
   Certificates → Identifiers, and update `project.yml` to match before
   `xcodegen generate`.
2. In Xcode: Product → Archive → Distribute → App Store Connect.
3. Internal testers (you, up to 100 devices) get builds instantly.
   External testers need a one-time light "beta review", then a public
   TestFlight link you can text to anyone. Builds expire after 90 days.

## Phase 3 — the App Store

Everything Apple asks for, and the honest answer for this app:

| Ask | Answer |
| --- | --- |
| Privacy nutrition label | **No data collected.** No accounts, no analytics, no third parties. One unauthenticated GET to texaslottery.com. |
| Age rating questionnaire | Answer the gambling questions honestly: the app *references* lottery/gambling but contains no wagering — expect a 17+/18+ rating. That is fine. |
| App Review notes | Say plainly: informational tool; computes expected return from the Texas Lottery's published prize data; sells nothing, links only to the official site; not affiliated (the disclaimer is already in the app footer and methodology sheet). Guideline 5.3 is about apps that *conduct* gambling or sell tickets — this does neither. |
| Support URL + privacy policy URL | Required. Two static pages — host them next to the PWA. The privacy policy is one paragraph ("collects nothing"). |
| Screenshots | 6.9" and 6.5" iPhone sizes; take them in the simulator (list, detail sheet, methodology). |
| Description | Lead with the one number that matters: how much of a ticket's advertised return a normal player can actually reach. |
| Export compliance | Uses only standard HTTPS — qualifies for the exemption; answer "standard encryption, exempt". |

One structural commitment: **new Texas games launch every few weeks**, and a
game that launches after a build cannot be scored until the seed is
re-exported. Shipping on the App Store means committing to roughly a monthly
`refresh.py` → `export_ios.py` → archive → submit loop (updates sail through
review much faster than first submissions). If that cadence feels heavy,
that's an argument for staying on TestFlight (build a new one every ~90
days) or teaching the app to fetch print runs for unknown games itself — a
v1.1 project.

## Recommended path

**Do Phase 0 today and Phase 1 this week, both free.** Decide on the $99
after the app has lived in your pocket at a real counter for a while —
TestFlight and the App Store are a weekend of paperwork once the build is
proven, and nothing in Phases 0–1 is thrown away.
