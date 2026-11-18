"""
One command to rebuild everything: collect, analyse, render.

    python refresh.py

Texas updates its claimed-prize counts daily, so a daily run keeps the
dashboard current and builds the snapshot history in data/ that trend
analysis will eventually read.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lottery"))

import analyze  # noqa: E402
import collect  # noqa: E402
import dashboard  # noqa: E402
import export_ios  # noqa: E402
import phone  # noqa: E402


def main():
    print("=" * 66)
    print("1/5  Collecting from texaslottery.com")
    print("=" * 66)
    snap = collect.collect()

    # This runs unattended on a schedule, so a half-parsed scrape must stop
    # here rather than be rendered and published as if it were the catalogue.
    if snap["game_count"] < 50 or len(snap["unparsed"]) > 5:
        sys.exit(
            "Collection looks broken: %d games parsed, %d unparsed. "
            "Nothing was rendered." % (snap["game_count"], len(snap["unparsed"]))
        )

    print()
    print("=" * 66)
    print("2/5  Computing return layers")
    print("=" * 66)
    analyze.main()

    print()
    print("=" * 66)
    print("3/5  Rendering web dashboard")
    print("=" * 66)
    dashboard.build()

    print()
    print("=" * 66)
    print("4/5  Rendering iPhone web app")
    print("=" * 66)
    phone.build()

    print()
    print("=" * 66)
    print("5/5  Exporting iOS seed and icon")
    print("=" * 66)
    export_ios.build()


if __name__ == "__main__":
    main()
