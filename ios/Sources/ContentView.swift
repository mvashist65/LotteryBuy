import SwiftUI

enum SortOption: String, CaseIterable, Identifiable {
    case score = "Most returned"
    case topOdds = "Best jackpot odds"
    case price = "Priciest"

    var id: String { rawValue }
}

struct ContentView: View {
    @StateObject private var store = Store()

    @State private var query = ""
    @State private var ceilingIndex = 3
    @State private var sort: SortOption = .score
    @State private var selectedPrices: Set<Double> = []
    @State private var hideClosing = false
    @State private var afterTax = false
    @State private var selected: Game?
    @State private var showMethod = false

    private var ceiling: Int { Engine.ceilings[ceilingIndex] }

    /// A ranked row. A struct rather than a tuple because `ForEach` wants an
    /// `Identifiable` element - key paths cannot reach into tuples.
    private struct Row: Identifiable {
        let rank: Int
        let game: Game
        let metrics: Engine.Metrics
        var id: Int { game.id }
    }

    private var rows: [Row] {
        guard let snapshot = store.snapshot else { return [] }
        let q = query.trimmingCharacters(in: .whitespaces).lowercased()

        let filtered = snapshot.games.filter { game in
            (q.isEmpty || game.name.lowercased().contains(q))
                && (selectedPrices.isEmpty || selectedPrices.contains(game.price))
                && !(hideClosing && game.closing)
        }

        let scored = filtered.map {
            (game: $0, metrics: Engine.metrics(for: $0, ceiling: ceiling, afterTax: afterTax))
        }

        let sorted = scored.sorted { a, b in
            switch sort {
            case .score: return a.metrics.score > b.metrics.score
            case .price: return a.game.price > b.game.price
            case .topOdds:
                return (a.metrics.topOdds ?? .infinity) < (b.metrics.topOdds ?? .infinity)
            }
        }

        return sorted.enumerated().map {
            Row(rank: $0.offset + 1, game: $0.element.game, metrics: $0.element.metrics)
        }
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVStack(spacing: 8) {
                    controls
                    if let error = store.lastError { banner(error) }
                    if let age = store.snapshot?.ageInDays, age >= 7, !store.isRefreshing {
                        banner("These prize counts are \(age) days old. Claims move every "
                               + "day, so the ranking and odds may have shifted. Pull down "
                               + "to refresh.")
                    }
                    if !store.unknownGames.isEmpty { unknownBanner }
                    if let best = rows.first { HeroCard(game: best.game, metrics: best.metrics,
                                                       sort: sort, ceiling: ceiling) }
                    sectionCount
                    ForEach(rows) { row in
                        Button { selected = row.game } label: {
                            GameCard(rank: row.rank, game: row.game, metrics: row.metrics)
                        }
                        .buttonStyle(.plain)
                    }
                    if rows.isEmpty { emptyState }
                    footnote
                }
                .padding(.horizontal, 14)
                .padding(.bottom, 24)
            }
            .background(Theme.paper)
            .scrollDismissesKeyboard(.immediately)
            .navigationTitle("ScratchWise")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button { showMethod = true } label: {
                        Image(systemName: "info.circle")
                    }
                    .accessibilityLabel("How these numbers are built")
                }
            }
            .searchable(text: $query, prompt: "Find a ticket")
            .refreshable { await store.refresh() }
            .sheet(item: $selected) { GameDetailView(game: $0, ceiling: ceiling, afterTax: afterTax) }
            .sheet(isPresented: $showMethod) { MethodView() }
        }
        .tint(Theme.reach)
        .task {
            store.load()
            await store.refresh()
        }
    }

    // MARK: - Pieces

    private var controls: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("See how much of each ticket's price comes back in prizes. Tap a price to compare the tickets you'd actually buy.")
                .font(.system(size: 14))
                .foregroundStyle(Theme.ink2)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.bottom, 2)

            HStack(spacing: 11) {
                Text("REACH")
                    .font(.system(size: 11, weight: .semibold))
                    .kerning(1.1)
                    .foregroundStyle(Theme.ink3)
                Slider(
                    value: Binding(
                        get: { Double(ceilingIndex) },
                        set: { ceilingIndex = Int($0.rounded()) }
                    ),
                    in: 0...Double(Engine.ceilings.count - 1),
                    step: 1
                )
                .accessibilityLabel("Reachable prize ceiling")
                Text(Engine.ceilingLabel(ceiling))
                    .font(Theme.mono(13, .semibold))
                    .frame(minWidth: 66, alignment: .trailing)
            }

            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    ForEach(SortOption.allCases) { option in
                        Pill(title: option.rawValue, on: sort == option, dashed: true) {
                            sort = option
                        }
                    }
                    ForEach(availablePrices, id: \.self) { price in
                        Pill(title: "$\(Int(price))", on: selectedPrices.contains(price)) {
                            if selectedPrices.contains(price) { selectedPrices.remove(price) }
                            else { selectedPrices.insert(price) }
                        }
                    }
                    Pill(title: "Hide closing", on: hideClosing) { hideClosing.toggle() }
                    Pill(title: "After tax", on: afterTax) { afterTax.toggle() }
                }
                .padding(.horizontal, 1)
            }
        }
        .padding(.top, 6)
    }

    private var availablePrices: [Double] {
        Array(Set(store.snapshot?.games.map(\.price) ?? [])).sorted()
    }

    private var sectionCount: some View {
        HStack {
            Text("\(rows.count) \(rows.count == 1 ? "GAME" : "GAMES")")
            Spacer()
            if store.isRefreshing {
                Text("REFRESHING")
            } else if let snapshot = store.snapshot {
                Text("AS OF \(snapshot.asOf)\(snapshot.isLive ? " · LIVE" : "")")
            }
        }
        .font(.system(size: 10.5, weight: .semibold))
        .kerning(1.2)
        .foregroundStyle(Theme.ink3)
        .padding(.top, 8)
    }

    private func banner(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 13))
            .foregroundStyle(Theme.warn)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(11)
            .background(Theme.warnBg)
            .overlay(Rectangle().frame(width: 2), alignment: .leading)
            .foregroundStyle(Theme.warn)
    }

    private var unknownBanner: some View {
        banner("\(store.unknownGames.count) game\(store.unknownGames.count == 1 ? "" : "s") "
               + "in today's prize file arrived after this build, so the print run needed to "
               + "score \(store.unknownGames.count == 1 ? "it" : "them") is not known yet: "
               + store.unknownGames.prefix(3).joined(separator: ", ")
               + (store.unknownGames.count > 3 ? "…" : ""))
    }

    private var emptyState: some View {
        Text("No games match. Try clearing the search or price filter.")
            .font(.system(size: 14))
            .foregroundStyle(Theme.ink3)
            .multilineTextAlignment(.center)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 30)
    }

    private var footnote: some View {
        Text("Built from official Texas Lottery prize structures and claim counts. "
             + "Structural figures are exact; anything describing what remains today is an "
             + "estimate. Not affiliated with the Texas Lottery or the Texas Department of "
             + "Licensing and Regulation, which runs it.")
            .font(.system(size: 11.5))
            .foregroundStyle(Theme.ink3)
            .padding(.top, 20)
    }
}

// MARK: - Components

struct Pill: View {
    let title: String
    let on: Bool
    var dashed = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title)
                .font(.system(size: 13, weight: .medium))
                .foregroundStyle(on ? Theme.paper : Theme.ink2)
                .padding(.horizontal, 12)
                .frame(height: 32)
                .background(
                    Capsule().fill(on ? Theme.ink : Color.clear)
                )
                .overlay(
                    Capsule().strokeBorder(
                        on ? Theme.ink : Theme.rule,
                        style: StrokeStyle(lineWidth: 1, dash: dashed && !on ? [3, 2] : [])
                    )
                )
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? [.isSelected] : [])
    }
}

/// The signature device: one bar showing reachable return, tail return, and
/// everything that never comes back, summing to the whole ticket price.
struct ReturnBar: View {
    let reach: Double
    let tail: Double

    var body: some View {
        GeometryReader { geo in
            HStack(spacing: 0) {
                Rectangle().fill(Theme.reach)
                    .frame(width: geo.size.width * min(reach, 1))
                Rectangle().fill(Theme.tail)
                    .frame(width: geo.size.width * min(tail, max(0, 1 - reach)))
                Rectangle().fill(Theme.edge)
            }
        }
        .frame(height: 9)
        .clipShape(Capsule())
        .accessibilityElement()
        .accessibilityLabel("\(Fmt.percent(reach)) reachable, \(Fmt.percent(tail)) tail")
    }
}

struct HeroCard: View {
    let game: Game
    let metrics: Engine.Metrics
    let sort: SortOption
    let ceiling: Int

    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            Text("\(sort.rawValue.uppercased()) · REACHABLE TO \(Engine.ceilingLabel(ceiling).uppercased())")
                .font(.system(size: 10.5, weight: .semibold))
                .kerning(1.2)
                .foregroundStyle(Theme.ink3)
            Text(game.name)
                .font(.system(size: 18, weight: .bold))
                .foregroundStyle(Theme.ink)
            HStack(alignment: .top, spacing: 20) {
                figure(Fmt.percent(metrics.currentReach), "comes back")
                figure(Fmt.money(metrics.lossPer100, decimals: 2), "lost per $100")
                figure("$\(Int(game.price))", "a ticket")
            }
            .padding(.top, 6)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(Theme.raised)
        .clipShape(RoundedRectangle(cornerRadius: 11))
        .overlay(RoundedRectangle(cornerRadius: 11).strokeBorder(Theme.rule))
    }

    private func figure(_ value: String, _ label: String) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(value).font(Theme.mono(21, .semibold)).foregroundStyle(Theme.ink)
            Text(label).font(.system(size: 11)).foregroundStyle(Theme.ink3)
        }
    }
}

struct GameCard: View {
    let rank: Int
    let game: Game
    let metrics: Engine.Metrics

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text("\(rank)")
                    .font(Theme.mono(12))
                    .foregroundStyle(Theme.ink3)
                    .frame(minWidth: 20, alignment: .leading)
                Text("$\(Int(game.price))")
                    .font(Theme.mono(13, .semibold))
                    .foregroundStyle(Theme.ink2)
                Spacer()
            }

            Text(game.name)
                .font(.system(size: 16.5, weight: .semibold))
                .foregroundStyle(Theme.ink)
                .multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.top, 3)

            if !tags.isEmpty {
                HStack(spacing: 5) {
                    ForEach(tags, id: \.text) { tag in
                        Text(tag.text.uppercased())
                            .font(.system(size: 10, weight: .bold))
                            .kerning(0.4)
                            .foregroundStyle(tag.fg)
                            .padding(.horizontal, 6)
                            .padding(.vertical, 3)
                            .background(RoundedRectangle(cornerRadius: 4).fill(tag.bg))
                    }
                }
                .padding(.top, 7)
            }

            ReturnBar(reach: metrics.currentReach, tail: metrics.currentTail)
                .padding(.top, 10)

            HStack {
                Text("\(Fmt.percent(metrics.currentReach)) comes back")
                Spacer()
                Text("loses \(Fmt.money(metrics.lossPer100, decimals: 2)) per $100")
            }
            .font(.system(size: 13))
            .foregroundStyle(Theme.ink2)
            .padding(.top, 6)
        }
        .padding(13)
        .background(Theme.raised)
        .clipShape(RoundedRectangle(cornerRadius: 11))
        .overlay(RoundedRectangle(cornerRadius: 11).strokeBorder(Theme.rule))
    }

    private struct Tag { let text: String; let fg: Color; let bg: Color }

    private var tags: [Tag] {
        var out: [Tag] = []
        if !game.onSale, let start = game.start {
            out.append(Tag(text: "On sale \(start)", fg: Theme.ink2, bg: Theme.ink.opacity(0.08)))
        }
        if game.closing {
            out.append(Tag(text: "Closing — still sold", fg: Theme.warn, bg: Theme.warnBg))
        }
        if metrics.topRemaining == 0 {
            out.append(Tag(text: "Top prizes gone", fg: Theme.bad, bg: Theme.badBg))
        }
        if metrics.rareHealth >= 1.35 {
            out.append(Tag(text: "Big prizes surviving", fg: Theme.ink2, bg: Theme.ink.opacity(0.08)))
        }
        return out
    }
}
