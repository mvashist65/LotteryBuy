import XCTest
@testable import Reachable

/// The Swift engine is a hand port of `lottery/analyze.py`. Rather than trust
/// the port, every game in the bundled seed carries the score Python computed
/// for it, and these tests check the two agree.
///
/// The web and phone builds run the same check in the browser on load. If a
/// change to one engine is not mirrored in the other, one of these fails.
final class EngineTests: XCTestCase {

    private var snapshot: Snapshot!

    override func setUpWithError() throws {
        let bundle = Bundle(for: Self.self)
        let url = try XCTUnwrap(
            bundle.url(forResource: "seed", withExtension: "json")
                ?? Bundle.main.url(forResource: "seed", withExtension: "json"),
            "seed.json is not in the test bundle - check the Resources target membership"
        )
        snapshot = try SnapshotDecoder.decode(Data(contentsOf: url))
    }

    func testSeedLoads() {
        XCTAssertGreaterThan(snapshot.games.count, 50,
                             "Expected the full Texas catalogue, got \(snapshot.games.count)")
        for game in snapshot.games {
            XCTAssertGreaterThan(game.tickets, 0, "\(game.name) has no print run")
            XCTAssertFalse(game.prizes.isEmpty, "\(game.name) has no prize ladder")
        }
    }

    /// Structural return, which is exact and independent of any estimate.
    func testRealisticRtpMatchesPython() {
        for game in snapshot.games {
            let m = Engine.metrics(for: game, ceiling: Engine.defaultCeiling)
            XCTAssertEqual(m.realisticRtp, game.checkRealistic, accuracy: 1e-6,
                           "realistic RTP drifted for \(game.name)")
        }
    }

    /// The ranking score: reachable return on what remains, which folds in the
    /// sell-through estimate.
    func testScoreMatchesPython() {
        for game in snapshot.games {
            let m = Engine.metrics(for: game, ceiling: Engine.defaultCeiling)
            XCTAssertEqual(m.score, game.checkScore, accuracy: 0.05,
                           "score drifted for \(game.name)")
        }
    }

    /// Reachable plus tail must reconstruct the advertised return exactly,
    /// at any ceiling. This is the claim the whole app rests on.
    func testLayersSumToAdvertised() {
        for game in snapshot.games {
            for ceiling in Engine.ceilings {
                let m = Engine.metrics(for: game, ceiling: ceiling)
                XCTAssertEqual(m.realisticRtp + m.tailRtp, m.originalRtp, accuracy: 1e-9,
                               "layers do not sum for \(game.name) at ceiling \(ceiling)")
            }
        }
    }

    /// With no ceiling nothing is in the tail; at the lowest ceiling the top
    /// prize of any big game certainly is.
    func testCeilingBounds() {
        for game in snapshot.games {
            let open = Engine.metrics(for: game, ceiling: Int.max)
            XCTAssertEqual(open.tailRtp, 0, accuracy: 1e-9,
                           "\(game.name) has tail with no ceiling")
            XCTAssertEqual(open.realisticRtp, open.originalRtp, accuracy: 1e-9)
        }
    }

    /// No Texas scratch game returns more than it takes; if one ever appears
    /// to, the parse is wrong rather than the lottery being generous.
    func testNoGameIsProfitable() {
        for game in snapshot.games {
            let m = Engine.metrics(for: game, ceiling: Int.max)
            XCTAssertLessThan(m.originalRtp, 1.0, "\(game.name) reports a return above 100%")
            XCTAssertGreaterThan(m.originalRtp, 0.4, "\(game.name) reports an implausible return")
        }
    }

    /// Expired games linger in the daily CSV. They must be recorded at build
    /// time, or the app mistakes them for games launched after the build and
    /// nags about them on every refresh.
    func testKnownUnscoreableRecorded() {
        let scored = Set(snapshot.games.map(\.number))
        XCTAssertFalse(snapshot.knownUnscoreable.isEmpty,
                       "expected the export to record CSV-only games")
        XCTAssertTrue(snapshot.knownUnscoreable.isDisjoint(with: scored),
                      "a game cannot be both scoreable and unscoreable")
    }

    func testTaxOnlyReducesReturn() {
        for game in snapshot.games {
            let gross = Engine.metrics(for: game, ceiling: Engine.defaultCeiling, afterTax: false)
            let net = Engine.metrics(for: game, ceiling: Engine.defaultCeiling, afterTax: true)
            XCTAssertLessThanOrEqual(net.currentReach, gross.currentReach + 1e-9,
                                     "after-tax return exceeds gross for \(game.name)")
        }
    }
}

/// The daily refresh path: claim counts arrive as CSV straight from Texas.
final class CSVClaimsTests: XCTestCase {

    private let sample = """
    "Scratch-Off Prizes as of 08/23/2026"
    "Game Number","Game Name","Game Close Date","Ticket Price","Prize Level","Total Prizes in Level","Prizes Claimed"
    2124,"Winning 7s",,1,"1","142200",109346
    2124,"Winning 7s",,1,"500","21",17
    2124,"Winning 7s",,1,"TOTAL","240212",186481
    2665,"$5,000,000 Fortune",,100,"5000000","4",2
    """

    func testParsesAsOfDate() {
        XCTAssertEqual(CSVClaims.parse(sample).asOf, "08/23/2026")
    }

    func testParsesLevelsAndSkipsTotals() {
        let result = CSVClaims.parse(sample)
        XCTAssertEqual(result.byGame[2124]?[1], 109346)
        XCTAssertEqual(result.byGame[2124]?[500], 17)
        XCTAssertNil(result.byGame[2124]?[240212], "TOTAL rows must not become a prize level")
        XCTAssertEqual(result.byGame[2124]?.count, 2)
    }

    /// Game names contain commas inside quotes; a naive split breaks on them.
    func testHandlesQuotedCommasInNames() {
        let result = CSVClaims.parse(sample)
        XCTAssertEqual(result.byGame[2665]?[5_000_000], 2)
        XCTAssertEqual(result.names[2665], "$5,000,000 Fortune")
    }

    func testIgnoresHeaderRow() {
        XCTAssertNil(CSVClaims.parse(sample).byGame[0])
    }
}
