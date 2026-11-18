import SwiftUI

struct MethodView: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                // Split into groups: ViewBuilder takes at most 10 children per
                // container, and this section has more paragraphs than that.
                VStack(alignment: .leading, spacing: 0) {
                    Group {
                    para("Texas publishes four things for every scratch game: how many tickets "
                         + "were printed, every prize level, how many of each were printed, and "
                         + "how many have been claimed. That is enough to rebuild the economics "
                         + "exactly — except for one number Texas never publishes.")

                    heading("Reachable versus tail")
                    para("A game's advertised return counts every printed prize, including "
                         + "jackpots you will never meet. Reachable counts only prizes at or "
                         + "below the ceiling on the slider; tail is the rest. Slide it and "
                         + "watch which games hold their value and which collapse. That gap is "
                         + "the whole point.")

                    heading("What is left on the shelf")
                    para("Texas does not publish tickets sold, so the share of prizes claimed "
                         + "stands in for the share of the print run gone. Every \"now\" figure "
                         + "rests on that.")
                    caution("The estimate leans optimistic. A winning ticket sold but never "
                            + "claimed counts here as unsold, leaving prizes in the pool that "
                            + "are really gone.")

                    heading("Where the numbers come from")
                    para("Prize ladders and print runs are bundled with the app, because a "
                         + "print run is fixed once a game is manufactured. Claim counts are "
                         + "fetched straight from the Texas Lottery's own daily export, so "
                         + "pull to refresh talks to the source and nothing in between. A game "
                         + "that launched after this build has no known print run and cannot be "
                         + "scored until the app is updated.")

                    }

                    Group {
                    heading("The ranking")
                    para("Games are ranked by one number: reachable return on what remains. "
                         + "Big-prize survival is shown as a tag, not scored — it rests on a "
                         + "handful of tickets per game, and a single claim would reshuffle "
                         + "the list.")
                    para("Big-prize health asks whether rare prizes are being claimed more "
                         + "slowly than the game is selling through. Ordinary-prize health is "
                         + "deliberately left out: ordinary prizes are almost the entire prize "
                         + "count, so their remaining share is nearly the same number as the "
                         + "sell-through estimate derived from them, and it lands on 1.00 for "
                         + "every game. Read big-prize health with one caveat — large prizes "
                         + "need an in-person claim, so a slow rate partly reflects that lag.")

                    heading("Closing games")
                    para("Texas keeps selling a game while it closes, including after every top "
                         + "prize has been claimed. Those are tagged, and you can filter them out.")

                    heading("Tax")
                    para("Winnings are ordinary federal income and Texas has no state income "
                         + "tax. The after-tax view models 0% below $2,000 (the 2026 federal "
                         + "reporting threshold), 24% to $5,000, and 37% above. The 0% band is an assumption about what gets reported, not a "
                         + "statement of law.")

                    caution("No game here has positive expected value and none can. The best "
                            + "ticket available still returns about 76 cents on the dollar "
                            + "before tax. This exists to make the cost legible, not to "
                            + "recommend a purchase. 18 or older to play.")
                    }
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 30)
            }
            .background(Theme.paper)
            .navigationTitle("How this works")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button("Done") { dismiss() }.fontWeight(.semibold)
                }
            }
        }
        .tint(Theme.reach)
    }

    private func heading(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 14, weight: .semibold))
            .foregroundStyle(Theme.ink)
            .padding(.top, 20)
            .padding(.bottom, 5)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func para(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 15.5, design: .serif))
            .lineSpacing(3)
            .foregroundStyle(Theme.ink2)
            .padding(.bottom, 10)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func caution(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 14.5, design: .serif))
            .lineSpacing(3)
            .foregroundStyle(Theme.warn)
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.warnBg)
            .overlay(Rectangle().fill(Theme.warn).frame(width: 2), alignment: .leading)
            .padding(.vertical, 12)
    }
}
