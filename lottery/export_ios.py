"""
Exports what the native iOS app needs, so the Xcode project never holds a
hand-maintained copy of the data.

Two things go across:

  Resources/seed.json   the current snapshot, bundled so the app works on
                        first launch with no network. It also carries the
                        scores Python computed, which the Swift test suite
                        checks its own engine against - the same guard the
                        web builds run in the browser.

  AppIcon.appiconset    the 1024pt icon Xcode wants.

The app does not need a backend. Ticket print runs never change once a game
is manufactured, so those ride along in the seed; the only figure that moves
daily is prizes claimed, and Texas publishes that as a single CSV the app
fetches directly.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import icon  # noqa: E402
from analyze import analyse, load_latest  # noqa: E402
from dashboard import payload  # noqa: E402

ROOT = os.path.dirname(HERE)
IOS = os.path.join(ROOT, "ios")
RES = os.path.join(IOS, "Resources")
ICONSET = os.path.join(RES, "Assets.xcassets", "AppIcon.appiconset")

CONTENTS_JSON = {
    "images": [{"filename": "icon-1024.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}],
    "info": {"author": "xcode", "version": 1},
}

ASSETS_ROOT = {"info": {"author": "xcode", "version": 1}}


def build():
    snapshot = load_latest()
    result = analyse(snapshot)
    data = payload(result)

    # Some games sit in the daily CSV without appearing on the index - expired
    # ones that linger in the export. They have no print run here and never
    # will, so record them: without this the app cannot tell them apart from a
    # game that genuinely launched after the build, and would nag about three
    # dead $1 tickets on every launch.
    scored = {g["n"] for g in data["games"]}
    data["knownUnscoreable"] = sorted(
        n for n in snapshot.get("csv_games", []) if n not in scored
    )

    os.makedirs(ICONSET, exist_ok=True)

    seed = os.path.join(RES, "seed.json")
    with open(seed, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))

    with open(os.path.join(ICONSET, "icon-1024.png"), "wb") as f:
        f.write(icon.app_icon(1024))
    _json(os.path.join(ICONSET, "Contents.json"), CONTENTS_JSON)
    _json(os.path.join(RES, "Assets.xcassets", "Contents.json"), ASSETS_ROOT)

    print("Wrote %s (%.0f KB, %d games, as of %s)"
          % (seed, os.path.getsize(seed) / 1024, len(data["games"]), data["asOf"]))
    print("  %d CSV games recorded as never scoreable" % len(data["knownUnscoreable"]))
    print("Wrote %s" % ICONSET)


def _json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


if __name__ == "__main__":
    build()
