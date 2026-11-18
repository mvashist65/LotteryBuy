import Foundation

/// Data layer. There is no backend, and there does not need to be one.
///
/// A game's print run is fixed at manufacture, so ticket counts and prize
/// ladders ride along in the bundled seed and the app is fully usable the
/// moment it launches, offline. The only thing that moves daily is how many
/// prizes have been claimed, and Texas publishes that as one CSV. Refresh is
/// therefore a single request against an official URL.
///
/// The trade-off: a game that launches after this build ships is not in the
/// seed, so its print run is unknown and it cannot be scored. Those are
/// counted and surfaced rather than silently dropped.
@MainActor
final class Store: ObservableObject {

    @Published private(set) var snapshot: Snapshot?
    @Published private(set) var isRefreshing = false
    @Published private(set) var lastError: String?
    @Published private(set) var unknownGames: [String] = []

    private static let csvURL = URL(
        string: "https://www.texaslottery.com/export/sites/lottery/Games/Scratch_Offs/scratchoff.csv"
    )!

    private var cacheURL: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("claims.json")
    }

    // MARK: - Loading

    func load() {
        guard let seed = Self.loadSeed() else {
            lastError = "Bundled data is missing or unreadable."
            return
        }
        // Replay any cached claim counts over the seed so a relaunch keeps
        // whatever the last successful refresh fetched.
        if let cached = try? Data(contentsOf: cacheURL),
           let claims = try? JSONDecoder().decode(ClaimCache.self, from: cached) {
            snapshot = Self.apply(claims: claims.byGame, to: seed, asOf: claims.asOf)
        } else {
            snapshot = seed
        }
    }

    private static func loadSeed() -> Snapshot? {
        guard let url = Bundle.main.url(forResource: "seed", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let snap = try? SnapshotDecoder.decode(data)
        else { return nil }
        return snap
    }

    // MARK: - Refresh

    func refresh() async {
        guard !isRefreshing else { return }
        isRefreshing = true
        lastError = nil
        defer { isRefreshing = false }

        guard let seed = Self.loadSeed() else { return }

        do {
            var request = URLRequest(url: Self.csvURL)
            request.timeoutInterval = 25
            request.cachePolicy = .reloadIgnoringLocalCacheData
            let (data, response) = try await URLSession.shared.data(for: request)

            if let http = response as? HTTPURLResponse, http.statusCode != 200 {
                lastError = "Texas Lottery returned \(http.statusCode). Showing bundled data."
                return
            }
            guard let text = String(data: data, encoding: .utf8) else {
                lastError = "Could not read the prize file. Showing bundled data."
                return
            }

            let parsed = CSVClaims.parse(text)
            guard !parsed.byGame.isEmpty else {
                lastError = "The prize file arrived empty. Showing bundled data."
                return
            }

            snapshot = Self.apply(claims: parsed.byGame, to: seed, asOf: parsed.asOf ?? seed.asOf)

            // Only games that are neither scoreable nor known-expired are worth
            // mentioning: those are the ones that launched after this build.
            let scored = Set(seed.games.map(\.number))
            unknownGames = parsed.names
                .filter { !scored.contains($0.key) && !seed.knownUnscoreable.contains($0.key) }
                .map(\.value)
                .sorted()

            let cache = ClaimCache(asOf: parsed.asOf ?? seed.asOf, byGame: parsed.byGame)
            if let encoded = try? JSONEncoder().encode(cache) {
                try? encoded.write(to: cacheURL, options: .atomic)
            }
        } catch {
            lastError = "No connection. Showing data from \(seed.asOf)."
        }
    }

    /// Overlay fresh claim counts onto the bundled ladders, matching by prize
    /// amount. Levels the CSV does not mention keep their bundled counts.
    private static func apply(claims: [Int: [Int: Int]], to seed: Snapshot,
                              asOf: String) -> Snapshot {
        var touched = false
        let games: [Game] = seed.games.map { game in
            guard let levels = claims[game.number] else { return game }
            touched = true
            var updated = game
            updated.prizes = game.prizes.map { prize in
                guard let claimed = levels[prize.amount] else { return prize }
                return Prize(amount: prize.amount,
                             printed: prize.printed,
                             claimed: min(claimed, prize.printed))
            }
            return updated
        }
        return Snapshot(asOf: touched ? asOf : seed.asOf,
                        collectedAt: seed.collectedAt,
                        games: games,
                        knownUnscoreable: seed.knownUnscoreable,
                        isLive: touched)
    }
}

// MARK: - Cache

private struct ClaimCache: Codable {
    let asOf: String
    /// game number -> prize amount -> claimed
    let byGame: [Int: [Int: Int]]
}

// MARK: - CSV

enum CSVClaims {

    struct Result {
        var asOf: String?
        var byGame: [Int: [Int: Int]] = [:]
        var names: [Int: String] = [:]
    }

    /// The export looks like:
    ///
    ///     "Scratch-Off Prizes as of 08/23/2026"
    ///     "Game Number","Game Name",...,"Prize Level","Total Prizes in Level","Prizes Claimed"
    ///     2124,"Winning 7s",,1,"1","142200",109346
    ///
    /// Rows whose prize level is TOTAL are summary lines and are skipped.
    static func parse(_ text: String) -> Result {
        var result = Result()

        for rawLine in text.split(whereSeparator: \.isNewline) {
            let line = String(rawLine)

            if result.asOf == nil, line.contains("as of") {
                result.asOf = line
                    .components(separatedBy: "as of")
                    .last?
                    .trimmingCharacters(in: CharacterSet(charactersIn: " \"\r\n"))
            }

            let fields = splitRow(line)
            guard fields.count >= 7,
                  let game = Int(fields[0].trimmingCharacters(in: .whitespaces)),
                  let amount = Int(clean(fields[4])),
                  let printed = Int(clean(fields[5])),
                  printed > 0
            else { continue }

            let claimed = Int(clean(fields[6])) ?? 0
            result.byGame[game, default: [:]][amount] = claimed
            result.names[game] = fields[1].trimmingCharacters(in: CharacterSet(charactersIn: "\" "))
        }
        return result
    }

    private static func clean(_ field: String) -> String {
        field.replacingOccurrences(of: "\"", with: "")
            .replacingOccurrences(of: ",", with: "")
            .replacingOccurrences(of: "$", with: "")
            .trimmingCharacters(in: .whitespaces)
    }

    /// Split one CSV row, respecting quoted fields (names contain commas).
    private static func splitRow(_ line: String) -> [String] {
        var fields: [String] = []
        var current = ""
        var inQuotes = false

        for ch in line {
            if ch == "\"" {
                inQuotes.toggle()
                current.append(ch)
            } else if ch == "," && !inQuotes {
                fields.append(current)
                current = ""
            } else {
                current.append(ch)
            }
        }
        fields.append(current)
        return fields
    }
}
