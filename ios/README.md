# ScratchWise — native iOS app

SwiftUI, no third-party dependencies, no backend. Written on a Windows machine
and **never compiled**, so treat the first build as a debugging session rather
than a formality. The logic it implements is verified — the engine is a port of
`lottery/analyze.py` and the test suite checks it against Python's own results
for all 78 games — but nothing here has been through a Swift compiler.

## Build

```bash
brew install xcodegen
cd ios
xcodegen generate
open Reachable.xcodeproj
```

Then set your team under Signing & Capabilities and run. Without XcodeGen:
create a blank iOS App named `Reachable`, drag in `Sources/` and `Resources/`,
and set the deployment target to iOS 16.

Run the tests first — they are the fastest way to confirm the port survived
the trip:

```bash
xcodebuild test -scheme Reachable -destination 'platform=iOS Simulator,name=iPhone 15'
```

## How it gets data

There is no server, and it does not need one.

A game's **print run is fixed** the moment it is manufactured. So prize
ladders, ticket counts and overall odds ship inside the app in
`Resources/seed.json` — the app is fully usable offline the second it launches.

The only figure that moves daily is **how many prizes have been claimed**, and
Texas publishes exactly that as a single CSV. Pull to refresh fetches it
straight from `texaslottery.com`, overlays the new claim counts onto the
bundled ladders, and caches the result. One request, official source, nothing
in between.

The trade-off is stated in the app: a game that launches *after* a build has no
known print run, so it cannot be scored. Those are counted and named in a
banner rather than silently dropped. Re-export and ship an update to pick them
up — Texas adds games every few weeks.

## Keeping the data current

`Resources/seed.json` and the app icon are generated, never hand-edited:

```bash
python refresh.py                  # scrape + recompute
python lottery/export_ios.py       # write seed.json + AppIcon
```

`seed.json` carries, per game, the score and reachable-return figure Python
computed. `EngineTests` asserts the Swift engine reproduces both. If someone
changes one engine and not the other, the tests fail rather than the two
quietly disagreeing.

## Files

| Path | Purpose |
| --- | --- |
| `Sources/Models.swift` | `Game`, `Prize`, `Snapshot`, and decoding of the seed |
| `Sources/Engine.swift` | the return-layer engine, a literal port of `analyze.py` |
| `Sources/Store.swift` | bundled seed, live CSV refresh, claim cache |
| `Sources/Theme.swift` | palette shared with the web builds, plus formatters |
| `Sources/ContentView.swift` | list, search, sort, filters, the return bar |
| `Sources/GameDetailView.swift` | per-game sheet with the full prize ladder |
| `Sources/MethodView.swift` | methodology, including what the numbers cannot tell you |
| `Tests/EngineTests.swift` | engine parity with Python, plus CSV parsing |
| `Resources/seed.json` | generated — do not edit |

## Known rough edges

- **Unverified against a compiler.** Expect type-inference complaints in the
  view builders; SwiftUI is strict about closure arity and container child
  counts (10 max per `ViewBuilder`, which is why `MethodView` uses `Group`).
- **`Bundle` lookup in tests** falls back from the test bundle to `Bundle.main`.
  If `testSeedLoads` fails on the resource, check `Resources` target membership
  rather than the code.
- **No App Store metadata.** Privacy nutrition labels, screenshots and a
  description are still needed for submission. The app collects nothing and
  makes one unauthenticated GET to a government site, which makes the privacy
  answers short.
