import Foundation

/// Port of `lottery/analyze.py`. Kept deliberately literal - same names, same
/// order, same constants - so the two can be diffed by eye when either changes.
/// `EngineTests` checks it against the Python results carried in the seed.
enum Engine {

    static let defaultCeiling = 5_000

    /// Ceilings the slider steps through. `Int.max` means no ceiling.
    static let ceilings: [Int] = [100, 500, 1_000, 5_000, 25_000, 100_000, Int.max]

    static func ceilingLabel(_ value: Int) -> String {
        value == Int.max ? "all" : "$" + value.formatted(.number.grouping(.automatic))
    }

    /// Federal bands. Winnings are ordinary income and Texas has no state
    /// income tax. The 0% band below $2,000 (the 2026
    /// federal reporting threshold) is an assumption about what gets
    /// reported in practice, not a statement of law.
    static let taxBands: [(ceiling: Int, rate: Double)] =
        [(2_000, 0.0), (5_000, 0.24), (Int.max, 0.37)]

    static func taxRate(_ amount: Int) -> Double {
        for band in taxBands where amount <= band.ceiling { return band.rate }
        return 0.37
    }

    // MARK: - Result

    struct Metrics {
        var originalRtp = 0.0
        var jackpotRtp = 0.0
        var realisticRtp = 0.0
        var exJackpot = 0.0
        var tailRtp = 0.0
        var dependency = 0.0

        var soldFraction = 0.0
        var remainingTickets = 0.0
        var currentRtp = 0.0
        var currentReach = 0.0
        var currentTail = 0.0

        var rareHealth = 0.0
        var topHealth = 0.0
        var score = 0.0

        var topPrize = 0
        var topPrinted = 0
        var topRemaining = 0
        var topOdds: Double?
        var anyPrizeProbability = 0.0

        var evReach = 0.0
        var lossPer100 = 0.0
    }

    // MARK: - Computation

    static func metrics(for game: Game, ceiling: Int = defaultCeiling,
                        afterTax: Bool = false) -> Metrics {
        var m = Metrics()
        guard let top = game.prizes.first, game.tickets > 0, game.price > 0 else { return m }

        let face = Double(game.tickets) * game.price

        var printedValue = 0.0
        var printedCount = 0
        var claimedCount = 0
        for p in game.prizes {
            printedValue += Double(p.amount) * Double(p.printed)
            printedCount += p.printed
            claimedCount += p.claimed
        }

        // Named so they cannot shadow the `printedValue` accumulator above -
        // a local function and a local variable sharing a base name is the
        // kind of thing the compiler rejects.
        func printedValueWhere(_ include: (Int) -> Bool) -> Double {
            game.prizes.reduce(0) { $0 + (include($1.amount) ? Double($1.amount) * Double($1.printed) : 0) }
        }
        func remainingValueWhere(_ include: (Int) -> Bool) -> Double {
            game.prizes.reduce(0) { $0 + (include($1.amount) ? Double($1.amount) * Double($1.remaining) : 0) }
        }

        m.originalRtp = printedValue / face
        m.jackpotRtp = Double(top.amount) * Double(top.printed) / face
        m.realisticRtp = printedValueWhere({ $0 <= ceiling }) / face
        m.exJackpot = m.originalRtp - m.jackpotRtp
        m.tailRtp = m.originalRtp - m.realisticRtp
        m.dependency = m.originalRtp > 0 ? m.jackpotRtp / m.originalRtp : 0

        // Texas does not publish tickets sold. The share of winning prizes
        // claimed stands in for the share of the print run gone. This leans
        // optimistic: a winner sold but never claimed counts here as unsold.
        m.soldFraction = printedCount > 0 ? Double(claimedCount) / Double(printedCount) : 0
        m.remainingTickets = max(Double(game.tickets) * (1 - m.soldFraction), 1)
        let remainingFace = m.remainingTickets * game.price
        let unsold = max(1 - m.soldFraction, 0.02)

        func weighted(where include: (Int) -> Bool) -> Double {
            game.prizes.reduce(0) { sum, p in
                guard include(p.amount) else { return sum }
                let factor = afterTax ? (1 - taxRate(p.amount)) : 1
                return sum + Double(p.amount) * factor * Double(p.remaining)
            }
        }

        m.currentRtp = weighted(where: { _ in true }) / remainingFace
        m.currentReach = weighted(where: { $0 <= ceiling }) / remainingFace
        m.currentTail = m.currentRtp - m.currentReach

        // Ordinary-prize health is omitted on purpose: ordinary prizes are
        // almost the whole prize count, so their remaining share is nearly
        // identical to the sell-through estimate derived from them. It comes
        // out at 1.00 for every game. Rare prizes carry the real signal.
        let rarePrinted = printedValueWhere({ $0 > 1_000 })
        let rareRemaining = remainingValueWhere({ $0 > 1_000 })
        m.rareHealth = (rarePrinted > 0 ? rareRemaining / rarePrinted : 0) / unsold
        m.topHealth = (top.printed > 0 ? Double(top.remaining) / Double(top.printed) : 0) / unsold

        // Ranking score: reachable return on what remains, as cents back per
        // dollar. Health is reported and tagged but deliberately not scored -
        // it rests on a handful of tickets per game. See analyze.py.
        m.score = 100 * m.currentReach

        m.topPrize = top.amount
        m.topPrinted = top.printed
        m.topRemaining = top.remaining
        m.topOdds = top.remaining > 0 ? m.remainingTickets / Double(top.remaining) : nil

        let remainingPrizes = game.prizes.reduce(0) { $0 + $1.remaining }
        m.anyPrizeProbability = clamp(Double(remainingPrizes) / m.remainingTickets, 0, 1)

        m.evReach = m.currentReach * game.price
        m.lossPer100 = 100 * (1 - m.currentReach)
        return m
    }

    private static func clamp(_ x: Double, _ lo: Double, _ hi: Double) -> Double {
        min(max(x, lo), hi)
    }
}
