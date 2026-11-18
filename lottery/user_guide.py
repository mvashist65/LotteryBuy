"""
Builds appstore/USER_GUIDE.pdf, the three-page guide to the app.

This is the one script here that needs third-party packages, because writing
a typeset PDF by hand is not worth it:

    pip install reportlab pillow
    python3 lottery/user_guide.py

It is not part of refresh.py. Rerun it when the app's name, controls, tax
bands or disclaimers change, or when appstore/screenshots/raw/01-list.png
is retaken, since page one embeds that screenshot.
"""

import io
import os

from PIL import Image as PILImage
from reportlab.lib.colors import Color
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

NAME = "ScratchWise"
CONTACT = "madhu.vashist@gmail.com"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "appstore", "USER_GUIDE.pdf")
SHOT = os.path.join(ROOT, "appstore", "screenshots", "raw", "01-list.png")

INK = Color(0.075, 0.110, 0.149)
INK2 = Color(0.290, 0.333, 0.376)
INK3 = Color(0.471, 0.510, 0.549)
PINE = Color(0.180, 0.420, 0.369)
RULE = Color(0.85, 0.86, 0.84)
PAPER = Color(0.961, 0.961, 0.945)

MARGIN = 70.8
WIDTH = letter[0] - 2 * MARGIN

LABEL = ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=8.5, leading=12,
                       textColor=PINE)
TITLE = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=27, leading=32,
                       textColor=INK, spaceBefore=6)
SUB = ParagraphStyle("sub", fontName="Helvetica", fontSize=11.5, leading=16,
                     textColor=INK3, spaceAfter=14)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=14.5, leading=19,
                    textColor=INK, spaceBefore=16, spaceAfter=7, keepWithNext=1)
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=15.5,
                      textColor=INK2, spaceAfter=8, alignment=TA_LEFT)
# The home-screen column beside the screenshot: slightly tighter so the
# section stays on page one.
SIDE = ParagraphStyle("side", parent=BODY, fontSize=10, leading=14.2, spaceAfter=6)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=9.5, leading=14, textColor=INK3)


def rule():
    return HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=10, spaceAfter=2)


def p(text, style=BODY):
    return Paragraph(text, style)


def screenshot(width):
    """The list screenshot, shrunk so the PDF stays small."""
    src = PILImage.open(SHOT).convert("RGB")
    target = 660
    src = src.resize((target, round(src.height * target / src.width)), PILImage.LANCZOS)
    buf = io.BytesIO()
    src.save(buf, "JPEG", quality=88)
    buf.seek(0)
    return Image(buf, width=width, height=width * src.height / src.width)


def story():
    s = []

    # ---- page one
    s += [
        p("USER GUIDE", LABEL),
        p(NAME, TITLE),
        p("What a Texas scratch-off ticket really returns, and how to read it.", SUB),

        p("What this app is", H2),
        p("Every scratch ticket advertises a return: the share of ticket money the game "
          "pays back in prizes. Most of that number is jackpot money a normal player will "
          "never see. <b>%s splits the return into what you can actually reach and what "
          "is locked in the tail</b>, then ranks every current Texas game by what is left "
          "<i>today</i>, not what was printed at launch." % NAME),
        p("It is an educational tool for people who buy scratch-offs. Everything is "
          "computed from the Texas Lottery's own published data: tickets printed, every "
          "prize level, and how many prizes have been claimed. The app works offline and "
          "collects nothing about you."),
        rule(),
        p("The home screen", H2),
    ]

    shot_w = 150
    left = [
        p("<b>The hero card</b> at the top is the current best answer to “which "
          "ticket?” for the sort you have chosen. It shows the three numbers that "
          "matter: how much comes back, what you lose per $100 played, and the ticket "
          "price.", SIDE),
        p("<b>Each game card</b> shows its rank, price and name, then a bar: the green "
          "segment is the return you can reach, the pale segment is the tail (return "
          "locked in giant prizes), and the grey remainder is money that never comes "
          "back.", SIDE),
        p("<b>Tags</b> appear on some cards. <i>Big prizes surviving</i> means rare "
          "prizes are being claimed more slowly than the game is selling. <i>Closing "
          "— still sold</i> marks a game Texas is winding down. <i>Top prizes "
          "gone</i> means every top prize has been claimed. <i>On sale</i> with a date "
          "marks a game that has not reached stores yet.", SIDE),
        p("<b>The date in the corner</b> is how fresh the claim counts are. Pull down on "
          "the list to refresh straight from the Texas Lottery's daily export; "
          "“LIVE” appears when today's counts loaded. If the counts are seven "
          "or more days old, the app says so.", SIDE),
        p("<b>Tap a price pill</b> to compare only the tickets you would actually buy. "
          "<b>Find a ticket</b> at the bottom searches games by name.", SIDE),
    ]
    table = Table([[left, screenshot(shot_w)]], colWidths=[WIDTH - shot_w - 28, shot_w + 28])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 6),
        ("RIGHTPADDING", (0, 0), (0, 0), 14),
        ("LEFTPADDING", (1, 0), (1, 0), 22),
        ("RIGHTPADDING", (1, 0), (1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    s.append(table)

    # ---- page two onward
    s += [
        p("The REACH slider: the heart of the app", H2),
        p("The slider sets the largest prize you consider realistically reachable: $100, "
          "$500, $1,000, $5,000 (the default), $25,000, $100,000, or no ceiling. Prizes "
          "above the ceiling count as <i>tail</i>. Every figure and every rank recomputes "
          "as you slide."),
        p("Try this once: pull the slider down to $500 and watch the list reorder. Games "
          "whose value rides on ordinary prizes hold steady; games whose advertised return "
          "hides in a handful of jackpots collapse. That gap is what the app exists to "
          "show."),

        p("Sorting and filtering", H2),
        p("<b>Most returned</b> ranks by reachable return on what remains. <b>Best jackpot "
          "odds</b> ranks by the odds of a remaining top prize. <b>Priciest</b> orders by "
          "ticket price."),
        p("The price pills ($1 through $100) narrow the list to tickets you would actually "
          "buy; tap more than one to combine. <b>Hide closing</b> removes games Texas is "
          "still selling while they wind down. <b>After tax</b> recomputes everything with "
          "federal tax applied to prizes: 0% below $2,000, 24% to $5,000, and 37% above. "
          "Texas has no state income tax. The 0% band is an assumption about what gets "
          "reported, not a statement of law."),

        p("The game detail sheet", H2),
        p("Tap any card. <b>What you get back</b> shows reachable return, expected value "
          "on one ticket, cost per $100, the advertised return, how much is locked in the "
          "tail, and jackpot dependency. <b>Odds right now</b> shows the chance of any "
          "prize, the odds of a remaining top prize, how many top prizes are left, how "
          "much of the game is estimated sold, and whether big prizes are surviving faster "
          "than the game is selling through. <b>The prize ladder</b> lists every level "
          "with how many are left and the odds of each as of the latest refresh, each row "
          "labeled REACH or TAIL under your current ceiling. A link at the bottom opens "
          "the official Texas Lottery page for the game."),

        p("The ranking, briefly", H2),
        p("Games are ranked by one number: the reachable return on what remains. "
          "Big-prize survival is shown as a tag and is not part of the rank, because it "
          "rests on a handful of tickets per game and a single claim would reshuffle the "
          "list. The full method, including what the numbers cannot tell you, is one tap "
          "away behind the round <b>i</b> button in the top corner."),

        p("What is exact and what is estimated", H2),
        p("Advertised return, tail, and jackpot dependency are <b>exact</b>: they follow "
          "from the printed prize structure. Anything describing <i>what is left "
          "today</i> is an <b>estimate</b>, because Texas does not publish tickets sold; "
          "the share of prizes claimed stands in for it."),
        p("The estimate leans optimistic. A winning ticket that was sold but never claimed "
          "counts as unsold here, leaving prizes in the pool that are really gone. Read "
          "“now” figures as a well-informed approximation."),

        p("A new game is missing?", H2),
        p("A game that launched after your app version shipped has no known print run, so "
          "it cannot be scored. After a refresh the app counts and names these in a "
          "banner; it does not drop them silently. An app update picks them up. Texas "
          "adds games every few weeks."),

        p("The honest footer", H2),
        p("No scratch game returns more than it costs, and none can. The best ticket in "
          "Texas returns roughly 76 cents on the dollar before tax. %s exists to make the "
          "cost of play legible, not to recommend a purchase. If you play, know exactly "
          "what you are buying." % NAME),
        p("18 or older to play in Texas. If you or someone you know has a gambling "
          "problem, call or text 1-800-GAMBLER, any time."),
        Spacer(1, 6),
        rule(),
        Spacer(1, 4),
        p("%s is not affiliated with or endorsed by the Texas Lottery or the Texas "
          "Department of Licensing and Regulation, which runs it. Questions or "
          "corrections: %s" % (NAME, CONTACT), SMALL),
    ]
    return s


def decorate(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, 54, letter[0] - MARGIN, 54)
    canvas.setFont("Helvetica", 8.5)
    canvas.setFillColor(INK3)
    canvas.drawString(MARGIN, 40, "%s — User Guide" % NAME)
    canvas.drawRightString(letter[0] - MARGIN, 40, "Page %d" % doc.page)
    canvas.restoreState()


def build():
    doc = SimpleDocTemplate(
        OUT, pagesize=letter,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=66, bottomMargin=70,
        title="%s — User Guide" % NAME, author="Madhu Sudan Vashist",
    )
    doc.build(story(), onFirstPage=decorate, onLaterPages=decorate)
    print("Wrote %s (%d KB)" % (OUT, os.path.getsize(OUT) // 1024))


if __name__ == "__main__":
    build()
