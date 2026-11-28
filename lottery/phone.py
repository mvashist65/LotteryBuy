"""
Builds the iPhone home-screen app.

Separate from dashboard.py on purpose. The web build is a page you read at a
desk; this is a thing you hold in one hand at a counter, deciding between two
tickets. Different job, different layout: search first, one card per game,
detail as a sheet rather than an inline expansion, and the methodology folded
away behind a button instead of running down the page.

Both builds share the same engine and the same payload, so the numbers cannot
drift apart.

Outputs:
  iphone.html      one self-contained file - open it anywhere, no server
  pwa/index.html   same app, wired to a real manifest and service worker so
                   iOS installs it properly and it runs with no signal
  pwa/manifest.json
  pwa/sw.js
"""

import base64
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import icon  # noqa: E402
from analyze import analyse, load_latest  # noqa: E402
from dashboard import payload  # noqa: E402

ROOT = os.path.dirname(HERE)
PWA = os.path.join(ROOT, "pwa")

MANIFEST = {
    "name": "ScratchWise",
    "short_name": "ScratchWise",
    "description": "What a Texas scratch ticket actually returns.",
    "start_url": "./index.html",
    "scope": "./",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#F5F5F1",
    "theme_color": "#2E6B5E",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        {
            "src": "icon-512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "maskable",
        },
    ],
}

SW = """/* Cache-first: the whole app and its data are in index.html, so once it is
   cached the app works with no signal at all. Bump CACHE on every deploy. */
const CACHE = 'reachable-__STAMP__';
const ASSETS = ['./', './index.html', './manifest.json',
                './icon-192.png', './icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(
    caches.match(e.request).then(hit => hit || fetch(e.request).then(res => {
      if (res.ok && new URL(e.request.url).origin === location.origin) {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy));
      }
      return res;
    }).catch(() => caches.match('./index.html')))
  );
});
"""


def _with_csp(html, extra):
    """Fill in the page's Content Security Policy.

    The page is one inline script plus inline styles, and loads nothing from
    anywhere else. The policy says exactly that: only this script may run,
    named by its SHA-256 hash, so anything injected into the page is refused.
    The hash covers the embedded data, so it is recomputed on every build.
    The page must declare <meta charset="utf-8">: a browser hashes the script
    as it decoded it, and without the declaration a server that sends no
    charset makes it guess another encoding, so the hash would not match.
    A <meta> policy cannot set frame-ancestors; that needs a server header,
    which GitHub Pages does not offer.
    """
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert len(scripts) == 1, "expected exactly one inline script"
    digest = base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest()).decode()
    policy = (
        "default-src 'none'; script-src 'sha256-%s'; style-src 'unsafe-inline'; "
        "img-src 'self' data:; %s; base-uri 'none'; form-action 'none'" % (digest, extra)
    )
    return html.replace(
        "__CSP__", '<meta http-equiv="Content-Security-Policy" content="%s">' % policy
    )


def build():
    result = analyse(load_latest())
    data = json.dumps(payload(result), separators=(",", ":"))

    html = TEMPLATE.replace("__DATA__", data).replace("__ICON__", icon.data_uri(180))

    # standalone file: inline manifest, no service worker to register
    single = html.replace(
        "__MANIFEST_LINK__",
        '<link rel="manifest" href="data:application/manifest+json;base64,'
        + _b64(json.dumps(MANIFEST))
        + '">',
    ).replace("__SW_REGISTER__", "")

    single = _with_csp(single, "manifest-src data:")

    out = os.path.join(ROOT, "iphone.html")
    _write(out, single)

    # hosted bundle: real manifest + service worker, so iOS installs it
    os.makedirs(PWA, exist_ok=True)
    hosted = html.replace(
        "__MANIFEST_LINK__", '<link rel="manifest" href="manifest.json">'
    ).replace(
        "__SW_REGISTER__",
        "if ('serviceWorker' in navigator) "
        "addEventListener('load', () => navigator.serviceWorker.register('sw.js'));",
    )
    hosted = _with_csp(hosted, "manifest-src 'self'; worker-src 'self'")
    _write(os.path.join(PWA, "index.html"), hosted)
    _write(os.path.join(PWA, "manifest.json"), json.dumps(MANIFEST, indent=2))
    _write(
        os.path.join(PWA, "sw.js"),
        # stamp with the data date and a hash of the page, so a code-only
        # rebuild still replaces the cached copy on installed phones
        SW.replace(
            "__STAMP__",
            result["as_of"].replace("/", "-")
            + "-"
            + hashlib.sha1(hosted.encode("utf-8")).hexdigest()[:8],
        ),
    )
    for size in (180, 192, 512):
        with open(os.path.join(PWA, "icon-%d.png" % size), "wb") as f:
            f.write(icon.app_icon(size))

    print("Wrote %s (%.0f KB)" % (out, os.path.getsize(out) / 1024))
    print("Wrote %s/ (index.html, manifest.json, sw.js, 3 icons)" % PWA)
    return out


def _b64(s):
    import base64

    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def _write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


TEMPLATE = r"""<meta charset="utf-8">
<title>ScratchWise</title>
__CSP__
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,maximum-scale=5">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="ScratchWise">
<meta name="theme-color" content="#F5F5F1" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#10151A" media="(prefers-color-scheme: dark)">
<link rel="apple-touch-icon" href="__ICON__">
<link rel="icon" href="__ICON__">
__MANIFEST_LINK__
<style>
:root{
  --paper:#F5F5F1; --raised:#FFFFFF; --sunk:#ECEDE7;
  --ink:#131C26; --ink-2:#4A5560; --ink-3:#78828C;
  --rule:#DCDDD7; --rule-2:#C7C9C2;
  --reach:#2E6B5E; --tail:#9DB3AC; --edge:#CFCEC5;
  --warn:#9A5B14; --warn-bg:#F4E8D6; --bad:#93242A; --bad-bg:#F3DEDE;
  --scrim:rgba(19,28,38,.34);
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --paper:#10151A; --raised:#171E25; --sunk:#0A0E12;
    --ink:#E6E8E4; --ink-2:#A3ACB4; --ink-3:#79838C;
    --rule:#283038; --rule-2:#38424C;
    --reach:#57AE95; --tail:#4E766C; --edge:#2B333B;
    --warn:#D69A4E; --warn-bg:#33281A; --bad:#D9767B; --bad-bg:#331E20;
    --scrim:rgba(0,0,0,.6);
  }
}
:root[data-theme="dark"]{
  --paper:#10151A; --raised:#171E25; --sunk:#0A0E12;
  --ink:#E6E8E4; --ink-2:#A3ACB4; --ink-3:#79838C;
  --rule:#283038; --rule-2:#38424C;
  --reach:#57AE95; --tail:#4E766C; --edge:#2B333B;
  --warn:#D69A4E; --warn-bg:#33281A; --bad:#D9767B; --bad-bg:#331E20;
  --scrim:rgba(0,0,0,.6);
}

*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0}
body{
  background:var(--paper);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Helvetica Neue",Arial,sans-serif;
  font-size:16px;line-height:1.45;
  -webkit-text-size-adjust:100%;overscroll-behavior-y:none;
}
.num{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-variant-numeric:tabular-nums}
button,input,select{font:inherit;color:inherit}
button{background:none;border:0;padding:0;cursor:pointer}
:focus-visible{outline:2px solid var(--reach);outline-offset:2px}

/* the app is a phone-width column even on a big screen */
.app{max-width:520px;margin:0 auto;min-height:100vh;min-height:100dvh;background:var(--paper)}

/* ---------- header ---------- */
.top{
  position:sticky;top:0;z-index:30;background:var(--paper);
  border-bottom:1px solid var(--rule);
  padding:max(10px,env(safe-area-inset-top)) 14px 10px;
  padding-left:max(14px,env(safe-area-inset-left));
  padding-right:max(14px,env(safe-area-inset-right));
}
.top-row{display:flex;align-items:center;gap:10px;min-height:34px}
.brand{font-size:17px;font-weight:700;letter-spacing:-.02em;flex:1 1 auto}
.intro{margin:10px 14px 2px;font-size:14px;line-height:1.4;color:var(--ink2)}
.asof{font-size:11px;color:var(--ink-3)}
.iconbtn{
  width:38px;height:38px;flex:none;border-radius:50%;
  display:grid;place-items:center;font-size:15px;font-weight:700;
  color:var(--ink-2);border:1px solid var(--rule-2)
}
.iconbtn:active{background:var(--sunk)}

.search{position:relative;margin-top:9px}
.search input{
  width:100%;height:44px;padding:0 40px 0 13px;
  background:var(--sunk);border:1px solid var(--rule);border-radius:9px;
  font-size:16px; /* 16px or iOS zooms on focus */
}
.search input::placeholder{color:var(--ink-3)}
.search .clear{
  position:absolute;right:4px;top:4px;width:36px;height:36px;
  border-radius:50%;color:var(--ink-3);font-size:17px;display:none;place-items:center
}
.search.has .clear{display:grid}

.ceil{display:flex;align-items:center;gap:11px;margin-top:11px}
.ceil label{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--ink-3);font-weight:600;flex:none}
.ceil input[type=range]{flex:1 1 auto;accent-color:var(--reach);height:30px;margin:0}
.ceil .v{font-size:13px;font-weight:600;flex:none;min-width:5.4em;text-align:right}

.strip{
  display:flex;gap:6px;overflow-x:auto;margin:9px -14px 0;padding:1px 14px 2px;
  scrollbar-width:none;-webkit-overflow-scrolling:touch
}
.strip::-webkit-scrollbar{display:none}
.pill{
  flex:none;height:32px;padding:0 12px;border-radius:16px;
  border:1px solid var(--rule-2);font-size:13px;font-weight:500;color:var(--ink-2);
  display:inline-flex;align-items:center;white-space:nowrap
}
.pill[aria-pressed="true"]{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.pill.sortpill{border-style:dashed}

/* ---------- install hint ---------- */
.install{
  display:none;align-items:flex-start;gap:10px;margin:12px 14px 0;padding:11px 12px;
  background:var(--warn-bg);border-left:2px solid var(--warn);font-size:13px;color:var(--warn)
}
.install.show{display:flex}
.install p{margin:0;flex:1}
.install b{font-weight:700}
.install button{color:var(--warn);font-size:17px;line-height:1;padding:2px 4px;flex:none}

/* ---------- hero ---------- */
.hero{
  margin:12px 14px 0;padding:14px;background:var(--raised);
  border:1px solid var(--rule);border-radius:11px
}
.hero .k{font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);font-weight:600}
.hero .nm{font-size:18px;font-weight:700;letter-spacing:-.01em;margin-top:3px;text-wrap:balance}
.hero .figs{display:flex;gap:20px;margin-top:9px}
.hero .fig .n{font-size:22px;font-weight:600;letter-spacing:-.01em}
.hero .fig .l{font-size:11px;color:var(--ink-3);margin-top:-1px}

/* ---------- list ---------- */
.count{
  margin:16px 14px 7px;font-size:10.5px;letter-spacing:.12em;
  text-transform:uppercase;color:var(--ink-3);font-weight:600
}
.list{display:flex;flex-direction:column;gap:8px;padding:0 14px}
.card{
  width:100%;text-align:left;background:var(--raised);
  border:1px solid var(--rule);border-radius:11px;padding:12px 13px;
  display:block
}
.card:active{background:var(--sunk)}
.c-top{display:flex;align-items:baseline;gap:8px}
.c-rank{font-size:12px;color:var(--ink-3);font-weight:500;min-width:1.6em}
.c-price{font-size:13px;font-weight:600;color:var(--ink-2)}
.c-score{
  margin-left:auto;font-size:13px;font-weight:700;padding:2px 8px;border-radius:11px;
  background:color-mix(in srgb,var(--reach) 15%,transparent);color:var(--reach)
}
.c-name{font-size:16.5px;font-weight:600;letter-spacing:-.01em;margin-top:3px;text-wrap:balance}
.c-badges{display:flex;flex-wrap:wrap;gap:5px;margin-top:7px}
.tag{font-size:10px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;padding:3px 6px;border-radius:4px}
.t-warn{background:var(--warn-bg);color:var(--warn)}
.t-bad{background:var(--bad-bg);color:var(--bad)}
.t-mute{background:color-mix(in srgb,var(--ink) 8%,transparent);color:var(--ink-2)}
.c-bar{display:flex;height:9px;border-radius:5px;overflow:hidden;background:var(--edge);margin-top:10px}
.c-bar i{display:block}
.s-reach{background:var(--reach)}
.s-tail{background:var(--tail)}
.c-foot{display:flex;justify-content:space-between;gap:10px;margin-top:6px;font-size:13px;color:var(--ink-2)}
.c-foot b{color:var(--ink);font-weight:600}
.empty{margin:24px 14px;color:var(--ink-3);font-size:14px;text-align:center}
.tail-end{
  margin:20px 14px max(24px,env(safe-area-inset-bottom));
  font-size:11.5px;color:var(--ink-3);line-height:1.5
}

/* ---------- sheet ---------- */
.sheet{
  position:fixed;inset:0;z-index:60;display:flex;flex-direction:column;
  background:var(--paper);transform:translateY(100%);
  transition:transform .26s cubic-bezier(.32,.72,0,1);
  visibility:hidden
}
.sheet.open{transform:none;visibility:visible}
.sheet-top{
  position:sticky;top:0;background:var(--paper);border-bottom:1px solid var(--rule);
  padding:max(10px,env(safe-area-inset-top)) 14px 10px;
  display:flex;align-items:center;gap:12px;flex:none
}
.sheet-title{font-size:16px;font-weight:700;letter-spacing:-.01em;flex:1;text-wrap:balance}
.done{font-size:15px;font-weight:600;color:var(--reach);padding:8px 2px;flex:none}
.sheet-body{
  flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;
  padding:0 14px max(30px,env(safe-area-inset-bottom))
}
.sec{
  margin-top:18px;font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;
  color:var(--ink-3);font-weight:600
}
.kv{margin:7px 0 0}
.kv div{display:flex;justify-content:space-between;gap:12px;padding:7px 0;border-bottom:1px solid var(--rule)}
.kv dt{color:var(--ink-2);font-size:14px}
.kv dd{margin:0;font-weight:600;font-size:14px;text-align:right}
.est{font-size:11.5px;color:var(--ink-3);margin:6px 0 0;font-style:italic}
.tscroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:7px}
th{text-align:right;font-size:10px;letter-spacing:.07em;text-transform:uppercase;color:var(--ink-3);
   font-weight:600;padding:0 0 5px;border-bottom:1px solid var(--rule);white-space:nowrap}
th:first-child,td:first-child{text-align:left}
td{text-align:right;padding:6px 0;border-bottom:1px solid var(--rule);white-space:nowrap}
td+td,th+th{padding-left:10px}
tr.gone td{color:var(--ink-3)}
.layer{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.04em}
.l-reach{color:var(--reach)}
.l-tail{color:var(--ink-3)}
.srclink{display:inline-block;margin-top:16px;font-size:13px;color:var(--reach);font-weight:500}
.prose p,.prose li{font-family:ui-serif,"New York",Georgia,serif;font-size:15.5px;line-height:1.6;color:var(--ink-2)}
.prose p{margin:0 0 10px}
.prose ul{margin:0 0 10px;padding-left:19px}
.prose strong{color:var(--ink);font-weight:600}
.prose h3{font-size:14px;font-weight:600;margin:20px 0 5px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Helvetica Neue",Arial,sans-serif;color:var(--ink)}
.caution{border-left:2px solid var(--warn);background:var(--warn-bg);padding:10px 12px;margin:14px 0}
.caution p{color:var(--warn);margin:0;font-size:14.5px}
@media (prefers-reduced-motion:reduce){.sheet{transition:none}}
</style>

<div class="app">
  <header class="top">
    <div class="top-row">
      <div class="brand">ScratchWise</div>
      <div class="asof">as of <span id="asOf" class="num"></span></div>
      <button class="iconbtn" id="infoBtn" aria-label="How these numbers are built">i</button>
    </div>
    <div class="search" id="searchWrap">
      <input id="q" type="search" inputmode="search" autocomplete="off"
             autocorrect="off" autocapitalize="off" spellcheck="false"
             placeholder="Find a ticket" aria-label="Find a ticket by name">
      <button class="clear" id="clearQ" aria-label="Clear search">&times;</button>
    </div>
    <div class="ceil">
      <label for="ceil">Reach</label>
      <input type="range" id="ceil" min="0" max="6" step="1" value="3"
             aria-label="Reachable prize ceiling">
      <span class="v num" id="ceilVal"></span>
    </div>
    <div class="strip" id="strip"></div>
  </header>

  <div class="install" id="stale"><p id="staleMsg"></p></div>
  <div class="install" id="install">
    <p><b>Add to Home Screen</b> from the Share menu &mdash; runs full screen and works with no signal.</p>
    <button id="dismissInstall" aria-label="Dismiss">&times;</button>
  </div>

  <p class="intro">See how much of each ticket&rsquo;s price comes back in prizes. Tap a price to compare the tickets you&rsquo;d actually buy.</p>

  <div id="hero"></div>
  <div class="count" id="count"></div>
  <div class="list" id="list"></div>
  <p class="tail-end" id="footNote"></p>
</div>

<section class="sheet" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sheetTitle" aria-hidden="true">
  <div class="sheet-top">
    <div class="sheet-title" id="sheetTitle"></div>
    <button class="done" id="sheetDone">Done</button>
  </div>
  <div class="sheet-body" id="sheetBody"></div>
</section>

<script>
const DATA = __DATA__;
const CEILINGS=[100,500,1000,5000,25000,100000,Infinity];
const CEIL_LABEL=["$100","$500","$1,000","$5,000","$25,000","$100,000","all"];
const TAX=[[2000,0],[5000,.24],[Infinity,.37]];

const $=s=>document.querySelector(s);
const fmt=n=>n.toLocaleString("en-US");
const pct=(x,d=1)=>(100*x).toFixed(d)+"%";
const money=x=>"$"+Number(x).toLocaleString("en-US",{maximumFractionDigits:2});
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
/* 1,334,991 -> 1.3M. Keeps the odds column inside a phone screen. */
function brief(n){
  n=Math.round(n);
  if(n>=1e6)return (n/1e6).toFixed(n>=1e7?0:1).replace(/\.0$/,"")+"M";
  if(n>=1e4)return (n/1e3).toFixed(0)+"K";
  if(n>=1e3)return (n/1e3).toFixed(1).replace(/\.0$/,"")+"K";
  return fmt(n);
}
function taxRate(a){for(const[c,r]of TAX)if(a<=c)return r;return .37;}

/* Mirrors analyze.py; verified against it on load. */
function compute(g,ceiling,taxOn){
  const face=g.tickets*g.price;
  let pv=0,pc=0,cc=0;
  for(const[a,p,c]of g.prizes){pv+=a*p;pc+=p;cc+=c;}
  const[ta,tp,tc]=g.prizes[0], topLeft=tp-tc;
  const val=f=>g.prizes.reduce((s,[a,p])=>s+(f(a)?a*p:0),0);
  const rem=f=>g.prizes.reduce((s,[a,p,c])=>s+(f(a)?a*(p-c):0),0);

  const originalRtp=pv/face, jackpotRtp=ta*tp/face;
  const realisticRtp=val(a=>a<=ceiling)/face;
  const sold=pc?cc/pc:0;
  const remTickets=Math.max(g.tickets*(1-sold),1);
  const remFace=remTickets*g.price, unsold=Math.max(1-sold,.02);

  const wt=taxOn?(a=>1-taxRate(a)):(()=>1);
  const remW=f=>g.prizes.reduce((s,[a,p,c])=>s+(f(a)?a*wt(a)*(p-c):0),0);

  const currentRtp=remW(()=>true)/remFace;
  const currentReach=remW(a=>a<=ceiling)/remFace;
  const rarePrinted=val(a=>a>1000), rareRem=rem(a=>a>1000);
  const rareHealth=(rarePrinted?rareRem/rarePrinted:0)/unsold;
  const topHealth=(tp?topLeft/tp:0)/unsold;

  const dep=originalRtp?jackpotRtp/originalRtp:0;
  /* Ranking score: reachable return on what remains, nothing else. Health is
     badged, not scored - it rests on a handful of tickets. See analyze.py. */
  const score=100*currentReach;

  return{originalRtp,jackpotRtp,realisticRtp,exJackpot:originalRtp-jackpotRtp,
    tailRtp:originalRtp-realisticRtp,dependency:dep,sold,remTickets,
    currentRtp,currentReach,currentTail:currentRtp-currentReach,
    rareHealth,topHealth,score,topPrize:ta,topPrinted:tp,topLeft,
    topOdds:topLeft?remTickets/topLeft:null,
    pAny:clamp(g.prizes.reduce((s,[,p,c])=>s+p-c,0)/remTickets,0,1),
    evReach:currentReach*g.price, lossPer100:100*(1-currentReach)};
}

const SORTS=[["score","Most returned"],["top","Best jackpot odds"],["price","Priciest"]];
const state={ceilIdx:3,sort:"score",prices:new Set(),q:"",
             hideClosing:false,tax:false};

function visible(){
  const q=state.q.trim().toLowerCase();
  return DATA.games.filter(g=>
    (!q||g.name.toLowerCase().includes(q))&&
    (!state.prices.size||state.prices.has(g.price))&&
    !(state.hideClosing&&g.closing));
}

function render(){
  const ceiling=CEILINGS[state.ceilIdx];
  $("#ceilVal").textContent=CEIL_LABEL[state.ceilIdx];
  $("#searchWrap").classList.toggle("has",!!state.q);

  const rows=visible().map(g=>({g,m:compute(g,ceiling,state.tax)}));
  const key={score:x=>-x.m.score, reach:x=>-x.m.currentReach, loss:x=>x.m.lossPer100,
             top:x=>x.m.topOdds===null?Infinity:x.m.topOdds, price:x=>-x.g.price}[state.sort];
  rows.sort((a,b)=>key(a)-key(b));

  const best=rows[0];
  $("#hero").innerHTML=best?`<div class="hero">
      <div class="k">${esc(SORTS.find(s=>s[0]===state.sort)[1])} &middot; reachable to ${CEIL_LABEL[state.ceilIdx]}</div>
      <div class="nm">${esc(best.g.name)}</div>
      <div class="figs">
        <div class="fig"><div class="n num">${pct(best.m.currentReach)}</div><div class="l">comes back</div></div>
        <div class="fig"><div class="n num">${money(best.m.lossPer100.toFixed(2))}</div><div class="l">lost per $100</div></div>
        <div class="fig"><div class="n num">$${best.g.price}</div><div class="l">a ticket</div></div>
      </div></div>`:"";

  $("#count").textContent=rows.length+(rows.length===1?" game":" games");
  $("#list").innerHTML=rows.map((x,i)=>card(x,i+1)).join("")||
    '<p class="empty">No games match. Try clearing the search or price filter.</p>';
}

function card({g,m},rank){
  const tags=[];
  if(!g.onSale)tags.push(`<span class="tag t-mute">On sale ${esc(g.start)}</span>`);
  if(g.closing)tags.push('<span class="tag t-warn">Closing &mdash; still sold</span>');
  if(!m.topLeft)tags.push('<span class="tag t-bad">Top prizes gone</span>');
  if(m.rareHealth>=1.35)tags.push('<span class="tag t-mute">Big prizes surviving</span>');
  return `<button class="card" data-n="${g.n}">
    <div class="c-top"><span class="c-rank num">${rank}</span>
      <span class="c-price num">$${g.price}</span></div>
    <div class="c-name">${esc(g.name)}</div>
    ${tags.length?`<div class="c-badges">${tags.join("")}</div>`:""}
    <div class="c-bar" role="img" aria-label="${pct(m.currentReach)} reachable, ${pct(m.currentTail)} tail">
      <i class="s-reach" style="width:${(100*m.currentReach).toFixed(2)}%"></i>
      <i class="s-tail" style="width:${(100*m.currentTail).toFixed(2)}%"></i></div>
    <div class="c-foot"><span><b class="num">${pct(m.currentReach)}</b> comes back</span>
      <span>loses <b class="num">${money(m.lossPer100.toFixed(2))}</b> per $100</span></div>
  </button>`;
}

/* ---------- sheet ---------- */
let lastFocus=null;
function openSheet(title,html){
  lastFocus=document.activeElement;
  $("#sheetTitle").textContent=title;
  $("#sheetBody").innerHTML=html;
  $("#sheetBody").scrollTop=0;
  const s=$("#sheet");
  s.classList.add("open");s.setAttribute("aria-hidden","false");
  $("#sheetDone").focus();
}
function closeSheet(){
  const s=$("#sheet");
  s.classList.remove("open");s.setAttribute("aria-hidden","true");
  if(lastFocus)lastFocus.focus();
}
$("#sheetDone").addEventListener("click",closeSheet);
addEventListener("keydown",e=>{if(e.key==="Escape"&&$("#sheet").classList.contains("open"))closeSheet();});

function gameSheet(g){
  const m=compute(g,CEILINGS[state.ceilIdx],state.tax);
  const ladder=g.prizes.map(([a,p,c])=>{
    const left=p-c, reach=a<=CEILINGS[state.ceilIdx];
    // Four columns, all abbreviated: at 375px a fifth column or a fully spelled
    // "1 in 1,334,991" pushes the row past the screen edge.
    return `<tr class="${left?"":"gone"}"><td class="num">${money(a)}</td>
      <td class="num">${fmt(left)}</td>
      <td class="num">${left?"1 in "+brief(m.remTickets/left):"—"}</td>
      <td><span class="layer ${reach?"l-reach":"l-tail"}">${reach?"reach":"tail"}</span></td></tr>`;
  }).join("");

  return `<p class="sec">What you get back</p>
  <dl class="kv">
    <div><dt>Comes back, reachable</dt><dd class="num">${pct(m.currentReach,2)}</dd></div>
    <div><dt>Expected value</dt><dd class="num">${money(m.evReach.toFixed(2))} on $${g.price}</dd></div>
    <div><dt>Costs you per $100</dt><dd class="num">${money(m.lossPer100.toFixed(2))}</dd></div>
    <div><dt>Advertised return</dt><dd class="num">${pct(m.originalRtp,2)}</dd></div>
    <div><dt>Locked in the tail</dt><dd class="num">${pct(m.tailRtp,2)}</dd></div>
    <div><dt>Jackpot dependency</dt><dd class="num">${pct(m.dependency,1)}</dd></div>
  </dl>
  <p class="est">Advertised return, tail and dependency are exact. Anything about what
     is left today rests on an estimate of unsold tickets.</p>

  <p class="sec">Odds right now</p>
  <dl class="kv">
    <div><dt>Any prize</dt><dd class="num">1 in ${(1/m.pAny).toFixed(2)}</dd></div>
    <div><dt>Top prize</dt><dd class="num">${m.topOdds?"1 in "+fmt(Math.round(m.topOdds)):"none left"}</dd></div>
    <div><dt>Top prizes left</dt><dd class="num">${m.topLeft} of ${m.topPrinted} &middot; ${money(m.topPrize)}</dd></div>
    <div><dt>Estimated sold</dt><dd class="num">${pct(m.sold)}</dd></div>
    <div><dt>Big prizes surviving</dt><dd class="num">${m.rareHealth.toFixed(2)}&times;</dd></div>
    <div><dt>Ticket price</dt><dd class="num">$${g.price}</dd></div>
    <div><dt>Started</dt><dd class="num">${esc(g.start||"—")}</dd></div>
  </dl>

  <p class="sec">Prize ladder</p>
  <div class="tscroll"><table><thead><tr><th>Prize</th><th>Left</th><th>Odds now</th><th></th></tr></thead>
  <tbody>${ladder}</tbody></table></div>
  <a class="srclink" href="${esc(g.url)}" target="_blank" rel="noopener noreferrer">Official game page &rarr;</a>`;
}

const INFO=`<div class="prose">
  <p>Texas publishes four things for every scratch game: how many tickets were printed,
     every prize level, how many of each were printed, and how many have been claimed.
     That is enough to rebuild the economics exactly &mdash; except for one number Texas
     never publishes.</p>
  <h3>Reachable versus tail</h3>
  <p>A game's advertised return counts every printed prize, including jackpots you will
     never meet. <strong>Reachable</strong> counts only prizes at or below the ceiling on
     the slider; <strong>tail</strong> is the rest. Slide it and watch which games hold
     their value and which collapse. That gap is the whole point.</p>
  <h3>What is left on the shelf</h3>
  <p>Texas does not publish tickets sold, so the share of prizes claimed stands in for the
     share of the print run gone. Every "now" figure rests on that.</p>
  <div class="caution"><p>The estimate leans optimistic. A winning ticket sold but never
     claimed counts here as unsold, leaving prizes in the pool that are really gone.</p></div>
  <h3>The ranking</h3>
  <p>Games are ranked by one number: reachable return on what remains. Big-prize survival
     is shown as a tag, not scored &mdash; it rests on a handful of tickets per game, and a
     single claim would reshuffle the list.</p>
  <h3>Closing games</h3>
  <p>Texas keeps selling a game while it closes, including after every top prize is claimed.
     Those are tagged, and you can filter them out.</p>
  <h3>Tax</h3>
  <p>Winnings are ordinary federal income and Texas has no state income tax. The after-tax
     view models 0% below $2,000 (the 2026 federal reporting threshold), 24% to $5,000, 37% above.
     The 0% band is an assumption about what gets reported, not a statement of law.</p>
  <div class="caution"><p>No game here has positive expected value and none can. The best
     ticket available still returns about 76 cents on the dollar before tax. This exists to
     make the cost legible, not to recommend a purchase. 18 or older to play.</p></div>
</div>`;

/* ---------- wiring ---------- */
$("#asOf").textContent=DATA.asOf;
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
  document.querySelector("#stale").classList.add("show");
})();

$("#footNote").textContent=
  "Built from official Texas Lottery prize structures and claim counts, collected "+
  new Date(DATA.collectedAt).toLocaleString("en-US",{dateStyle:"long"})+
  ". Structural figures are exact; anything describing what remains today is an estimate. "+
  "Not affiliated with the Texas Lottery or the Texas Department of Licensing and Regulation, which runs it.";

$("#strip").innerHTML=
  SORTS.map(([v,l])=>`<button class="pill sortpill" data-sort="${v}" aria-pressed="${v==="score"}">${l}</button>`).join("")+
  [...new Set(DATA.games.map(g=>g.price))].sort((a,b)=>a-b)
    .map(p=>`<button class="pill" data-price="${p}" aria-pressed="false">$${p}</button>`).join("")+
  `<button class="pill" data-flag="hideClosing" aria-pressed="false">Hide closing</button>`+
  `<button class="pill" data-flag="tax" aria-pressed="false">After tax</button>`;

$("#strip").addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  if(b.dataset.sort){
    state.sort=b.dataset.sort;
    $("#strip").querySelectorAll("[data-sort]").forEach(x=>
      x.setAttribute("aria-pressed",x.dataset.sort===state.sort));
  }else if(b.dataset.price){
    const p=+b.dataset.price;
    state.prices.has(p)?state.prices.delete(p):state.prices.add(p);
    b.setAttribute("aria-pressed",state.prices.has(p));
  }else if(b.dataset.flag){
    state[b.dataset.flag]=!state[b.dataset.flag];
    b.setAttribute("aria-pressed",state[b.dataset.flag]);
  }
  render();
});

$("#list").addEventListener("click",e=>{
  const b=e.target.closest("[data-n]");if(!b)return;
  const g=DATA.games.find(x=>x.n===+b.dataset.n);
  openSheet(g.name,gameSheet(g));
});
$("#infoBtn").addEventListener("click",()=>openSheet("How these numbers are built",INFO));

$("#ceil").addEventListener("input",e=>{state.ceilIdx=+e.target.value;render();});
$("#q").addEventListener("input",e=>{state.q=e.target.value;render();});
$("#clearQ").addEventListener("click",()=>{state.q="";$("#q").value="";$("#q").focus();render();});

/* Offer the install hint only where it applies: iOS Safari, not already installed. */
(function installHint(){
  const standalone=navigator.standalone||matchMedia("(display-mode: standalone)").matches;
  const ios=/iPad|iPhone|iPod/.test(navigator.userAgent);
  let dismissed=false;
  try{dismissed=localStorage.getItem("rr-install")==="1";}catch(_){}
  if(ios&&!standalone&&!dismissed)$("#install").classList.add("show");
  $("#dismissInstall").addEventListener("click",()=>{
    $("#install").classList.remove("show");
    try{localStorage.setItem("rr-install","1");}catch(_){}
  });
})();

/* The browser recomputes what Python already computed; report any drift. */
(function selfCheck(){
  let ds=0,dr=0;
  for(const g of DATA.games){
    const m=compute(g,DATA.ceiling,false);
    ds=Math.max(ds,Math.abs(m.score-g.checkScore));
    dr=Math.max(dr,Math.abs(m.realisticRtp-g.checkRealistic));
  }
  const msg=`self-check: max score drift ${ds.toFixed(4)}, max reachable drift ${dr.toFixed(6)}`;
  (ds>0.05||dr>1e-6)?console.error("MISMATCH "+msg):console.log(msg);
})();

render();
__SW_REGISTER__
</script>
"""


if __name__ == "__main__":
    build()
