import SwiftUI

struct GameDetailView: View {
    let game: Game
    let ceiling: Int
    let afterTax: Bool

    @Environment(\.dismiss) private var dismiss

    private var m: Engine.Metrics {
        Engine.metrics(for: game, ceiling: ceiling, afterTax: afterTax)
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    section("WHAT YOU GET BACK")
                    rowGroup([
                        ("Comes back, reachable", Fmt.percent(m.currentReach, decimals: 2)),
                        ("Expected value", "\(Fmt.money(m.evReach, decimals: 2)) on $\(Int(game.price))"),
                        ("Costs you per $100", Fmt.money(m.lossPer100, decimals: 2)),
                        ("Advertised return", Fmt.percent(m.originalRtp, decimals: 2)),
                        ("Locked in the tail", Fmt.percent(m.tailRtp, decimals: 2)),
                        ("Jackpot dependency", Fmt.percent(m.dependency)),
                    ])

                    Text("Advertised return, tail and dependency are exact. Anything about what "
                         + "is left today rests on an estimate of unsold tickets.")
                        .font(.system(size: 11.5).italic())
                        .foregroundStyle(Theme.ink3)
                        .padding(.top, 6)

                    section("ODDS RIGHT NOW")
                    rowGroup([
                        ("Any prize", "1 in \(String(format: "%.2f", 1 / max(m.anyPrizeProbability, .leastNonzeroMagnitude)))"),
                        ("Top prize", m.topOdds.map { "1 in \(Fmt.brief($0))" } ?? "none left"),
                        ("Top prizes left", "\(m.topRemaining) of \(m.topPrinted) · \(Fmt.money(Double(m.topPrize)))"),
                        ("Estimated sold", Fmt.percent(m.soldFraction)),
                        ("Big prizes surviving", String(format: "%.2f×", m.rareHealth)),
                        ("Overall odds", game.odds.map { "1 in \(String(format: "%.2f", $0))" } ?? "—"),
                        ("Started", game.start ?? "—"),
                    ])

                    section("PRIZE LADDER")
                    ladder

                    if let url = URL(string: game.url) {
                        Link("Official game page →", destination: url)
                            .font(.system(size: 13, weight: .medium))
                            .foregroundStyle(Theme.reach)
                            .padding(.top, 16)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 30)
            }
            .background(Theme.paper)
            .navigationTitle(game.name)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button("Done") { dismiss() }.fontWeight(.semibold)
                }
            }
        }
        .tint(Theme.reach)
    }

    // MARK: - Pieces

    private func section(_ title: String) -> some View {
        Text(title)
            .font(.system(size: 10.5, weight: .semibold))
            .kerning(1.2)
            .foregroundStyle(Theme.ink3)
            .padding(.top, 18)
            .padding(.bottom, 7)
    }

    private func rowGroup(_ pairs: [(String, String)]) -> some View {
        VStack(spacing: 0) {
            // Indexed because key paths cannot reach into tuple elements, so
            // `id: \.0` is not a legal identity for a tuple array.
            ForEach(pairs.indices, id: \.self) { i in
                let (label, value) = pairs[i]
                HStack(alignment: .firstTextBaseline) {
                    Text(label)
                        .font(.system(size: 14))
                        .foregroundStyle(Theme.ink2)
                    Spacer(minLength: 12)
                    Text(value)
                        .font(Theme.mono(14, .semibold))
                        .foregroundStyle(Theme.ink)
                        .multilineTextAlignment(.trailing)
                }
                .padding(.vertical, 7)
                Divider().overlay(Theme.rule)
            }
        }
    }

    private var ladder: some View {
        VStack(spacing: 0) {
            HStack {
                Text("PRIZE").frame(maxWidth: .infinity, alignment: .leading)
                Text("LEFT").frame(width: 62, alignment: .trailing)
                Text("ODDS NOW").frame(width: 84, alignment: .trailing)
                Text("").frame(width: 44, alignment: .trailing)
            }
            .font(.system(size: 10, weight: .semibold))
            .kerning(0.7)
            .foregroundStyle(Theme.ink3)
            .padding(.bottom, 5)

            Divider().overlay(Theme.rule)

            ForEach(game.prizes, id: \.self) { prize in
                let reachable = prize.amount <= ceiling
                HStack {
                    Text(Fmt.money(Double(prize.amount)))
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Text(Fmt.count(prize.remaining))
                        .frame(width: 62, alignment: .trailing)
                    Text(prize.remaining > 0
                         ? "1 in \(Fmt.brief(m.remainingTickets / Double(prize.remaining)))"
                         : "—")
                        .frame(width: 84, alignment: .trailing)
                    Text(reachable ? "REACH" : "TAIL")
                        .font(.system(size: 10, weight: .bold))
                        .foregroundStyle(reachable ? Theme.reach : Theme.ink3)
                        .frame(width: 44, alignment: .trailing)
                }
                .font(Theme.mono(13))
                .foregroundStyle(prize.remaining > 0 ? Theme.ink : Theme.ink3)
                .padding(.vertical, 6)

                Divider().overlay(Theme.rule)
            }
        }
    }
}
