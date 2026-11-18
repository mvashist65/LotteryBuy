import Foundation

/// One prize level: how much it pays, how many were printed, how many claimed.
struct Prize: Hashable {
    let amount: Int
    let printed: Int
    let claimed: Int

    var remaining: Int { max(printed - claimed, 0) }
}

/// A scratch game, as published by the Texas Lottery.
///
/// `tickets` is the print run. It is fixed the moment a game is manufactured
/// and is the denominator every return figure depends on, which is why it
/// ships in the bundled seed rather than being fetched.
struct Game: Identifiable, Hashable {
    let number: Int
    let name: String
    let price: Double
    let start: String?
    let onSale: Bool
    let closing: Bool
    let tickets: Int
    let odds: Double?
    let url: String
    var prizes: [Prize]

    /// Scores computed by the Python engine, carried across so the Swift port
    /// can be tested against them rather than trusted.
    let checkScore: Double
    let checkRealistic: Double

    var id: Int { number }
}

struct Snapshot {
    let asOf: String
    let collectedAt: Date?
    let games: [Game]

    /// Game numbers that appear in the daily CSV but have no print run here and
    /// never will — expired games that linger in the export. Recorded at build
    /// time so a game that genuinely launches later can be told apart from
    /// these, instead of the app nagging about dead tickets on every launch.
    let knownUnscoreable: Set<Int>

    /// True when claim counts came from a live fetch rather than the bundle.
    var isLive: Bool = false

    /// Whole days since the claim counts were published, or nil when `asOf`
    /// is in a form this cannot read. Claims move daily, so the list says so
    /// once this passes a week.
    var ageInDays: Int? {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        for format in ["MM/dd/yyyy", "MMMM d, yyyy"] {
            formatter.dateFormat = format
            if let published = formatter.date(from: asOf) {
                return Calendar.current.dateComponents([.day], from: published, to: Date()).day
            }
        }
        return nil
    }
}

// MARK: - Decoding

/// Mirrors the payload written by `lottery/dashboard.py`.
private struct RawSnapshot: Decodable {
    let asOf: String
    let collectedAt: String
    let games: [RawGame]
    let knownUnscoreable: [Int]?
}

private struct RawGame: Decodable {
    let n: Int
    let name: String
    let price: Double
    let start: String?
    let onSale: Bool
    let closing: Bool
    let tickets: Int
    let odds: Double?
    let url: String
    let prizes: [[Int]]
    let checkScore: Double
    let checkRealistic: Double
}

enum SnapshotDecoder {
    static func decode(_ data: Data) throws -> Snapshot {
        let raw = try JSONDecoder().decode(RawSnapshot.self, from: data)
        let games = raw.games.map { g in
            Game(
                number: g.n,
                name: g.name,
                price: g.price,
                start: g.start,
                onSale: g.onSale,
                closing: g.closing,
                tickets: g.tickets,
                odds: g.odds,
                url: g.url,
                prizes: g.prizes.compactMap { row in
                    row.count >= 3
                        ? Prize(amount: row[0], printed: row[1], claimed: row[2])
                        : nil
                },
                checkScore: g.checkScore,
                checkRealistic: g.checkRealistic
            )
        }
        // The Python exporter writes fractional seconds, which the default
        // ISO8601 options reject; try both so the timestamp survives either way.
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return Snapshot(
            asOf: raw.asOf,
            collectedAt: fractional.date(from: raw.collectedAt)
                ?? ISO8601DateFormatter().date(from: raw.collectedAt),
            games: games,
            knownUnscoreable: Set(raw.knownUnscoreable ?? [])
        )
    }
}
