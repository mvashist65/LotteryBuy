"""
Renders the analysis into a single self-contained HTML page.

The page ships the raw prize ladders rather than pre-computed percentages,
and recomputes every figure in the browser. That is what makes the realistic
ceiling a live control instead of a caption: moving it re-decomposes each
game's return from the underlying prize counts.

Because the same formulas then exist in two languages, the page also carries
the scores Python computed and checks its own arithmetic against them on
load, reporting any drift to the console rather than silently disagreeing
with the command line.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # so this runs from any working directory

from analyze import analyse, load_latest  # noqa: E402

ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")


def payload(result):
    """Lean shape: raw ladders plus Python's own answers for self-checking."""
    games = []
    for g in result["games"]:
        games.append(
            {
                "n": g["game_no"],
                "name": g["name"],
                "price": g["price"],
                "start": g["start_date"],
                "onSale": g["on_sale"],
                "closing": g["closing"],
                "tickets": g["total_tickets"],
                "odds": g["overall_odds"],
                "url": g["source_url"],
                "prizes": [[p["amount"], p["printed"], p["claimed"]] for p in g["prizes"]],
                "checkScore": round(g["score"], 4),
                "checkRealistic": round(g["realistic_rtp"], 6),
            }
        )
    return {
        "asOf": result["as_of"],
        "collectedAt": result["collected_at"],
        "ceiling": result["realistic_ceiling"],
        "taxBands": result["tax_bands"],
        "games": games,
    }


def build():
    result = analyse(load_latest())
    data = json.dumps(payload(result), separators=(",", ":"))
    html = TEMPLATE.replace("__DATA__", data)
    out = os.path.join(ROOT, "dashboard.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("Wrote %s (%.0f KB, %d games)" % (out, len(html) / 1024, len(result["games"])))
    return out


TEMPLATE = r"""<title>Reachable Return</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
:root{
  --paper:#F5F5F1; --raised:#FFFFFF; --ink:#131C26; --ink-2:#4A5560; --ink-3:#78828C;
  --rule:#DCDDD7; --rule-2:#C7C9C2;
  --reach:#2E6B5E; --tail:#9DB3AC; --edge:#CFCEC5;
  --warn:#9A5B14; --warn-bg:#F4E8D6; --bad:#93242A; --bad-bg:#F3DEDE;
  --focus:#2E6B5E;
  --shadow:0 1px 2px rgba(19,28,38,.06),0 4px 14px rgba(19,28,38,.05);
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --paper:#10151A; --raised:#171E25; --ink:#E6E8E4; --ink-2:#A3ACB4; --ink-3:#79838C;
    --rule:#283038; --rule-2:#38424C;
    --reach:#57AE95; --tail:#4E766C; --edge:#2B333B;
    --warn:#D69A4E; --warn-bg:#33281A; --bad:#D9767B; --bad-bg:#331E20;
    --focus:#57AE95;
    --shadow:0 1px 2px rgba(0,0,0,.4),0 4px 14px rgba(0,0,0,.3);
  }
}
:root[data-theme="dark"]{
  --paper:#10151A; --raised:#171E25; --ink:#E6E8E4; --ink-2:#A3ACB4; --ink-3:#79838C;
  --rule:#283038; --rule-2:#38424C;
  --reach:#57AE95; --tail:#4E766C; --edge:#2B333B;
  --warn:#D69A4E; --warn-bg:#33281A; --bad:#D9767B; --bad-bg:#331E20;
  --focus:#57AE95;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 4px 14px rgba(0,0,0,.3);
}

*{box-sizing:border-box}
body{
  margin:0; background:var(--paper); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Helvetica Neue",Arial,sans-serif;
  font-size:15px; line-height:1.5;
  -webkit-text-size-adjust:100%;
}
.num{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-variant-numeric:tabular-nums}
.wrap{max-width:1040px;margin:0 auto;padding:0 16px 64px}

/* ---------- masthead ---------- */
.mast{border-bottom:1px solid var(--rule);background:var(--paper)}
.mast-in{max-width:1040px;margin:0 auto;padding:22px 16px 18px}
.eyebrow{
  font-size:11px;letter-spacing:.14em;text-transform:uppercase;
  color:var(--ink-3);font-weight:600;margin:0 0 6px
}
h1{
  font-size:clamp(26px,6.5vw,40px);line-height:1.05;margin:0 0 10px;
  font-weight:700;letter-spacing:-.02em;text-wrap:balance
}
.dek{margin:0;color:var(--ink-2);max-width:60ch;font-size:15px}
.stamp{
  margin-top:14px;display:flex;flex-wrap:wrap;gap:6px 16px;
  font-size:12px;color:var(--ink-3)
}
.stamp b{color:var(--ink-2);font-weight:500}
.stale{margin:14px 0 0;padding:9px 12px;border-left:2px solid var(--warn);
  background:var(--warn-bg);color:var(--warn);font-size:13px;max-width:60ch}

/* ---------- controls ---------- */
/* Sticky only where there is screen to spare. On a phone the full control
   stack is about 40% of the viewport, so it scrolls away instead. */
.panel{background:var(--paper);border-bottom:1px solid var(--rule)}
@media (min-width:721px){
  .panel{position:sticky;top:0;z-index:20}
}
.panel-in{max-width:1040px;margin:0 auto;padding:12px 16px}
.ctl-row{display:flex;flex-wrap:wrap;gap:14px 22px;align-items:flex-end}
.ctl{display:flex;flex-direction:column;gap:5px;min-width:0}
.ctl > label{
  font-size:10px;letter-spacing:.12em;text-transform:uppercase;
  color:var(--ink-3);font-weight:600
}
.chips{display:flex;flex-wrap:wrap;gap:4px}
.chip{
  font:inherit;font-size:12px;font-weight:500;
  padding:5px 10px;border-radius:2px;cursor:pointer;
  background:transparent;color:var(--ink-2);
  border:1px solid var(--rule-2);
}
.chip[aria-pressed="true"]{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.chip:focus-visible,select:focus-visible,input:focus-visible,button:focus-visible{
  outline:2px solid var(--focus);outline-offset:2px
}
select{
  font:inherit;font-size:13px;padding:6px 8px;border-radius:2px;
  border:1px solid var(--rule-2);background:var(--raised);color:var(--ink)
}
.slider-ctl{flex:1 1 240px;max-width:340px}
.slider-head{display:flex;justify-content:space-between;align-items:baseline;gap:10px}
.slider-val{font-size:13px;font-weight:600}
input[type=range]{width:100%;accent-color:var(--reach);margin:0}
.toggles{display:flex;flex-wrap:wrap;gap:4px}

/* ---------- summary ---------- */
.summary{
  display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
  gap:1px;background:var(--rule);border:1px solid var(--rule);
  margin:22px 0 8px
}
.stat{background:var(--raised);padding:13px 14px}
.stat .k{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);font-weight:600}
.stat .v{font-size:23px;font-weight:600;margin-top:3px;letter-spacing:-.01em}
.stat .s{font-size:12px;color:var(--ink-3);margin-top:1px}

/* ---------- legend ---------- */
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:14px 0 4px;font-size:12px;color:var(--ink-2)}
.legend span{display:flex;align-items:center;gap:6px}
.sw{width:11px;height:11px;flex:none;border-radius:1px}

/* ---------- rows ---------- */
.rows{display:flex;flex-direction:column;gap:1px;background:var(--rule);border:1px solid var(--rule)}
.row{background:var(--raised)}
.row-btn{
  display:block;width:100%;text-align:left;font:inherit;color:inherit;
  background:none;border:0;padding:13px 14px;cursor:pointer
}
.row-btn:hover{background:color-mix(in srgb,var(--reach) 5%,var(--raised))}
.row-top{display:flex;align-items:baseline;gap:10px}
.rank{font-size:12px;color:var(--ink-3);width:2.1em;flex:none;font-weight:500}
.gname{font-weight:600;letter-spacing:-.01em;flex:1 1 auto;min-width:0;text-wrap:balance}
.price{font-size:13px;color:var(--ink-2);font-weight:500;flex:none}
.score{
  flex:none;font-size:13px;font-weight:600;padding:1px 7px;border-radius:2px;
  background:color-mix(in srgb,var(--reach) 14%,transparent);color:var(--reach)
}
.badges{display:flex;flex-wrap:wrap;gap:4px;margin:6px 0 0 calc(2.1em + 10px)}
.badge{font-size:10.5px;font-weight:600;letter-spacing:.05em;text-transform:uppercase;padding:2px 6px;border-radius:2px}
.b-warn{background:var(--warn-bg);color:var(--warn)}
.b-bad{background:var(--bad-bg);color:var(--bad)}
.b-mute{background:color-mix(in srgb,var(--ink) 8%,transparent);color:var(--ink-2)}

.bar{display:flex;height:11px;margin:9px 0 0 calc(2.1em + 10px);background:var(--edge);overflow:hidden}
.seg-reach{background:var(--reach)}
.seg-tail{background:var(--tail)}
.barline{
  display:flex;justify-content:space-between;gap:12px;
  margin:5px 0 0 calc(2.1em + 10px);font-size:12px;color:var(--ink-2)
}
.barline b{color:var(--ink);font-weight:600}

/* ---------- detail ---------- */
.detail{padding:2px 14px 16px calc(2.1em + 24px);border-top:1px dashed var(--rule)}
.detail h4{
  font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);
  font-weight:600;margin:16px 0 7px
}
table{width:100%;border-collapse:collapse;font-size:13px}
.tscroll{overflow-x:auto}
th{
  text-align:right;font-size:10px;letter-spacing:.08em;text-transform:uppercase;
  color:var(--ink-3);font-weight:600;padding:0 0 5px;border-bottom:1px solid var(--rule);white-space:nowrap
}
th:first-child,td:first-child{text-align:left}
td{text-align:right;padding:4px 0;border-bottom:1px solid var(--rule);white-space:nowrap}
td+td,th+th{padding-left:14px}
tr.gone td{color:var(--ink-3)}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:9px 18px;font-size:13px}
.kv div{display:flex;justify-content:space-between;gap:10px;border-bottom:1px dotted var(--rule);padding-bottom:3px}
.kv dt{color:var(--ink-2)}
.kv dd{margin:0;font-weight:600}
.src{display:inline-block;margin-top:14px;font-size:12px;color:var(--reach)}

/* ---------- method ---------- */
.method{margin-top:44px;border-top:1px solid var(--rule);padding-top:26px}
.method h2{font-size:20px;font-weight:700;letter-spacing:-.01em;margin:0 0 4px}
.method h3{font-size:14px;font-weight:600;margin:24px 0 5px}
.method p,.method li{
  font-family:ui-serif,"New York",Georgia,serif;font-size:15.5px;line-height:1.62;
  color:var(--ink-2);max-width:66ch
}
.method p{margin:0 0 11px}
.method ul{margin:0 0 11px;padding-left:20px}
.method code{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:12.5px;background:color-mix(in srgb,var(--ink) 7%,transparent);padding:1px 4px}
.method strong{color:var(--ink);font-weight:600}
.note{
  border-left:2px solid var(--warn);background:var(--warn-bg);
  padding:11px 14px;margin:16px 0
}
.note p{color:var(--warn);margin:0;max-width:62ch}
footer{margin-top:34px;padding-top:16px;border-top:1px solid var(--rule);font-size:12px;color:var(--ink-3)}

@media (max-width:560px){
  .badges,.bar,.barline{margin-left:0}
  .detail{padding-left:14px}
  .row-top{flex-wrap:wrap}
  .gname{flex-basis:100%;order:2}
  .rank{order:1}.price{order:1}.score{order:1;margin-left:auto}
}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>

<header class="mast">
  <div class="mast-in">
    <p class="eyebrow">Texas scratch tickets &middot; official prize data</p>
    <h1>How much of your dollar can you actually reach?</h1>
    <p class="dek">Every scratch game advertises a return. Most of it is real; some of it sits in
      jackpots you will never encounter. This separates the two, from the prize counts Texas
      publishes, and shows what is left on the shelf today.</p>
    <div class="stamp">
      <span>Prizes claimed as of <b id="asOf"></b></span>
      <span>Collected <b id="collected"></b></span>
      <span><b id="ngames"></b> active games</span>
      <span>Source: <b>texaslottery.com</b></span>
    </div>
    <p class="stale" id="staleMsg" hidden></p>
  </div>
</header>

<div class="panel">
  <div class="panel-in">
    <div class="ctl-row">
      <div class="ctl slider-ctl">
        <div class="slider-head">
          <label for="ceil">Reachable prize ceiling</label>
          <span class="slider-val num" id="ceilVal"></span>
        </div>
        <input type="range" id="ceil" min="0" max="6" step="1" value="3">
      </div>
      <div class="ctl">
        <label for="sortBy">Rank by</label>
        <select id="sortBy">
          <option value="score">Reachable return now</option>
          <option value="orig">Advertised return</option>
          <option value="top">Top-prize odds</option>
          <option value="price">Ticket price</option>
        </select>
      </div>
      <div class="ctl">
        <label>Ticket price</label>
        <div class="chips" id="priceChips"></div>
      </div>
      <div class="ctl">
        <label>Filters</label>
        <div class="toggles">
          <button class="chip" id="tClosing" aria-pressed="false">Hide closing</button>
          <button class="chip" id="tSoon" aria-pressed="false">Hide not-yet-on-sale</button>
          <button class="chip" id="tTax" aria-pressed="false">After federal tax</button>
        </div>
      </div>
    </div>
  </div>
</div>

<main class="wrap">
  <div class="summary" id="summary"></div>

  <div class="legend">
    <span><i class="sw" style="background:var(--reach)"></i> Reachable return</span>
    <span><i class="sw" style="background:var(--tail)"></i> Tail return &mdash; prizes above the ceiling</span>
    <span><i class="sw" style="background:var(--edge)"></i> Retailer, operations and the state</span>
  </div>

  <div class="rows" id="rows"></div>

  <section class="method">
    <h2>How these numbers are built</h2>
    <p>Texas publishes, for every scratch game, the number of tickets printed, every prize
      level, how many of each were printed, and how many have been claimed. Those four facts
      are enough to reconstruct the economics exactly &mdash; up to one missing number, which
      matters more than it looks.</p>

    <h3>The layers of return</h3>
    <p><strong>Advertised return</strong> is every printed prize divided by the face value of the
      whole print run. It is exact, and it is the number that flatters the game. A $50 ticket
      carrying four $5,000,000 jackpots books several points of return that no ordinary player
      will ever touch.</p>
    <p><strong>Reachable return</strong> counts only prizes at or below the ceiling you set above.
      <strong>Tail return</strong> is the rest. The two always sum to the advertised figure; the
      slider decides where the line falls. Drag it and watch which games hold their value and
      which collapse &mdash; that gap is the whole point of this page.</p>

    <h3>What is left on the shelf</h3>
    <p>Texas does not publish tickets sold. The standard workaround assumes winning tickets get
      claimed at roughly the rate tickets sell, so the share of prizes claimed stands in for the
      share of the print run gone. Every "current" figure here rests on that assumption.</p>
    <div class="note">
      <p>The estimate leans optimistic. A winning ticket that was sold but never claimed counts
        here as unsold, which leaves prizes in the pool that are really already gone. Treat
        current figures as directional; the underlying prize counts are official and exact.</p>
    </div>

    <h3>Health, and one thing it cannot tell you</h3>
    <p>If rare prizes are being claimed more slowly than the game is selling through, what
      remains is richer than the printed structure suggests. That ratio is the health signal,
      shown per game as <code>rare prize health</code>. A value above 1.0 means large prizes are
      outlasting sales.</p>
    <p>Ordinary-prize health is deliberately excluded. Ordinary prizes make up almost the entire
      prize count, so their remaining share is arithmetically almost the same number as the
      sell-through estimate that was derived from them &mdash; it comes out at 1.00 for every
      game and carries no information. Rare-prize health is also read with one caveat: large
      prizes must be claimed in person at a claim centre, so a slow claim rate partly reflects
      that lag rather than surviving inventory.</p>

    <h3>The ranking</h3>
    <p>Games are ranked by one number: reachable return on what remains. Rare-prize and
      top-prize health are reported per game and shown as a badge, but they do not move the
      order &mdash; they rest on a handful of tickets per game, and a single claim would
      reshuffle the list.</p>

    <h3>Tax</h3>
    <p>Winnings are ordinary federal income; Texas levies no state income tax. The after-tax view
      models 0% below $2,000 (the 2026 federal reporting threshold), 24% to $5,000, and 37% above. The 0% band is a behavioural
      assumption about what gets reported, not a statement of law &mdash; every prize is legally
      taxable.</p>

    <div class="note">
      <p>No game here has positive expected value, and none can. The best available ticket still
        returns roughly 76 cents on the dollar before tax. This exists to make the cost legible,
        not to recommend a purchase. Must be 18 or older to buy a ticket in Texas.</p>
    </div>
  </section>

  <footer>
    <p id="foot"></p>
  </footer>
</main>

<script>
const DATA = __DATA__;
const CEILINGS = [100, 500, 1000, 5000, 25000, 100000, Infinity];
const CEIL_LABEL = ["$100", "$500", "$1,000", "$5,000", "$25,000", "$100,000", "no ceiling"];
const TAX = [[2000, 0], [5000, .24], [Infinity, .37]];

const $ = s => document.querySelector(s);
const fmt = n => n.toLocaleString("en-US");
const pct = (x, d = 2) => (100 * x).toFixed(d) + "%";
const money = x => "$" + x.toLocaleString("en-US", {maximumFractionDigits: 2});
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

function taxRate(a){ for (const [c, r] of TAX) if (a <= c) return r; return .37; }

/* Mirrors analyze.py. The page checks itself against Python's answers on load. */
function compute(g, ceiling, taxOn){
  const face = g.tickets * g.price;
  let printedVal = 0, printedCnt = 0, claimedCnt = 0;
  for (const [a, p, c] of g.prizes){ printedVal += a * p; printedCnt += p; claimedCnt += c; }

  const [ta, tp, tc] = g.prizes[0];
  const topLeft = tp - tc;

  const val = f => g.prizes.reduce((s, [a, p]) => s + (f(a) ? a * p : 0), 0);
  const rem = f => g.prizes.reduce((s, [a, p, c]) => s + (f(a) ? a * (p - c) : 0), 0);

  const originalRtp = printedVal / face;
  const jackpotRtp = ta * tp / face;
  const realisticRtp = val(a => a <= ceiling) / face;

  const sold = printedCnt ? claimedCnt / printedCnt : 0;
  const remTickets = Math.max(g.tickets * (1 - sold), 1);
  const remFace = remTickets * g.price;
  const unsold = Math.max(1 - sold, .02);

  const wt = taxOn ? (a => 1 - taxRate(a)) : (() => 1);
  const remW = f => g.prizes.reduce((s, [a, p, c]) => s + (f(a) ? a * wt(a) * (p - c) : 0), 0);

  const currentRtp = remW(() => true) / remFace;
  const currentReach = remW(a => a <= ceiling) / remFace;
  const currentTail = currentRtp - currentReach;

  const rarePrinted = val(a => a > 1000), rareRem = rem(a => a > 1000);
  const rareHealth = (rarePrinted ? rareRem / rarePrinted : 0) / unsold;
  const topHealth = (tp ? topLeft / tp : 0) / unsold;

  const dep = originalRtp ? jackpotRtp / originalRtp : 0;
  /* Ranking score: reachable return on what remains, nothing else. Health is
     badged, not scored - it rests on a handful of tickets. See analyze.py. */
  const score = 100 * currentReach;

  return {
    originalRtp, jackpotRtp, realisticRtp, exJackpot: originalRtp - jackpotRtp,
    tailRtp: originalRtp - realisticRtp, dependency: dep,
    sold, remTickets, currentRtp, currentReach, currentTail,
    rareHealth, topHealth, score,
    topPrize: ta, topPrinted: tp, topLeft,
    topOdds: topLeft ? remTickets / topLeft : null,
    pAny: clamp(g.prizes.reduce((s, [, p, c]) => s + p - c, 0) / remTickets, 0, 1),
    evReach: currentReach * g.price,
    lossPer100: 100 * (1 - currentReach)
  };
}

const state = {
  ceilIdx: 3, sort: "score", prices: new Set(),
  hideClosing: false, hideSoon: false, tax: false, open: new Set()
};

function visible(){
  return DATA.games.filter(g =>
    (!state.prices.size || state.prices.has(g.price)) &&
    !(state.hideClosing && g.closing) &&
    !(state.hideSoon && !g.onSale));
}

function render(){
  const ceiling = CEILINGS[state.ceilIdx];
  $("#ceilVal").textContent = CEIL_LABEL[state.ceilIdx];

  const list = visible().map(g => ({g, m: compute(g, ceiling, state.tax)}));
  const key = {
    score: x => -x.m.score,
    reach: x => -x.m.currentReach,
    loss: x => x.m.lossPer100,
    orig: x => -x.m.originalRtp,
    top: x => x.m.topOdds === null ? Infinity : x.m.topOdds,
    price: x => -x.g.price
  }[state.sort];
  list.sort((a, b) => key(a) - key(b));

  renderSummary(list, ceiling);
  $("#rows").innerHTML = list.map((x, i) => rowHtml(x, i + 1)).join("") ||
    '<div class="row"><div class="row-btn">No games match these filters.</div></div>';
}

function renderSummary(list, ceiling){
  const best = list.length ? list.reduce((a, b) => a.m.currentReach > b.m.currentReach ? a : b) : null;
  const spread = list.length
    ? Math.max(...list.map(x => x.m.currentReach)) - Math.min(...list.map(x => x.m.currentReach)) : 0;
  const hidden = list.length
    ? list.reduce((s, x) => s + x.m.currentTail, 0) / list.length : 0;
  $("#summary").innerHTML = best ? `
    <div class="stat"><div class="k">Best reachable return</div>
      <div class="v num">${pct(best.m.currentReach, 1)}</div>
      <div class="s">${best.g.name} &middot; $${best.g.price}</div></div>
    <div class="stat"><div class="k">Costs you</div>
      <div class="v num">${money(best.m.lossPer100.toFixed(2))}</div>
      <div class="s">per $100 played, best game</div></div>
    <div class="stat"><div class="k">Spread across games</div>
      <div class="v num">${(100 * spread).toFixed(1)} pts</div>
      <div class="s">best minus worst reachable</div></div>
    <div class="stat"><div class="k">Average out of reach</div>
      <div class="v num">${pct(hidden, 1)}</div>
      <div class="s">return above ${CEIL_LABEL[state.ceilIdx]}</div></div>` : "";
}

function rowHtml({g, m}, rank){
  const open = state.open.has(g.n);
  const reach = 100 * m.currentReach, tail = 100 * m.currentTail;
  const badges = [];
  if (!g.onSale) badges.push(`<span class="badge b-mute">On sale ${g.start}</span>`);
  if (g.closing) badges.push('<span class="badge b-warn">Closing &mdash; still sold</span>');
  if (!m.topLeft) badges.push('<span class="badge b-bad">All top prizes claimed</span>');
  if (m.rareHealth >= 1.35) badges.push('<span class="badge b-mute">Rare prizes surviving</span>');

  return `<div class="row">
    <button class="row-btn" aria-expanded="${open}" data-n="${g.n}">
      <div class="row-top">
        <span class="rank num">${rank}</span>
        <span class="gname">${g.name}</span>
        <span class="price num">$${g.price}</span>
      </div>
      ${badges.length ? `<div class="badges">${badges.join("")}</div>` : ""}
      <div class="bar" role="img" aria-label="Reachable ${pct(m.currentReach,1)}, tail ${pct(m.currentTail,1)}">
        <i class="seg-reach" style="width:${reach.toFixed(2)}%"></i>
        <i class="seg-tail" style="width:${tail.toFixed(2)}%"></i>
      </div>
      <div class="barline">
        <span><b class="num">${pct(m.currentReach, 1)}</b> reachable${
          tail > 0.05 ? ` &middot; <span class="num">${pct(m.currentTail, 1)}</span> tail` : ""}</span>
        <span>loses <b class="num">${money(m.lossPer100.toFixed(2))}</b> per $100</span>
      </div>
    </button>
    ${open ? detailHtml(g, m) : ""}
  </div>`;
}

function detailHtml(g, m){
  const ceiling = CEILINGS[state.ceilIdx];
  const rows = g.prizes.map(([a, p, c]) => {
    const left = p - c;
    return `<tr class="${left ? "" : "gone"}">
      <td class="num">${money(a)}</td>
      <td class="num">${fmt(p)}</td>
      <td class="num">${fmt(c)}</td>
      <td class="num">${fmt(left)}</td>
      <td class="num">${left ? "1 in " + fmt(Math.round(m.remTickets / left)) : "—"}</td>
      <td>${a <= ceiling ? "reachable" : "tail"}</td></tr>`;
  }).join("");

  return `<div class="detail">
    <h4>Structure &mdash; exact, end of production</h4>
    <div class="kv">
      <div><dt>Advertised return</dt><dd class="num">${pct(m.originalRtp)}</dd></div>
      <div><dt>Reachable at ${CEIL_LABEL[state.ceilIdx]}</dt><dd class="num">${pct(m.realisticRtp)}</dd></div>
      <div><dt>Tail above ceiling</dt><dd class="num">${pct(m.tailRtp)}</dd></div>
      <div><dt>Return minus top level</dt><dd class="num">${pct(m.exJackpot)}</dd></div>
      <div><dt>Jackpot dependency</dt><dd class="num">${pct(m.dependency, 1)}</dd></div>
      <div><dt>Tickets printed</dt><dd class="num">${fmt(g.tickets)}</dd></div>
      <div><dt>Overall odds</dt><dd class="num">${g.odds ? "1 in " + g.odds : "—"}</dd></div>
      <div><dt>Started</dt><dd class="num">${g.start || "—"}</dd></div>
    </div>

    <h4>On the shelf now &mdash; estimated</h4>
    <div class="kv">
      <div><dt>Estimated sold</dt><dd class="num">${pct(m.sold, 1)}</dd></div>
      <div><dt>Tickets left</dt><dd class="num">${fmt(Math.round(m.remTickets))}</dd></div>
      <div><dt>Reachable return now</dt><dd class="num">${pct(m.currentReach)}</dd></div>
      <div><dt>Expected value</dt><dd class="num">${money(m.evReach.toFixed(2))} on $${g.price}</dd></div>
      <div><dt>Rare prize health</dt><dd class="num">${m.rareHealth.toFixed(2)}</dd></div>
      <div><dt>Top prize health</dt><dd class="num">${m.topHealth.toFixed(2)}</dd></div>
      <div><dt>Top prizes left</dt><dd class="num">${m.topLeft} of ${m.topPrinted}</dd></div>
      <div><dt>Top prize odds</dt><dd class="num">${m.topOdds ? "1 in " + fmt(Math.round(m.topOdds)) : "none left"}</dd></div>
      <div><dt>Any prize</dt><dd class="num">1 in ${(1 / m.pAny).toFixed(2)}</dd></div>
    </div>

    <h4>Prize ladder</h4>
    <div class="tscroll"><table>
      <thead><tr><th>Prize</th><th>Printed</th><th>Claimed</th><th>Left</th><th>Odds now</th><th>Layer</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>
    <a class="src" href="${g.url}" target="_blank" rel="noopener noreferrer">Official game page &rarr;</a>
  </div>`;
}

/* ---------- wiring ---------- */
$("#asOf").textContent = DATA.asOf;
/* Claim counts move daily. Say so when this build has gone stale. */
(function staleCheck(){
  const m=/^(\d{2})\/(\d{2})\/(\d{4})$/.exec(DATA.asOf||"");
  const t=m?new Date(+m[3],m[1]-1,+m[2]).getTime():Date.parse(DATA.asOf);
  if(isNaN(t))return;
  const days=Math.floor((Date.now()-t)/864e5);
  if(days<7)return;
  const el=document.querySelector("#staleMsg");
  el.textContent="These prize counts are "+days+" days old. Claims move every day, "+
    "so the ranking and odds may have shifted.";
  el.hidden=false;
})();

$("#collected").textContent = new Date(DATA.collectedAt).toLocaleString("en-US",
  {dateStyle: "medium", timeStyle: "short"});
$("#ngames").textContent = DATA.games.length;
$("#foot").textContent =
  "Built from official Texas Lottery prize structures and claim counts, collected " +
  new Date(DATA.collectedAt).toLocaleString("en-US", {dateStyle: "long"}) +
  ". Structural figures are exact; anything describing what remains today is an estimate. " +
  "Not affiliated with the Texas Lottery or the Texas Department of Licensing and Regulation, which runs it.";

$("#priceChips").innerHTML = [...new Set(DATA.games.map(g => g.price))]
  .sort((a, b) => a - b)
  .map(p => `<button class="chip" data-price="${p}" aria-pressed="false">$${p}</button>`).join("");

$("#priceChips").addEventListener("click", e => {
  const b = e.target.closest("[data-price]"); if (!b) return;
  const p = +b.dataset.price;
  state.prices.has(p) ? state.prices.delete(p) : state.prices.add(p);
  b.setAttribute("aria-pressed", state.prices.has(p));
  render();
});

$("#rows").addEventListener("click", e => {
  const b = e.target.closest("[data-n]"); if (!b) return;
  const n = +b.dataset.n;
  state.open.has(n) ? state.open.delete(n) : state.open.add(n);
  render();
});

$("#ceil").addEventListener("input", e => { state.ceilIdx = +e.target.value; render(); });
$("#sortBy").addEventListener("change", e => { state.sort = e.target.value; render(); });

for (const [id, k] of [["#tClosing", "hideClosing"], ["#tSoon", "hideSoon"], ["#tTax", "tax"]]) {
  $(id).addEventListener("click", e => {
    state[k] = !state[k];
    e.currentTarget.setAttribute("aria-pressed", state[k]);
    render();
  });
}

/* Self-check: the browser recomputes what Python already computed. If the two
   implementations have drifted, say so here rather than quietly disagree. */
(function selfCheck(){
  let worstScore = 0, worstReach = 0;
  for (const g of DATA.games){
    const m = compute(g, DATA.ceiling, false);
    worstScore = Math.max(worstScore, Math.abs(m.score - g.checkScore));
    worstReach = Math.max(worstReach, Math.abs(m.realisticRtp - g.checkRealistic));
  }
  const msg = `self-check: max score drift ${worstScore.toFixed(4)}, ` +
              `max reachable-RTP drift ${worstReach.toFixed(6)}`;
  (worstScore > 0.05 || worstReach > 1e-6) ? console.error("MISMATCH " + msg) : console.log(msg);
})();

render();
</script>
"""


if __name__ == "__main__":
    build()
