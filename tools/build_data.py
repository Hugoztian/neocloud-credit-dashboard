#!/usr/bin/env python3
"""Builds ../data.js from sources.py + companies.py + the editorial lists below.
Run:  python3 tools/build_data.py   (stamps the real build time in SGT, UTC+8)"""
import json, os, datetime as dt
from sources import S
from companies import PUB, PRIV

SGT = dt.timezone(dt.timedelta(hours=8))
now = dt.datetime.now(SGT)

def r1(x): return None if x is None else round(x, 1)
from model import M, PRIV_TIER, OLD, UST5
import subprocess

# ---------- credit math: one engine (../engine.js) for browser, export and this build ----------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def run_engine(cos, settings_list):
    js = ("const E=require(%r);const cos=JSON.parse(process.argv[1]);const ss=JSON.parse(process.argv[2]);"
          "console.log(JSON.stringify(ss.map(st=>Object.fromEntries(cos.map(c=>[c.id,E.calc(c,st)])))))") % os.path.join(ROOT, "engine.js")
    out = subprocess.run(["node", "-e", js, json.dumps(cos), json.dumps(settings_list)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)

companies = []
for c in PUB:
    d = {k: v for k, v in c.items() if k not in ("inp", "A")}
    m = M.get(c["id"], {})
    d.update({k: v for k, v in m.items()})
    if d.get("inp"): d["inp"] = dict(d["inp"])
    d["debt"] = (c["debt_override"] if c.get("debt_override") else (c["inp"]["debt"] if c.get("inp") else 0))/1000 or None
    if not d.get("inp"): d["scoreNote"] = "n/a - " + c["scoreNA"]
    d["oldScore"] = OLD.get(c["id"])
    companies.append(d)
for c in PRIV:
    t = PRIV_TIER.get(c["id"], ("GPU Neocloud", "Depreciating silicon"))
    d = dict(c); d.update(verified="Private - no filings", filing=None, debt=(c.get("debtNum") or 0)/1000 or None, inp=None, tier=t[0], coll=t[1],
                      scoreNote="n/a - private; figures are News/Mgmt, lower confidence", potrev="n/a", capMW=None, capMWPlan=None, wall=None)
    companies.append(d)

scored = [c for c in companies if c.get("inp")]
BASE, PF, PROJ, LEASE = run_engine(scored, [{}, {"fin": "pf"}, {"basis": "proj"}, {"debt": "lease"}])
for c in scored:
    b = BASE[c["id"]]
    c["base"] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in b.items()}
    c["score"] = b["score"]; c["scoreNote"] = b["note"]
    c["scorePF"] = PF[c["id"]]["score"]

# ---------- aggregates (Calc, strict quarter-end, corporate basis) ----------
core = [c for c in companies if c["id"] in ("crwv","nbis","iren","apld","cifr","wulf","glxy","corz","hut","nscl","wyfi")]
agg = dict(
  coreDebt=round(sum(c["debt"] or 0 for c in core), 1),
  coreBacklog=round(sum(c["backlog"] for c in core if c["backlog"]), 1),
  coreN=len(core),
  scored=len(scored),
  runwayU6=[c["name"] for c in scored if BASE[c["id"]]["run"] is not None and BASE[c["id"]]["run"] < 6],
  verifiedYes=[c["name"] for c in companies if str(c["verified"]).startswith("Yes")],
  ust5=UST5,
)
levs = sorted(BASE[k]["lev"] for k in ("crwv","nbis","iren","apld","corz","hut") if BASE[k]["lev"])
agg["levRange"] = [round(levs[0], 1), round(levs[-1], 1)]

# ---------- score changelog (old 10-pt rating bucket, mixed cash basis -> new A5+M5, unrestricted cash, strict quarter-end) ----------
WHY = {
 "crwv": "Rating bucket 3 → agency 1 (B band) + market 0 (median spread 1,051bp); undrawn $5.7bn Reported (was ~$5bn Mgmt)",
 "nbis": "Rating 0 → agency 0 + market 3 (fallback: MUFG 7.60% − UST5); Citi $3.5bn moved to pro-forma; restricted cash excluded (already)",
 "orcl": "Rating 8 → agency 4 (BBB band) + market 3 (318bp); inputs at 30 Nov verified against the Q2 FY27 10-Q (filed 15 Dec): Nov raises inside the balance sheet; leases $53.0bn and $263bn uncommenced updated; $15.7bn supplier facility undrawn and not counted",
 "iren": "Rating 0 → agency 0 + market 1 (fallback: GPU Financing 3.0 10.38%)",
 "apld": "Counterparty 15 → 10 (CoreWeave anchors Polaris Forge 1); rating 3 → agency 1 + market 2 (352bp)",
 "cifr": "Rating 3 → agency 1 (project notes) + market 4 (239bp); restricted $2.2bn excluded in headline; Oct converts pro-forma only",
 "wulf": "Rating 3 → agency 1 (project notes) + market 4 (210bp); $400m revolver → ~$1m usable at quarter-end (cap $75m less $74m LCs)",
 "hut":  "Rating 10 → agency 3 (BBB-/Baa2 on project notes: 4 − 1 for project level) + market 4 (fallback FalconX 7%); restricted cash and investments ($6.39bn) no longer netted",
 "corz": "Rating 3 → agency 1 + market 2 (437bp)",
 "wyfi": "Rating 0 → agency 0 + market 1 (fallback: NC-1 margin SOFR + 6.00% ≈ 600bp); $70m Oct DDTL advance only on pro-forma",
 "spcx": "Rating 9 → agency 4 + market 4 (fallback: top coupon 6.65% − UST5 4.83% = 182bp); xAI 12.5% notes repaid (Mar 2026)",
}
changelog = []
for c in scored:
    changelog.append(dict(id=c["id"], name=c["name"], old=OLD.get(c["id"]), new=c["score"], pf=c["scorePF"],
                          delta=None if OLD.get(c["id"]) is None else c["score"] - OLD[c["id"]], why=WHY.get(c["id"], ""), note=c["scoreNote"]))

cost = [  # coupon/effective (Reported) or market yield (News)
 dict(label="CoreWeave 9.75% 2031 (market yield, 19 Nov)", value=15.64, display="15.64%", tag="News", src=["aiTracker"]),
 dict(label="Galaxy Helios 2031 (market yield, 19 Nov)", value=12.24, display="12.24%", tag="News", src=["aiTracker"]),
 dict(label="Core Scientific 2031 (market yield, 19 Nov)", value=9.21, display="9.21%", tag="News", src=["aiTracker"]),
 dict(label="Oracle 6.85% 2066 (market yield, 19 Nov)", value=8.87, display="8.87%", tag="News", src=["aiTracker"]),
 dict(label="Applied Digital 2031 (market yield, 19 Nov)", value=8.85, display="8.85%", tag="News", src=["aiTracker"]),
 dict(label="IREN GPU Financing 2.0 (effective)", value=10.70, display="10.70%", tag="Reported", src=["irenQ"]),
 dict(label="Galaxy Helios II 9.875% 2031", value=9.875, display="9.88%", tag="Reported", src=["glxyQ"]),
 dict(label="Sharon AI GPU facility B (comp)", value=9.95, display="9.95%", tag="Reported", src=["shaz"]),
 dict(label="Oracle 8.650% 2046 (new issue)", value=8.65, display="8.65%", tag="Reported", src=["orcl8k"]),
 dict(label="Saturn (xAI GPUs) Class A3 2033", value=8.259, display="8.26%", tag="News", src=["handoff"]),
 dict(label="WhiteFiber NC-1 loan (SOFR floor 2% + 6%)", value=8.0, display=">=8.00%", tag="Reported", src=["wyfi8k"]),
 dict(label="TeraWulf WULF Compute 2030", value=7.75, display="7.75%", tag="Reported", src=["wulfQ"]),
 dict(label="Core Scientific 2031 notes", value=7.75, display="7.75%", tag="Reported", src=["corzQ"]),
 dict(label="Nebius MUFG loan (effective)", value=7.6, display="7.60%", tag="Reported", src=["nbisFs"]),
 dict(label="Cipher Barber Lake 2030", value=7.125, display="7.13%", tag="Reported", src=["cifrQ"]),
 dict(label="IREN USPP (effective)", value=7.09, display="7.09%", tag="Reported", src=["irenQ"]),
 dict(label="Oracle 7.000% 2029 (new issue)", value=7.0, display="7.00%", tag="Reported", src=["orcl8k"]),
 dict(label="Applied Digital 7.00% 2031", value=7.0, display="7.00%", tag="Reported", src=["apldQ"]),
 dict(label="Hut 8 River Bend 2042", value=6.192, display="6.19%", tag="Reported", src=["hutQ"]),
 dict(label="SpaceX notes (weighted)", value=5.855, display="5.86%", tag="Reported", src=["spcxQ"]),
]

# ---------- What's new (rolling 7 days) ----------
news = [
 dict(date="2026-12-25", co="EDGAR", tag="Reported", h="Filings (26 Dec 08:20 SGT EDGAR check of 17 tracked registrants, 23-25 Dec US): WhiteFiber 8-K + two S-3s (23 Dec), Bit Digital 8-K + 13D/A (23 Dec), Core Scientific 13G (23 Dec); no new 10-Q/10-K/20-F/6-K",
      d="EDGAR submissions checked across all 17 tracked registrants: WhiteFiber filed an 8-K ($500m shelf / $200m ATM) and two Form S-3s (primary shelf + Bit Digital resale), Bit Digital filed an 8-K and Schedule 13D/A, and Core Scientific had a Schedule 13G + Form 4 (all 23 Dec). Routine Forms 4/144 for CRWV, CIFR, SPCX and AVGO on 23 Dec; no filings for NBIS, ORCL, IREN, APLD, WULF, HUT, GLXY, NSCL, NVDA or SHAZ. US markets and EDGAR closed 25 Dec (Christmas). Next key filing watch: TeraWulf / Raylan Finance $5.25bn notes closing (expected Mon 28 Dec).", src=["filingsDec25"]),
 dict(date="2026-12-24", co="WULF", tag="News", h="New York Gov. Hochul signs Responsible Data Center Development Act (signed 23 Dec, announced 24 Dec): ends NY sales tax breaks (>=20 MW), mandates >=$1m/MW community fund (>=36 MW) and extends hyperscale moratorium 6 months post-GEIS",
      d="S.10642/A.11560 requires data centres >=36 MW to hold community hearings, sign binding host-community agreements, contribute at least $1m per MW into a community investment fund and extends NY's statewide hyperscale moratorium by six months after the DPS GEIS completes; >=20 MW sites also lose NY state sales tax exemptions and discounted NYPA hydropower (Reported, NY Governor's office). Credit relevance: raises prospective capital cost and permitting-timeline risk for TeraWulf's planned Lansing / Cayuga (Lake Hawkeye) NY expansion (News); no change to existing balance-sheet scores.", src=["nyGovDcLaw","wulfNyLaw"]),
 dict(date="2026-12-24", co="CRWV / ORCL / NVDA", tag="News", h="5-yr CDS spreads mixed on 23 Dec (Bloomberg data via Moneycontrol 24 Dec): CoreWeave widens +19.4bp to 1,159.2bp (snapping 5-day decline), while Oracle (-1.8bp to 355.1bp), Nvidia (-0.7bp to 130.3bp) and Broadcom (-3.8bp to 164.2bp) ease",
      d="Despite Wednesday's +19.4bp bounce, CoreWeave 5-yr CDS remains -20.7bp w/w and -171.5bp m/m, though still ~3.3x Oracle's 355.1bp (News, Bloomberg). Nvidia's 5-yr CDS held steady at 130.3bp (-0.7bp d/d, -11.8bp m/m) even after S&P's 22 Dec one-notch cut to AA- (outlook Negative); AMD widened +2.2bp to 128.6bp.", src=["mcCdsDec24"]),
 dict(date="2026-12-23", co="WYFI", tag="Reported", h="WhiteFiber 8-K & dual Form S-3s (23 Dec): files $500m primary shelf (incl. $200m ATM equity program; no sales expected before Q4 results) plus resale S-3 for majority owner Bit Digital's 27.04m shares (~59.5%)",
      d="Primary S-3 covers up to $500m of ordinary/preference shares, debt, warrants, rights or units, including a $200m ATM Sales Agreement (23 Dec) with Barclays, B. Riley, Morgan Stanley, RBC, BTIG, Citizens JMP, Macquarie and Needham; WYFI states it does not expect any ATM sales prior to reporting Q4 results (Reported, 8-K/S-3). Separate S-3 registers all 27,043,750 shares (~59.5%) held by parent Bit Digital; Bit Digital's 23 Dec 8-K states it has no immediate plans to sell and is preserving strategic/liquidity flexibility (Reported). Neither shelf is effective or drawn; pro-forma cash/debt and scores unchanged.", src=["wyfi8kS3","wyfiS3Shelf","wyfiS3Resale","btbt8kResale"]),
 dict(date="2026-12-23", co="Macro", tag="Reported", h="BEA third estimate lifts Q3 2026 current-dollar GDP to $33,067.8bn SAAR (+6.3% SAAR; real GDP unrevised +4.3%), updating the AI-vs-2008 scale denominator",
      d="Up slightly from the second estimate's $33,056.2bn (+6.2% SAAR) (Reported, BEA / FRED A191RC). Scale-ratio denominator in the AI vs 2008 tab updated to $33,067.8bn; systemic scale score unchanged.", src=["beaQ3t","fredQ3"]),
 dict(date="2026-12-22", co="NVDA / Sector", tag="News", h="S&P Global Ratings downgrades Nvidia one notch from AA to AA- with Negative outlook (22 Dec US afternoon), resolving the 25 Nov CreditWatch Negative",
      d="S&P lowered Nvidia's management & governance assessment to moderately negative (from neutral) citing disclosed internal-control material weaknesses, senior-management tone-at-the-top failures and ongoing US export-control investigations; S&P still views business and financial risk profiles as strong and notes no violation has been established, but keeps a Negative outlook (News, Reuters / Stock Titan). Credit relevance: modestly weakens the upstream IG anchor behind neocloud GPU financing, leases and backstops (Nvidia 5-yr CDS held at 130.3bp on 23 Dec).", src=["spNvdaCut","stNvdaCut","spNvda"]),
dict(date="2026-12-22", co="WYFI", tag="Reported", h="WhiteFiber 8-K (Items 2.03, 7.01, 9.01; 22 Dec): Enovum NC-1 Bidco receives $200.0m initial term loan funding led by Stonepeak Credit under the $300m NC-1 credit agreement; $100m DDTL undrawn (expected early Q2 2027)",
      d="Facility terms (Reported): SOFR (2.00% floor) + 6.00%, matures 30 Jul 2031, amortises quarterly at 2.50% ($5m/qtr) starting Q1 2027; Morgan Stanley sole bookrunner, MS/GS/JPM joint lead arrangers; Stonepeak MD confirmed NC-1 is already delivering 40 MW of IT load under a long-term customer contract (Nscale). Dashboard: pro-forma inputs updated (+$200m cash, +$200m debt, +$20m FY27 amortisation in m24); headline score stays on the 30 Sep balance sheet; remaining $100m DDTL stays excluded until drawn.", src=["wyfi8kFund","wyfi8k","wyfiQ"]),
 dict(date="2026-12-22", co="GLXY", tag="Reported", h="Galaxy 8-K (Item 7.01, 22 Dec): Delaware Court of Chancery post-trial opinion (21 Dec) in BitGo v. Galaxy awards $100m damages plus interest to BitGo; Galaxy disagrees and intends to appeal",
      d="Post-trial opinion issued 21 Dec in C.A. No. 2022-0808-KSJM; appeal follows entry of final judgment (Reported). Context: Galaxy held $1.3bn group cash at 30 Sep (Reported) and repaid $445m of 2026 exchangeables on 15 Dec (Reported 8-K); Galaxy is not scored (crypto/trading group), contingent liability noted in Liquidity facts.", src=["glxy8kBitgo","glxy8kExch","glxyQ"]),
 dict(date="2026-12-22", co="NBIS", tag="News", h="Israel signs 6-year NIS 2.59bn (~$778m / $780m) sovereign AI compute contract with Nebius (starting Nov 2027); Opinion: Cantor Fitzgerald downgrades NBIS to Neutral ($182 -> $125 PT)",
      d="Israel's Ministry of Finance and National AI Directorate signed the 6-year agreement for Nvidia AI accelerator capacity abroad (News: Reuters / Benzinga, 22 Dec). Opinion (Cantor Fitzgerald, 21 Dec): analyst Brett Knoblauch cut NBIS to Neutral citing a projected Q4 revenue shortfall, capacity delays (est. ~560 MW YE26 connected power vs 800-1,000 MW original range) and limited transparency. No new 6-K filed; score unchanged.", src=["bzNbisIsrael","rtNbisIsrael","nbisFs"]),
 dict(date="2026-12-21", co="CORZ", tag="Reported", h="Core Scientific 8-K (Item 2.03, 21 Dec): drew the final $200.0m on 18 Dec under its $1.125bn Morgan Stanley delayed-draw bridge facility, bringing the bridge to fully drawn ($1.125bn)",
      d="Bridge matures ~22 Nov 2027 (364 days from 23 Nov 2026 close; SOFR+350bp stepping to +475bp by day 270; takeout by project bonds expected early 2027, Mgmt). Dashboard: pro-forma inputs updated ($925m -> $1,125m cash, debt and 24-month principal); headline score stays on the 30 Sep balance sheet.", src=["corz8kDraw200","corz8kBridge","corzPrBridge"]),
 dict(date="2026-12-21", co="CRWV / NBIS", tag="News", h="Nasdaq-100 annual reconstitution takes effect before the open Mon 21 Dec: CoreWeave removed six months after joining; Nebius keeps its place; Anthropic added via fast entry",
      d="Removes the passive index-flow event from Coming up (passive rebalancing concentrated at the 18 Dec close; >$800bn tracks the Nasdaq-100, StockAnalysis). Equity-funding read-across only; no change to CoreWeave or Nebius credit scores.", src=["saNdxDec21","nasdaqNdx","bzCrwvNdx"]),
 ]

earlier = [
 dict(date="2026-12-18", h="ERCOT Batch Zero: IREN discloses 3.2 GW Base Load (Sweetwater 1/2, Childress, Roscoe; restoring 150 MW Childress); SharonAI 8-K discloses up to $400m Brookfield GPU term loan at 12.67% fixed (pricing benchmark)", src=["cbIrenErcot","shaz8kBrook"]),
 dict(date="2026-12-17", h="ERCOT Batch Zero confirmations: Core Scientific 1,028 MW Base / 300 MW Studied (8-K), Galaxy 1,630 MW Base / 2,600 MW Studied, Cipher 1,100 MW Base / 2,200 MW Studied, Hut 8 1,000 MW Base", src=["corz8kErcot","emErcotBz"]),
 dict(date="2026-12-16", h="TeraWulf 8-K: Raylan Finance prices $5.25bn 10.250% 2031 senior secured notes at 97.500% (BB-/Ba3/BB; WULF bears 8.5625%, Anthropic 1.6875%; expected close 28 Dec)", src=["wulf8kPrice","wulfEx991Price","pbWulfNotes"]),
 dict(date="2026-12-15", h="Oracle Q2 FY27 10-Q re-verified every 8-K figure; disclosed $15.7bn 5.50% fixed secured Supplier Credit Agreement (Semafor/Reuters: Nvidia, unconfirmed); leases $53.0bn, uncommenced $263bn", src=["orclQ2","rtOrclNvda"]),
 dict(date="2026-12-15", h="Galaxy 8-K: repaid remaining $445m of 3.00% 2026 exchangeables at maturity from cash; APLD ComputeCo 4 $989.0m escrow and 30 Jun 2027 outside date confirmed in filed indenture Ex. 4.1", src=["glxy8kExch","apld8kMain","apldEx41"]),
 dict(date="2026-12-15", h="KBRA assigned final A- ratings (stable) to Saturn Funding Trust (~$29.5bn Class A-2/A-3 + ~$2.6bn Class B, SpaceX Vera Rubin systems)", src=["kbraSaturn","spcx8kMel"]),
 dict(date="2026-12-14", h="Oracle Q2 FY27 8-K: rev $22.1bn, OCI $10.0bn (+146%), RPO $638bn (-$26bn q/q), FCF -$24.4bn, cash $33.9bn, debt $134.9bn; FY27 capex $90-95bn reaffirmed (score 85 -> 74)", src=["orclQ2pr","orcl8kQ2"]),
 dict(date="2026-12-14", h="CoreWeave 8-K: closed $4.347bn DDTL 4.5 (SOFR+300bp, matures 11 Dec 2032, A-/Baa1/A(low)); APLD ComputeCo 4 $1.49bn 8.500% notes closed 11 Dec; Nscale dropped Ionic Digital merger talks", src=["crwv8kDdtl45","apld8kClose","dcdNsclIonic"]),
 dict(date="2026-12-11", h="Nasdaq-100 annual reconstitution announced (CRWV out, NBIS stays, Anthropic in); Nvidia Forms 4; CNBC: Nscale slowed non-AI-infra hiring", src=["nasdaqNdx","filingsDec11"]),
 dict(date="2026-12-10", h="Nscale paused Monarch WV campus pending financing; ERCOT Batch Zero audit qualified 344 projects (180.1 GW) and cut 18 (11.2 GW); Bit Digital repaid Galaxy loan and expects $100m WYFI bridge repaid Q2 2027", src=["nsclMonarchPause","ercotBz","btbt8kDec10"]),
 dict(date="2026-12-09", h="CoreWeave 8-K: $3.0bn Jane Street equity offering closed (7.0m shares + 43.0m pre-funded warrants at $60.00, 50.0m $95 warrants); net ~$2,960.4m counted pro-forma", src=["crwv8kClose","crwv424b","crwvFinPr"]),
 dict(date="2026-12-09", h="Nvidia files its delayed Q3 FY27 10-Q: disclosure controls not effective, material weaknesses, no misstatement; $118.0bn guarantees and $32bn neocloud commitments confirmed", src=["nvda10q","cnbcNvda10q","nvdaNt"]),
 dict(date="2026-12-09", h="Nvidia 8-K (Item 5.02): Huang $1 salary and no cash bonus through FY28; $15m retention RSUs for four executives, $20m grant for Kress", src=["nvda8kPay","spNvda"]),
 dict(date="2026-12-09", h="FOMC raises rates 25bp to 4.00-4.25% (12-0); projections show two to three more hikes in 2027", src=["fedDec9","cnbcFomc"]),
 dict(date="2026-12-09", h="Nscale and Anyscale end their $1.65bn all-stock deal; Bloomberg: cash crunch, late supplier payments, Nvidia backstop talks behind schedule", src=["nsclAnyPr","bblNsclAny","qzNsclAny"]),
 dict(date="2026-12-09", h="Opinion: Canaccord initiates CoreWeave (Buy, $80) and Nebius (Buy, $190); CoreWeave +4.6%, Nebius +8.2%", src=["tipCanaccord","cnbcCanaccord","invCrwvDec9"]),
 dict(date="2026-12-09", h="Opinion: Needham year-end review - ~4 GW of new neocloud capacity in 2027; flagged the $989m APLD ComputeCo 4 escrow (since confirmed in the 8-K and indenture, 15 Dec items)", src=["bsNeedham","apld8kPrice","apldEx41"]),
 dict(date="2026-12-09", h="Filings (10 Dec check): CoreWeave 8-K, Nvidia 10-Q and 8-K; Nvidia director and Core Scientific officer 10b5-1 sales - not material", src=["filingsDec9","crwv8kClose","nvda10q"]),
 dict(date="2026-12-08", h="Applied Digital 8-K: APLD ComputeCo 4 prices its $1.49bn 8.500% senior secured notes due 2031 at 95.607% (closed 11 Dec - see 15 Dec items)", src=["apld8kPrice","apldPrPrice","apld8kNotes"]),
 dict(date="2026-12-08", h="Opinion: Citi (Radke) says Oracle's funding needs have fallen materially (~$20-30bn a year of cash-capex relief; FCF-positive 2H FY28); Oracle confirms Q2 FY27 results for 14 Dec", src=["yfCitiOrcl","orclDatePr","tikrOrclJupiter"]),
 dict(date="2026-12-08", h="Cipher (Wells Fargo summit, third-party summary): last project financing reached 98% loan-to-cost, now expects ~80-85%; options include tenant capex reimbursement, cash-flow sales or refinancing first bonds in ~9-10 months", src=["quartrCifr"]),
 dict(date="2026-12-08", h="ERCOT told regulators (3 Dec) it wants to resume energisation approvals for nine large loads (~5 GW) expected to pass the Batch Zero audit; projects not named (Blockspace)", src=["bsErcotNames","bsErcot","rtoErcot","druckGlxy"]),
 dict(date="2026-12-08", h="Semafor: Nvidia finance team expected to finalise the delayed Q3 FY27 10-Q on 9 Dec (filed that day)", src=["semNvda10q","foolNvda10q","cnbcNvdaSuit","nvdaNt"]),
 dict(date="2026-12-08", h="Neocloud rebound fades: CoreWeave -0.8% to $44.87 after +5.3% premarket, Nebius -1.25% to ~$92.54, IREN +0.6% to $13.35; William Blair and Citizens JMP keep Buy on CoreWeave (third-party opinions)", src=["tipCrwvDec8","ifrCrwvJs","stkCrwvHist","stooqNbis","yfIrenHist"]),
 dict(date="2026-12-08", h="Nscale signs a five-year power-supply agreement with NTE Energi for Narvik (NRK, 7 Dec); Opinion: Bloomberg Intelligence halves its Nscale investment estimate through 2030", src=["nrkNscl","finNsclBi","bbgNsclIpo"]),
 dict(date="2026-12-08", h="The Information (via Dealroom): Blackstone and Coatue have passed on Lambda's pre-IPO round (reported in October at $14.5bn pre-money); Nvidia expected to invest again; size and valuation unclear", src=["drLambdaPass","tcLambda","infLambda"]),
 dict(date="2026-12-08", h="Filings (9 Dec check): Applied Digital 8-K Item 8.01; Galaxy CEO Form 4 purchase (406,087 shares at ~$9.89); Oracle and TeraWulf officer Forms 4 - not material", src=["filingsDec8","apld8kPrice"]),
 dict(date="2026-12-07", h="CoreWeave prices a $3.0bn equity offering to Jane Street at $60.00 with 50.0m $95-strike warrants (net ~$2,960.4m; closed 9 Dec, counted pro-forma); >$1.5bn prepayment still to come", src=["crwv424b","crwvPricePr","crwvFinPr"]),
 dict(date="2026-12-07", h="Applied Digital 8-K: APLD ComputeCo 4 proposes $1.49bn of 144A senior secured notes due 2031 for a 150 MW Delta Forge 1 building leased to Meta (priced 8 Dec at 8.500%)", src=["apld8kNotes","apldPrNotes"]),
 dict(date="2026-12-07", h="Bloomberg: TeraWulf plans ~$5.25bn of notes for the Anthropic-leased Hawesville campus 'as soon as this week' (not launched as of 14 Dec SGT)", src=["bbgJunkDec7","rtWulfBond"]),
 dict(date="2026-12-07", h="Opinion: Bloomberg Intelligence cuts its 2027-30 neocloud and developer capex forecast ~40% to $754.8bn; CoreWeave -5.65%, IREN -8.4%, Nebius -7.8%", src=["yfBiCut","mwNeoDec7"]),
 dict(date="2026-12-07", h="Semafor: banks in Oracle's $18bn New Mexico (Project Jupiter) loan seek buyers for slices after a sale restriction lapsed", src=["semJupiter","rtOrclCds"]),
 dict(date="2026-12-07", h="Galaxy (Goldman Sachs conference): Helios II fully financed; Helios III debt late Q1 / early Q2 2027; no new financing needed until H1 2027 (Mgmt)", src=["invGlxyGs"]),
 dict(date="2026-12-07", h="SpaceX 8-K: special committee ends evaluation of a Tesla combination; SpaceX continues stand-alone - no credit impact", src=["spcx8kTesla","apTeslaSpcx"]),
 dict(date="2026-12-07", h="Filings: Nvidia director Form 144; Galaxy CEO Form 4 buy (202,000 shares) and FMR 13G/A - not material", src=["filingsDec7"]),
 dict(date="2026-12-06", h="Telegraph: Macquarie could demand early repayment of an Iceland-linked Nscale facility of up to $332m if US rules stop ByteDance rentals; $105m Norway facility repaid", src=["telNscale","neoNscale"]),
 dict(date="2026-12-06", h="US Attorney General Blanche: no evidence so far that Nvidia or Huang committed a crime; export-control investigations continue", src=["cnbcBlanche"]),
 dict(date="2026-12-05", h="CoreWeave CFO confirms the ~$4.3bn Meta-backed DDTL priced at SOFR+300bp; Fitch A-(EXP), DBRS (P) A (low) at facility level; still no 8-K", src=["invCrwvCfo","dbrsCrwvTlb","fitchCrwvTlb"]),
 dict(date="2026-12-05", h="Musk: SpaceX 'desperately' wants to rent online GB300 compute for Grok inference; large-block rental prices rising, small blocks falling (Mgmt)", src=["scdSpcxRent"]),
 dict(date="2026-12-04", h="Nvidia files an NT 10-Q: material weaknesses in ICFR ('tone at the top'); FY26 ICFR opinion withdrawn; the 10-Q followed on 9 Dec", src=["nvdaNt","cnbcNvdaNt","axiosNvdaNt"]),
 dict(date="2026-12-04", h="SpaceX 8-K: definitive Apollo Master Equipment Lease - up to ~$51.3bn of GPU equipment at ~8.28%, financed rent ~$43.6bn (uncommenced lease shown, not added)", src=["spcx8kMel","spcx8kLease"]),
 dict(date="2026-12-04", h="WSJ: OpenAI at ~$50bn annualised revenue in November, ~20% below its internal Q4 target; CoreWeave -12.2%, Nebius -11.5%, IREN -11.2%", src=["cnbcOaiWsj","tipNeoDec4","aaOaiDec4"]),
 dict(date="2026-12-04", h="Opinion: B. Riley prefers Hut 8 and TeraWulf for lower cost of capital; investors 'increasingly focused on downside risk'", src=["bsBriley"]),
 dict(date="2026-12-04", h="Filings: Nvidia NT 10-Q; SpaceX 8-K Item 2.03; Nvidia director gift Form 4 - not material", src=["filingsDec4"]),
 dict(date="2026-12-03", h="IFR: CoreWeave raises $4.347bn on its Meta-backed six-year DDTL at S+300 / OID 98.75 (eighth DDTL, just over $34bn in total); fully funded into escrow; still no 8-K", src=["ifrCrwvTlb","dtCrwvTlb","bbgCrwvFlex"]),
 dict(date="2026-12-03", h="Bloomberg: CoreWeave tightens the $4.3bn Meta-backed TLB to SOFR+300bp (from S+325) at OID 98.75 as orders top $10bn", src=["bbgCrwvFlex","pbCrwvTlb","qzCrwvTlb"]),
 dict(date="2026-12-03", h="FT: TeraWulf plans a ~$5bn high-yield bond (Morgan Stanley) plus ~$1bn of equity for Anthropic's 401 MW Hawesville campus; Google backstop until Anthropic holds IG (not launched as of 11 Dec SGT)", src=["rtWulfBond","ntWulfBond","siWulfBond"]),
 dict(date="2026-12-03", h="Huang's Senate Banking hearing: concedes Nvidia-chip computers are smuggled into China; bipartisan hostility (governance read-across for S&P's CreditWatch)", src=["cnbcHuangRecap","rtHuangSen","spNvda"]),
 dict(date="2026-12-03", h="Bloomberg: Nscale pushes its IPO into 2027 (March likeliest); needs at least $30bn for the Monarch campus for Anthropic (construction paused 9 Dec)", src=["bbgNsclIpo","invNsclIpo"]),
 dict(date="2026-12-03", h="Neocloud rally extends - Nebius +12.3% ($114.85), CoreWeave +4.8% ($54.62), Cipher +5.0%, Applied Digital +3.1%", src=["csNeoDec3","invCrwvDec3"]),
 dict(date="2026-12-03", h="Filings: Huang Form 3 on re-appointment; Nebius CFO RSU tax sale and director 10b5-1 sale; CoreWeave CFO 10b5-1 sales; Galaxy RSU withholding - not credit-material", src=["filingsDec3"]),
 dict(date="2026-12-02", h="Bloomberg: STT GDC's S$3.1bn syndicated loan slips - bank commitment deadline moved from 4 Dec to 18 Dec as banks ask for customer data", src=["zbSttGdc","bisRemote"]),
 dict(date="2026-12-02", h="Bloomberg: CoreWeave's $4.3bn Meta-backed TLB draws >$8bn of orders, books brought forward to 3 Dec; Moody's Baa1 on the loan, ~7.6% expected yield (priced 3 Dec at S+300; still no 8-K)", src=["qzCrwvTlb","invCrwvTlb","pbCrwvTlb"]),
 dict(date="2026-12-02", h="Nebius (UBS): 2027 capex $40-45bn funded ~75-85% by $17-20bn of customer prepayments plus $10-15bn of IG asset-backed financing on the Microsoft and Meta deals (Mgmt)", src=["ubsNbis"]),
 dict(date="2026-12-02", h="Lawmakers say Huang acknowledged chip diversion to China in his House interview; Teter's session 'contradicted' Huang in places (Rep. Mast)", src=["bbcHuang","pbsHuang","senBankHuang"]),
 dict(date="2026-12-02", h="Neoclouds dip pre-market on Kress' 'selective' remark, then recover - CoreWeave +2.7% to $52.41 intraday", src=["tipNeoDec2","siCrwvDec2"]),
 dict(date="2026-12-02", h="Filings: WhiteFiber AGM 8-K, Jane Street 5.8% of Nebius (13G), Cipher prepaid-forward settlement Form 4, Core Scientific officer sale - not credit-material", src=["filingsDec2","cifr4V3"]),
 dict(date="2026-12-01", h="Hut 8 signs an 18-year, $7.2bn NNN lease with an unnamed frontier-AI developer on ~200 MW (Q2 2027 target, self-built); American Bitcoin to vacate the hosting sites", src=["hut8kLease","hutPrLease"]),
 dict(date="2026-12-01", h="CoreWeave CFO (UBS): less than $5bn of parent-level capital needed for the 2027 backlog (7 Dec: now 'satisfied'); CNBC: Meta-backed TLB 'meaningfully oversubscribed'; 9.75% 2031s yield 16.57%", src=["ubsCrwv","cnbcSpvFin"]),
 dict(date="2026-12-01", h="Nvidia CFO Kress (UBS): the world needs neoclouds, but Nvidia will be 'selective' on site, timing, capital and offtake; Huang's 8-hour closed-door House interview", src=["ubsKress","biKress","apHuangHouse"]),
 dict(date="2026-12-01", h="FT: Nscale has ~$3bn of previously undisclosed compute leases to Tencent and ByteDance that now need US licences under the remote-access rule", src=["ftNsclChina","bisRemote"]),
 dict(date="2026-12-01", h="Opinion: B. Riley cuts its IREN target to $50 and sees a ~$6bn FY27 funding gap (third-party opinion); neocloud rally - CoreWeave +6.4%, Nebius +8.7%, Hut 8 +15.2%", src=["foolIrenBr","mwNeoDec1"]),
 dict(date="2026-12-01", h="Filings: IREN 8-K AGM results (all six proposals passed); Applied Digital director buy, CoreWeave CFO Form 144, Nebius director-trust filing - not credit-material", src=["irenAgm8k","insidersDec1"]),
 dict(date="2026-11-30", h="Nvidia announces an Israel AI-factory build-out with Crusoe, Highrise AI, Nebius and SDS AI (>200,000 GPUs in phases through 2030); Nebius cites >200 MW of contracted capacity in Israel", src=["nvdaIsrael","dcdNbisIl"]),
 dict(date="2026-11-30", h="CoreWeave launches its Meta-backed GPU loan at $4.3bn (not $4.5bn): six-year TLB 4.5 at SOFR+325bp, OID 98.5-99, commitments due 3 Dec (priced 3 Dec at S+300)", src=["pbCrwvTlb","bbgCrwvTlb","bbgCrwvLoan"]),
 dict(date="2026-11-30", h="Core Scientific 8-K: $1.125bn 364-day delayed-draw bridge closed 23 Nov with $925m drawn; SOFR+350bp stepping up to +475bp by day 270", src=["corz8kBridge","corzPrBridge","corzQ"]),
 dict(date="2026-11-30", h="Month-end rebound: CoreWeave, Nebius and IREN ~+9% on 30 Nov afternoon; TeraWulf +10%, Cipher +9%, Applied Digital +6%", src=["trNeoRally","ws247Rally"]),
 dict(date="2026-11-30", h="Filings: Applied Digital POSASR (~14.7m Series G resale shares), director and President Forms 4; Hut 8 8-K Item 8.01 (derivative settlement) - not credit-material", src=["apldPosasr","apld4Nov30","apld8kPepa","hut8kDeriv"]),
 dict(date="2026-11-29", h="Opinion: JPMorgan research - data-centre loan-to-cost to fall from 70-95% to ~60% from 2027; $4.1tn of debt needed for 2027-31 AI data-centre spend (third-party opinion, not an input)", src=["jpmCapex"]),
 dict(date="2026-11-29", h="The Information: Nvidia asks neoclouds for end-customer lists before allocating GPUs and can reassign chips from late sites (unconfirmed by companies)", src=["infoNvAlloc","dealroomNvAlloc","cbNvAlloc"]),
 dict(date="2026-11-29", h="Firmus (Australia; not in the set): FY26 loss $38m on $51m revenue, $1.2bn Blackstone-led debt at ~9%, founders pledge all shares to lenders", src=["btFirmus","dcdFirmus"]),
 dict(date="2026-11-28", h="IBD: CoreWeave and Nebius set to be dropped from the Nasdaq-100 at the December reconstitution (announcement 11 Dec, effective 21 Dec)", src=["infNdx","gicNeo"]),
 dict(date="2026-11-28", h="Musk says Google wants to rent more computing capacity from SpaceX (X post; no contract)", src=["cnbcSpcxGoog"]),
 dict(date="2026-11-27", h="CoreWeave Meta-backed GPU DDTL still in preparation; Polymarket odds of a CoreWeave bankruptcy filing by end-2027 rise to 21%", src=["bzCrwvPoly","bbgCrwvLoan"]),
 dict(date="2026-11-27", h="Galaxy registers Helios 5, a ~$1.3bn Phase III building at Helios (construction Nov 2026 to Jun 2028); Phase III financing not disclosed", src=["dcdGlxyH5","tdlrH5","glxyQ"]),
 dict(date="2026-11-26", h="FT: Nvidia tells server makers to halt shipments to Malaysia, Singapore, Thailand and Indonesia after the BIS rule; CNBC: chip sellers refuse GPUs to neoclouds renting any capacity to Chinese firms (B300 rents ~-7%)", src=["ftNvSea","dcdNvSea","cnbcChinaRent","tnwB300"]),
 dict(date="2026-11-26", h="Semafor: JPMorgan and Citi market portfolios of AI-related loans, some via synthetic risk transfers", src=["semAiDebt","bzSemafor"]),
 dict(date="2026-11-25", h="CoreWeave 5-yr CDS jumps by the most ever to a record 1,314bp; Oct 2031 notes fall to 74.23 (17.91% yield); Bloomberg first reports the Meta-backed GPU loan (launched 30 Nov at $4.3bn)", src=["invCrwvCds","invCrwv1791","bbgCrwvLoan"]),
 dict(date="2026-11-25", h="S&P places Nvidia's AA ratings on CreditWatch negative over governance risk (one-notch cut to AA- possible within 90 days)", src=["spNvda","cnbcSpNvda"]),
 dict(date="2026-11-25", h="Applied Digital investor deck (8-K 7.01): 275 MW online, 1.285 GW under construction, 1.56 GW contracted ($41.13bn base term); Base Electron PPA financial-close condition 31 Mar 2027", src=["apld8kDeck"]),
 dict(date="2026-11-25", h="Oracle 5-yr CDS record 356bp; banks trim Oracle-linked project loans (HSBC sells $300m of Project Jupiter at ~85); Bloomberg: chip curbs stall Asia data-centre loans", src=["saCds","bvBanks","bbgAsiaLoans"]),
 dict(date="2026-11-25", h="Sell-off resumes (IREN -11.7% to a 52-week low); Galaxy CEO and CFO buy shares; BEA third estimate lifts Q3 nominal GDP to $33,056.2bn (scale denominator)", src=["rtAiSlide","glxy4Buy","beaQ3"]),
 dict(date="2026-11-24", h="CoreWeave 9.75% 2031s yield tops 17% and 5-yr CDS passes 1,200bp; HPE says its financing arm has not lent to neoclouds; CoreWeave -13%, Nebius -11%", src=["cnbcCredit","invCrwvBonds","yhHpe"]),
 dict(date="2026-11-24", h="Applied Digital raises its Series G preferred (PEPA) commitment to $2.5bn ($1,035m available); first 25 MW hall at Polaris Forge 2 ready for service", src=["apld8kPepa","apldPf2"]),
 dict(date="2026-11-24", h="Hut 8 TCEQ authorization clears the full 1 GW Beacon Point campus; IREN AGM approves all six proposals (final 8-K filed 1 Dec)", src=["hutTceq","bsHut","trIrenAgm","irenAgm8k"]),
 dict(date="2026-11-24", h="Opinion: SALP Letter 5 - Situational Awareness LP says neoclouds trade at ~1.0-1.2x signed contracts (third-party opinion, not an input)", src=["salpL5"]),
 dict(date="2026-11-24", h="FT: Nscale CEO says it can stay private as the sell-off threatens its IPO; Fluidstack launches 'Blackbird' 400 MW modular data-centre product", src=["nqNscl","fsBlackbird"]),
 dict(date="2026-11-23", h="Nvidia board reinstates Jensen Huang as CEO (8-K); neocloud equities rally on the day", src=["nvda8kCeo","cnbcHuang","mwNeo"]),
 dict(date="2026-11-23", h="Applied Digital signs a 150 MW, 18-year IG hyperscaler lease (~$5.4bn base term) and closes a $300m 364-day bridge DDTL for Delta Forge 1", src=["apldLease","apldBridge"]),
 dict(date="2026-11-23", h="Nvidia-backed Firmus seeks a ~$1.5bn bond (~8%) in a debt package of up to $4bn, cut from ~$7.5bn", src=["dcdFirmus","zbFirmus"]),
 dict(date="2026-11-22", h="Observer: Nscale's IPO hopes dim as ByteDance-linked sales (Spring once 73% of sales) draw scrutiny under tighter US chip rules", src=["obsNscl","nsclS1"]),
 dict(date="2026-11-22", h="FT: Dell, HPE, Lenovo and Supermicro seek 20-45% more on signed AI-server contracts as memory costs soar; XTX sues Dell", src=["ftServer"]),
 dict(date="2026-11-20", h="Sector sell-off: IREN -16%, Applied Digital and Core Scientific -12%, TeraWulf -10% intraday; IREN's >$4bn ARR target slipped to Jan-Feb 2027", src=["saIren","wsAiInfra","tikrIren"]),
 dict(date="2026-11-20", h="Trump threatens a 'tremendous tax' on US companies building AI data centres abroad (no rate or mechanism)", src=["cnbcTrumpDc"]),
 dict(date="2026-11-20", h="Apollo and Goldman price ~$44bn of notes for SpaceX's Saturn GPU lease vehicle (8-K sizes the master lease at ~$40bn)", src=["rtSaturn","spcx8kLease"]),
 dict(date="2026-11-20", h="Oracle says its OpenAI contract is fully funded, incl. vendor financing; targets positive FCF in 2H FY28", src=["orclStmt","orcl8k"]),
 dict(date="2026-11-20", h="CoreWeave falls below its $40 IPO price; Huang Foundation's $350m compute commitment revives circular-financing concerns; seven Form 144s filed", src=["saCrwv","yhHuang","crwv144"]),
 dict(date="2026-11-20", h="Anthropic closes ~$93.5bn IPO plus $26.0bn private placement; Lambda's ~$34.9bn agreement still terminable", src=["antIpo","jaLambda"]),
 dict(date="2026-11-20", h="Nebius signs a third Mega Or lease in Israel: +134 MW (Beit Shemesh and Masmiya) for delivery by Q2 2028, 7 years plus a 5-year option; Masmiya grid approval pending", src=["dcdNbisIl"]),
 dict(date="2026-11-19", h="US remote-access interim final rule: licences for chips to Indonesia, Malaysia, Singapore, Thailand and Brazil and for DCs serving China-HQ firms at scale (comments due 19 Jan 2027)", src=["bisRemote","wsSea"]),
 dict(date="2026-11-18", h="CoreWeave co-founder McBee: cash goes to compute, not buying back ~15%-yield bonds; ~130,000 GPUs come off contract in 2027", src=["sfMcBee","foolCrwv","crwvQ"]),
 dict(date="2026-11-18", h="CoreWeave 5-yr CDS 1,100-1,200bp and 2031s near 16%; Oracle CDS above 300bp; first AI-CDS ETFs filed", src=["cnbcCds","invCrwv"]),
 dict(date="2026-11-18", h="Nvidia cuts neocloud commitments to $32bn (from $36bn), effective only once financing is secured and capacity deployed", src=["cnbcNvda","tcNvda"]),
 dict(date="2026-11-18", h="Fed Governor Waller: a half-point hike may be needed in December", src=["cnbcWaller"]),
 dict(date="2026-11-17", h="Utility Dive: ~191 GW of planned data-centre capacity faces new risk as the build-out slows (Orennia)", src=["udive"]),
 dict(date="2026-11-17", h="Situational Awareness pitches a Fluidstack co-investment at a $40bn valuation (disputed by the co-founder)", src=["bbgFs","forbesFs"]),
 dict(date="2026-11-16", h="Fed Governor Barr: AI investment increasingly debt-funded; hard to know where the risk sits", src=["barr","fedFsr"]),
 dict(date="2026-11-16", h="Sharon AI: $356m GPU-backed facility with Goldman and private credit (7.25% stepping to 9.95%)", src=["shaz"]),
 dict(date="2026-11-13", h="Nscale: debt jumped to $5.5bn at 30 Sep from $137m; Nvidia commits a further $1bn; more financing needed for 2027", src=["axiosNscl","nsclS1"]),
 dict(date="2026-11-12", h="Nebius 6-K: Q3 adj. EBITDA $465.8m includes $325.1m one-off revenue; FY26 revenue at low end of $3.0-3.4bn", src=["nbisFs","nbisPr"]),
 dict(date="2026-11-10", h="WhiteFiber signs $300m Morgan Stanley NC-1 term loan (SOFR+6.00%, 2% floor), unfunded; 10-Q filed", src=["wyfi8k","wyfiQ"]),
 dict(date="2026-11-10", h="CoreWeave Q3: backlog $132.5bn; Q4 interest guide $1.05-1.15bn; ~$9bn prepayments expected", src=["crwvPr"]),
 dict(date="2026-11-06", h="OpenAI closes ~$11bn first tranche at $1.25tn valuation; round could reach ~$20bn", src=["bbgOai"]),
 dict(date="2026-11-04", h="Oracle issues $10bn notes (7.000%-8.650%) and 86.2m shares; TeraWulf secures Google credit backstop", src=["orcl8k","wulfGoog"]),
]
upcoming = [
  dict(when="Draw window to 30 Sep 2027 (closed 11 Dec; 8-K filed 14 Dec)", what="CoreWeave DDTL 4.5 ($4.347bn, SOFR+300bp, matures 11 Dec 2032): draws as GPUs for the customer contract are delivered; DSCR 1.15x test starts from the earlier of full draw or 30 Sep 2027 (watch the first draw disclosure in the 10-K / 10-Q)", kind="Financing", src=["crwv8kDdtl45","yfCrwvDdtl"]),
  dict(when="~5 Feb 2027 (60 days from 7 Dec pricing; Calc)", what="CoreWeave lock-up after the $3.0bn equity offering (closed 9 Dec, 8-K) ends, with a carve-out for an OpenAI private placement; Needham: no further ATM sales planned", kind="Financing", src=["crwv424b","crwv8kClose","bsNeedham"]),
  dict(when="Expected closing Mon 28 Dec 2026 (next US business day; priced 16 Dec, 8-K)", what="TeraWulf / Raylan Finance $5.25bn 10.250% senior secured notes due 2031 (priced at 97.500%, BB-/Ba3/BB; WULF bears 8.5625% and Anthropic bears 1.6875% under 16 Dec letter agreement): watch closing 8-K, indenture terms and pro-forma balance-sheet impact", kind="Deal closing", src=["wulf8kPrice","wulfEx991Price","pbWulfNotes","bsWulfBofa"]),
  dict(when="LPSC vote targeted March 2027 (News); Escrow Outside Date 30 Jun 2027 (Reported)", what="APLD ComputeCo 4 $1.49bn 8.500% notes (closed 11 Dec): $989.0m stays in escrow until Louisiana PSC approves Cleco Power's electric service agreement (docket U-38035); if not certified by 30 Jun 2027 all notes are mandatorily redeemed at 95.607% / 96.607% (Reported, 8-K Ex. 4.1); Fitch BB-(EXP); watch bridge repayment confirmation", kind="Financing", src=["apld8kMain","apldEx41","atgCleco","fitchApld"]),
  dict(when="Pending (18 Dec commitment deadline passed; no closing announced as of 26 Dec)", what="STT GDC S$3.1bn syndicated loan (previously moved from 4 Dec as banks asked for customer data); watch for final bank commitment / closing update", kind="Financing", src=["zbSttGdc","invBlueOwlStack"]),
 dict(when="Rest of 2026", what="CoreWeave principal due: $2.4bn", kind="Maturity", src=["crwvQ"]),
  dict(when="Early Q2 2027 (Mgmt, 22 Dec 8-K)", what="WhiteFiber NC-1 remaining $100.0m delayed-draw term loan draw ($200.0m initial term loan funded 22 Dec led by Stonepeak Credit); Bit Digital expects its $100m bridge loan repaid in Q2 2027", kind="Financing", src=["wyfi8kFund","wyfi8k","btbt8kDec10"]),
  dict(when="January 2027 (Base Load confirmed 17-18 Dec)", what="ERCOT Batch Zero Studied Load transmission allocation study begins Jan 2027: Base Load locked in for IREN (3.2 GW; working to restore 150 MW Childress), Galaxy (1.63 GW), Cipher (1.1 GW), Core Scientific (1.03 GW, 8-K) and Hut 8 (1.0 GW); Studied Load sites awaiting allocation include Galaxy (2.6 GW), Cipher (2.2 GW) and Core Scientific (300 MW Pecos)", kind="Power / financing", src=["corz8kErcot","emErcotBz","cbIrenErcot","ercotBz"]),
  dict(when="Draws to 29 Mar 2029 (Reported); watch each 10-Q from Q3 FY27 (quarter to 28 Feb 2027)", what="Oracle $15.7bn Supplier Credit Agreement (secured, 5.50% fixed, five-year amortising tranches, equipment-only; undrawn at 30 Nov): draws would add secured debt and fund GPU/equipment capex outside the cash burn; Semafor says Nvidia is the lender (News, unconfirmed)", kind="Financing", src=["orclQ2","rtOrclNvda"]),
 dict(when="Mid-March 2027 (date n/a)", what="Oracle Q3 FY27 results: guide revenue +36-40% USD, cloud +75-81%, EPS $2.03-$2.11; capex expected lighter in Q3-Q4 (FY27 $90-95bn); FCF ~-$5bn for 2H FY27 (Mgmt)", kind="Earnings", src=["orclQ2pr","yfOrclCall"]),
 dict(when="February 2027 (FT, 10 Dec)", what="Nscale Monarch financing deadline under the Anthropic agreement - Anthropic can walk away if missed (FT, News); Nscale expects the project financing to close in Q1 2027 (Mgmt) and denies it is selling the site; Fortune (12 Dec): sources call the Nvidia backstop talks 'business as usual', not delayed; NYT (14 Dec): Nvidia guarantee talks; Reuters (14 Dec): an Ionic Digital reverse-merger idea was explored and dropped", kind="Financing", src=["invNsclSaleFt","wvmnNsclDeny","nsclMonarchPause","fortuneNscl","saNvdaNscl","dcdNsclIonic"]),
 dict(when="Coming weeks", what="OpenAI round's remaining up to ~$9bn", kind="Funding", src=["bbgOai"]),
 dict(when="Q1 2027 (March likeliest; Bloomberg 3 Dec)", what="Nscale IPO, pushed from 2026 (WSJ, 9 Dec: still planned to raise cash; Anyscale deal dropped; Nvidia backstop talks for a Monarch bridge loan delayed; Monarch construction paused 9 Dec until financing closes, expected Q1 2027 - Mgmt); needs at least $30bn for the Anthropic Monarch campus; $3.36bn convertible notes convert on IPO; investors indicated $16-19bn valuation", kind="Deal closing", src=["bbgNsclIpo","invNsclIpo","nsclS1"]),
 dict(when="Q4 2026", what="Cipher Barber Lake first delivery; TeraWulf CB-4; Applied Digital Polaris Forge 2 initial ops; Lambda pre-IPO round (Blackstone and Coatue passed - The Information, 8 Dec; size and valuation unclear)", kind="Delivery / funding", src=["cifrQ","wulfDeck","apldQ","tcLambda","drLambdaPass"]),
  dict(when="Post-Q4 2026 results (Mgmt, 23 Dec 8-K)", what="WhiteFiber $500m primary Form S-3 shelf / $200m ATM equity program (no ATM sales expected before Q4 results) and Bit Digital 27.04m-share (~59.5%) resale S-3 effectiveness", kind="Financing", src=["wyfi8kS3","wyfiS3Shelf","wyfiS3Resale","btbt8kResale"]),
  dict(when="Pending final judgment (post-trial opinion 21 Dec; 8-K 22 Dec)", what="Galaxy Digital appeal of Delaware Chancery $100m + interest BitGo damages ruling", kind="Legal", src=["glxy8kBitgo"]),
 dict(when="~11 Jan 2027 (45 days from 27 Nov notice)", what="American Bitcoin to vacate ~200 MW of Hut 8 hosting sites for the new frontier-AI lease; $25.0m removal payment then up to ~$410.7m of monthly payments over 36 months start (Hut 8 8-K)", kind="Obligation", src=["hut8kLease"]),
 dict(when="14 Jan 2027", what="Hut 8 derivative-suit settlement hearing (S.D. Fla.; governance reforms + $500k fee) - not credit-material", kind="Legal", src=["hut8kDeriv"]),
 dict(when="~17 Feb 2027 (90 days from 19 Nov; Calc)", what="Licence deadline for data centres already serving China-HQ customers under the remote-access rule - Nscale's ~$3bn Tencent/ByteDance leases (FT, 1 Dec)", kind="Policy / licence", src=["bisRemote","ftNsclChina"]),
 dict(when="19 Jan 2027", what="Comment deadline on the US remote-access chip rule (already in effect since 19 Nov)", kind="Policy", src=["bisRemote"]),
 dict(when="Ongoing (Negative outlook from 22 Dec cut to AA-)", what="S&P monitors Nvidia governance remediation and US export-control investigations following its 22 Dec downgrade from AA to AA- (further cut risk if material penalties arise)", kind="Rating", src=["spNvdaCut","stNvdaCut"]),
 dict(when="21 Feb / 22 May / 20 Aug 2027", what="Core Scientific bridge margin step-ups (+25bp / +50bp / +50bp to SOFR+475bp); delayed-syndication fees from ~23 Feb", kind="Financing cost", src=["corz8kBridge"]),
  dict(when="Early 2027 (Mgmt)", what="Core Scientific project bonds, expected to take out the $1.125bn fully drawn bridge", kind="Financing", src=["corzPrBridge","corz8kDraw200"]),
 dict(when="Late Q1 / early Q2 2027 (Mgmt, 7 Dec)", what="Galaxy Helios Phase III (Helios 5) debt financing; no new financing needed before H1 2027", kind="Financing", src=["invGlxyGs"]),
 dict(when="Q1 2027 (target)", what="Applied Digital project finance for Delta Forge 1 and Polaris Forge 3 (Delta Forge 2 in Q2 2027); takes out the $300m bridge - Delta Forge 1 notes brought forward: $1.49bn 8.500% priced 8 Dec, closing ~11 Dec", kind="Financing", src=["apldLease","apldBridge","apld8kNotes","apld8kPrice"]),
 dict(when="Early Jan 2027 (date n/a)", what="Applied Digital FQ2 FY27 results (quarter to 30 Nov)", kind="Earnings", src=["apldQ"]),
 dict(when="Jan-Feb 2027", what="IREN Microsoft capacity online; >$4bn ARR target", kind="Delivery", src=["irenPr"]),
 dict(when="31 Mar 2027", what="Base Electron PPA: may be terminated if the plant's financial close has not occurred (Applied Digital North Dakota power; related party)", kind="Power / financing", src=["apld8kDeck"]),
 dict(when="H1 2027", what="Saturn GPU lease schedules start (SpaceX)", kind="Delivery", src=["rtSaturn"]),
 dict(when="Q2 2027 (target)", what="Hut 8 completes the self-performed build-out for the 18-year $7.2bn frontier-AI lease (~200 MW); project-level funding not yet announced", kind="Delivery / financing", src=["hutPrLease"]),
 dict(when="Apr 2027", what="Hut 8 FalconX loan ($0.2bn, 7%) matures", kind="Maturity", src=["hutQ"]),
  dict(when="~22 Nov 2027", what="Core Scientific $1.125bn bridge matures (364 days from 23 Nov 2026; fully drawn after final $200m draw 18 Dec)", kind="Maturity", src=["corz8kBridge","corz8kDraw200"]),
 dict(when="2027", what="CoreWeave maturities $11.0bn (largest single-year wall in the set)", kind="Maturity", src=["crwvQ"]),
]

# ---------- AI vs 2008 ----------
GDP07 = 14474.2; GDP26 = 33067.8; MORT07 = 11079.9; SUB07 = 1200.0
AI_CORE = 1200.0      # JPMorgan est. AI-company-issued debt (via Chicago Fed, Feb 2026)
AI_LEASE = 1200.0     # Moody's hyperscaler DC lease commitments by mid-2026 (via BIS Bulletin 140)
ratio = lambda a, g: round(100*a/g, 1)
scale = dict(
 rows=[
  dict(label="US home mortgages, end-2007", amt=MORT07, gdp=GDP07, pct=ratio(MORT07,GDP07), src=["z1","fredGdpa"], tag="Reported / Calc"),
  dict(label="Subprime mortgages outstanding, 2007", amt=SUB07, gdp=GDP07, pct=ratio(SUB07,GDP07), src=["gorton","fredGdpa"], tag="Reported (FCIC testimony) / Calc"),
  dict(label="AI-company-issued debt (JPMorgan est.)", amt=AI_CORE, gdp=GDP26, pct=ratio(AI_CORE,GDP26), src=["chiFed","fredQ3"], tag="News (bank estimate) / Calc"),
  dict(label="AI debt + hyperscaler DC lease commitments (Moody's)", amt=AI_CORE+AI_LEASE, gdp=GDP26, pct=ratio(AI_CORE+AI_LEASE,GDP26), src=["chiFed","bis140","fredQ3"], tag="News / Calc (upper bound; leases are not debt)"),
  dict(label="This dashboard's tracked neocloud & developer debt", amt=agg["coreDebt"], gdp=GDP26, pct=round(100*agg["coreDebt"]/GDP26,2), src=["fredQ3"], tag="Reported (sum) / Calc"),
 ])
sp = scale["rows"]
fA = min(100, round(100*sp[2]["pct"]/sp[1]["pct"])); fB = min(100, round(100*sp[3]["pct"]/sp[1]["pct"])); fC = min(100, round(100*sp[2]["pct"]/sp[0]["pct"]))
scale["factors"] = [
 dict(f="Core AI debt / GDP vs subprime / GDP", w=50, s=fA, why=f"{sp[2]['pct']}% vs {sp[1]['pct']}% of GDP"),
 dict(f="Broad AI debt + lease commitments / GDP vs subprime / GDP", w=25, s=fB, why=f"{sp[3]['pct']}% vs {sp[1]['pct']}% (upper bound)"),
 dict(f="Core AI debt / GDP vs all home mortgages / GDP", w=25, s=fC, why=f"{sp[2]['pct']}% vs {sp[0]['pct']}%"),
]
scale["score"] = round(sum(x["w"]*x["s"] for x in scale["factors"])/100)
scale["oneLine"] = (f"AI debt is ~{sp[2]['pct']}% of GDP (up to ~{sp[3]['pct']}% incl. lease commitments) vs subprime {sp[1]['pct']}% and all mortgages "
                    f"{sp[0]['pct']}% in 2007: comparable to the subprime slice, a fraction of the mortgage market.")

sim = [
 dict(f="Collateral that loses value vs longer debt and contract terms", w=15, s=70, side="Similar",
      why="GPUs: ECB cites a 1-3 year economic life vs 6-year accounting lives at hyperscalers; Nebius lengthened server lives to 5 years; contracts run ~5-6 years (Nscale ~5.7-yr weighted average; Saturn 5-yr lease). Houses lost value in 2007-09 but were not obsolete.", src=["ecb","nbisFs","nsclS1","rtSaturn"]),
 dict(f="Leverage and funding gap", w=15, s=55, side="Partly similar",
      why=f"Net leverage ~4.8x at CoreWeave and Nebius (Nebius ~16x on recurring EBITDA), >14x at Applied Digital, IREN and Hut 8; {len(agg['runwayU6'])} of {agg['scored']} scored names have under 6 months of runway on unrestricted cash. 2008 investment banks ran as high as 40:1 with overnight funding; hyperscalers are far less levered.", src=["fcic","crwvQ"]),
 dict(f="Circular financing (supplier funds customer funds supplier)", w=15, s=65, side="Similar",
      why="Nvidia: CoreWeave equity + $6.3bn capacity backstop, Nebius warrants, Nscale $2bn, $32bn contingent neocloud commitments, $118bn guarantees incl. up to $105bn residual-value support for OpenAI's Ohio campus; Huang Foundation buys CoreWeave compute; OpenAI and Anthropic are end customers behind Oracle, CoreWeave, Lambda, Nscale backlogs. ECB flags mutual commitments inflating reported demand.", src=["crwvNv","nbisFs","axiosNscl","cnbcNvda","nvda8k","cnbcNvdaQ3","yhHuang","ecb"]),
 dict(f="Off-balance-sheet vehicles", w=15, s=75, side="Similar",
      why="Meta Hyperion: $27.3bn A+ bonds, Meta 20% / Blue Owl 80%, not consolidated; Broadcom-Anthropic $63bn SPV (Broadcom residual support up to ~$43bn); SpaceX GPU master equipment lease of up to ~$51.3bn (~$43.6bn financed, ~8.28%; definitive 8-K 4 Dec; on balance sheet only from commencement in 2027); Oracle $288bn of uncommenced leases off balance sheet; Fed: >$3tn of off-balance-sheet obligations at seven firms; $75-100bn SPV bonds/ABS in 2026; ECB: big-tech off-balance-sheet commitments >$4tn. Echoes SIVs/conduits.", src=["spHyp","avgo8k","avgoPr","spcx8kLease","orclQ","fedFsr","bis140","ecb"]),
 dict(f="Bond yields and CDS flashing stress", w=10, s=60, side="Similar",
      why="CoreWeave CDS 1,100-1,200bp, 2031s ~16%; Oracle CDS >300bp from <80; CDS ETFs filed. Comparable to early-2007 subprime ABX warnings; not yet a broad funding freeze.", src=["cnbcCds"]),
 dict(f="Who holds the risk", w=10, s=25, side="Different",
      why="Long-dated debt sits mostly with non-bank investors (bond funds, insurers, private credit with locked-up capital); large-bank AI C&I outstanding ~$150bn. 2008 risk sat in 40:1 banks funded overnight. Banks do lend to vehicles and to private-credit funds (BIS).", src=["bis140","chiFed","fcic"]),
 dict(f="Cash flow of the ultimate payer", w=10, s=30, side="Different",
      why="End payers are hyperscalers and well-funded labs (Anthropic raised ~$91.6bn in its IPO), not stretched households; but ECB notes most US hyperscalers turned FCF-negative in 2026, and OpenAI depends on new funding.", src=["antIpo","ecb","bbgOai"]),
 dict(f="Hard assets that keep value (power, land, buildings)", w=5, s=35, side="Different",
      why="Powered land, grid connections and shells (e.g. Hut 8, Applied Digital, Cipher project notes; Galaxy Helios) hold value better than GPUs; houses also had residual value but fell ~30%. Partial protection only.", src=["hutQ","apldQ","cifrQ"]),
 dict(f="Scale relative to the economy (from score 2)", w=5, s=scale["score"], side="Partly similar", why=scale["oneLine"], src=["z1","gorton","chiFed","fredQ3","fredGdpa"]),
]
simScore = round(sum(x["w"]*x["s"] for x in sim)/100)

telecom = [
 dict(k="Debt raised", t2000="Industry debt peaked at $306bn in 2000; capex >$444bn 1996-2001 (116 telecom companies)", ai="~$1.2tn AI-company debt (JPMorgan est.); top-5 hyperscaler bonds $222bn in 2026 to Sep; tracked neocloud/developer debt ${:.0f}bn".format(agg['coreDebt']), src=["lat","chiFed","bis140"]),
 dict(k="Defaults", t2000="2002 bond defaults $163bn worldwide, 56.4% telecom; telecom >52% of 2002 US high-yield defaulted dollars", ai="No defaults in the tracked set yet; CoreWeave CDS >1,000bp signals distress pricing", src=["oecd","altman","cnbcCds"]),
 dict(k="Utilisation", t2000="Long-haul fibre usage below 3% in Apr 2001 (from 15% in 1988); $90bn of fibre laid 1997-2001", ai="Capacity is largely pre-contracted (e.g. CoreWeave $132.5bn backlog, Nscale $105.8bn TCV) but contracts carry delivery conditions and termination rights (Lambda/Anthropic)", src=["dallas","crwvPr","nsclS1","jaLambda"]),
 dict(k="Recoveries", t2000="Communications defaults recovered ~16.6% on average in 2002", ai="n/a - no defaults yet; GPU loans rely on contract cash flows rather than resale value", src=["altman","shaz"]),
]
verdict = dict(
 text=("Closer to the 2000 telecom bust than to 2008 subprime. The structures rhyme with 2008 (off-balance-sheet vehicles, collateral that loses value, "
       "circular supplier financing, CDS flashing distress), but the risk sits mostly with non-bank, long-dated investors and equity holders rather than with "
       "overnight-funded banks, and the scale is similar to subprime alone, not to the whole mortgage market. Expect losses concentrated in neocloud equity, "
       "converts and high-yield/GPU debt (as telecom recoveries of ~17 cents showed), with spillover risk via banks' lending to vehicles and private credit funds."),
 watch=[
  dict(k="Bank holdings", v="Large-bank AI-adjacent C&I: ~$450bn commitments / ~$150bn outstanding (late 2025)", src=["chiFed"]),
  dict(k="Credit spreads", v="CoreWeave 5-yr CDS 1,100-1,200bp; 2031s ~16%; Oracle CDS >300bp (18 Nov 2026)", src=["cnbcCds"]),
  dict(k="OpenAI funding", v="~$11bn of up to ~$20bn closed at $1.25tn valuation (6 Nov 2026)", src=["bbgOai"]),
  dict(k="Refinancing / maturity walls", v="CoreWeave $11.0bn due 2027; set-wide wall clusters in 2030-31", src=["crwvQ"]),
  dict(k="Nvidia support", v="Neocloud commitments $32bn (down from $36bn), contingent on financing and deployment; total guarantees $118bn incl. $105bn OpenAI Ohio (10-Q, 9 Dec)", src=["nvda10q","cnbcNvda","cnbcNvdaQ3"]),
  dict(k="Off-balance-sheet build-up", v="Fed: >$3tn at seven firms (>$1tn uncommenced leases + >$2tn take-or-pay and residual-value guarantees, undiscounted); ECB: >$4tn big-tech commitments (Q2 2026); $75-100bn SPV bonds/ABS in 2026", src=["fedFsr","ecb","bis140"]),
 ])
macro = [
 dict(k="Morgan Stanley", v="~$2.9tn data-centre capex to 2028; $1.5tn external financing gap; ~$800bn from private credit", d="16 Jul 2025", src=["ms"]),
 dict(k="JPMorgan", v="~$1.5tn of AI/DC funding from IG bonds over five years; ~$1.2tn AI-company debt (cited by Chicago Fed)", d="10 Nov 2025 / Feb 2026", src=["jpmBbg","chiFed"]),
 dict(k="Moody's", v="At least $3tn data-centre investment through 2030; hyperscaler DC lease commitments $1.2tn by mid-2026 ($820bn not yet started)", d="12 Jan 2026 / Oct 2026", src=["moodysBbg","bis140"]),
 dict(k="BIS", v="Top-5 hyperscaler bonds $222bn in 2026 to Sep (>10% of long-term UST issuance); $75-100bn SPV bonds/ABS", d="27 Oct 2026", src=["bis140"]),
 dict(k="Federal Reserve", v="Advanced-computing firms issued >$680bn of debt in 2026 to October (~31% of nonfinancial IG issuance); public debt outstanding >$1.1tn; off-balance-sheet obligations >$3tn", d="13 Nov 2026", src=["fedFsr"]),
 dict(k="Goldman Sachs", v="Hyperscaler gross debt issuance ~$420bn in 2027, 65-75% expected in USD IG", d="22 Sep 2026", src=["rtGs"]),
 dict(k="ECB", v="Big-tech off-balance-sheet commitments >$4tn (Q2 2026); most US hyperscalers FCF-negative in 2026", d="Nov 2026", src=["ecb"]),
]


claims = [
 dict(c="CoreWeave Q3 capex $14.5bn", st="Corrected", v="Cash capex $9.44bn (9M $23.56bn less H1 $14.12bn, 10-Q cash-flow statement). $14.5bn appears in neither the 10-Q nor the 8-K; accrual-basis additions are higher because $11.8bn of PP&E liabilities (incl. OEM-financed) were unpaid at 30 Sep", src=["crwvQ","crwvPr"]),
 dict(c="Nebius debt $14.19bn", st="Corrected (definition)", v="Net carrying amount $14,162.8m; principal $16,478.0m. Dashboard uses principal", src=["nbisFs"]),
 dict(c="IREN debt $8.9bn / cash $3.5bn", st="Corrected (definition)", v="$8.9bn is non-current debt only ($8,947m); total principal $10,041m (net $9,897m). $3.5bn is unrestricted cash ($3,522m); $5,778m incl. $2,256m restricted. Runway now uses $3.5bn", src=["irenQ"]),
 dict(c="Cipher debt $5.62bn", st="Corrected", v="Principal $6,016.3m; net carrying $5,447.2m. $5.62bn matches neither", src=["cifrQ"]),
 dict(c="Applied Digital debt n/a", st="Corrected", v="Principal $6,721.6m at 31 Aug 2026 (10-Q debt note and maturity table)", src=["apldQ"]),
 dict(c="WhiteFiber and Galaxy on Q2 data", st="Corrected", v="Both now on Q3 10-Qs (WhiteFiber filed 10 Nov 2026; Galaxy filed 9 Nov 2026)", src=["wyfiQ","glxyQ"]),
 dict(c="TeraWulf unrestricted cash $1.60bn excl. $753m restricted", st="Confirmed", v="$1,602.1m unrestricted; restricted $486.7m current + $266.5m non-current = $753.2m", src=["wulfQ"]),
 dict(c="Nvidia up to $105bn residual-value guarantee for OpenAI Ohio", st="Confirmed", v="8-K 17 Aug 2026: guaranties capped at $105bn for ~4.25 GW at SB Energy's PORTS campus; effective from lease commencement (~2028); OpenAI reimburses Nvidia", src=["nvda8k"]),
 dict(c="Nvidia $118bn total guarantees", st="Confirmed", v="10-Q (filed 9 Dec 2026): $118.0bn maximum gross exposure at 25 Oct 2026 ($105.0bn SB Energy/OpenAI Ohio + $9.5bn power/systems + $3.5bn neocloud land/power/shell; $712m partner escrow not netted); no payments made. Up from $108.5bn", src=["nvda10q","cnbcNvdaQ3","ttNvda"]),
 dict(c="Nvidia $32bn neocloud capacity commitments", st="Confirmed", v="10-Q (filed 9 Dec 2026): $32bn at 25 Oct 2026 (from $36bn; FY28 $6bn ... FY32+ $8bn), substantially all not yet effective - only after financing, deployment and acceptance; neoclouds may stop providing capacity and resell it", src=["nvda10q","cnbcNvda","ttNvda"]),
 dict(c="Meta Hyperion / Beignet: $27bn debt on ~$30bn asset, Meta 20%", st="Confirmed", v="$27.3bn A+ notes due 2049; total committed $28.8bn (S&P) / ~$27bn development cost (Meta); Blue Owl funds 80%, Meta 20%; Meta residual value guarantee for 16 years", src=["spHyp","metaHyp","bis140"]),
 dict(c="Oracle $288bn uncommenced leases", st="Confirmed", v="10-Q (31 Aug 2026): $288bn of additional lease commitments, substantially all data centres, commencing Q2 FY27-FY29, 15-19 year terms, off balance sheet", src=["orclQ"]),
 dict(c="Broadcom $63bn SPV", st="Confirmed", v="$63bn SPV (BofA, Citi, Morgan Stanley first lien; Blackstone second lien) buys Broadcom XPU racks to lease to Anthropic; Broadcom residual value support, max ~$43bn (8-K)", src=["avgoPr","avgo8k"]),
 dict(c="Van Nieuwerburgh ~$1.4tn AI DC debt estimate", st="Corrected", v="The NBER paper estimates ~$9.0tn of US AI DC investment 2025-32 (3.2% of GDP a year), not debt. The '$1.4tn of debt issued to date' is an informal tally quoted at a Brookings event, not a paper estimate; not used in the scale score", src=["nber","brook"]),
 dict(c="Lambda ~$20bn Nvidia lease guarantees", st="Unverifiable", v="Only The Information (paywalled) reports it; it does not fit Nvidia's disclosed $118bn guarantee breakdown (re-confirmed in the 9 Dec 10-Q: neocloud land/power/shell guarantees total $3.5bn). Shown as unverified News on Lambda's card; excluded from calculations", src=["infoLambda","ttNvda","nvda10q"]),
 dict(c="AI debt 4.3% of GDP vs subprime 9.0%", st="Corrected", v=f"{sp[2]['pct']}% (JPMorgan ~$1.2tn ÷ Q3 2026 GDP $33.1tn, BEA second estimate) vs {sp[1]['pct']}% (subprime ~$1.2tn ÷ 2007 GDP $14.47tn). Using the $1.4tn informal tally would give ~4.2%; 9.0% would need ~$1.3tn of subprime", src=["chiFed","fredQ3","gorton","fredGdpa"]),
]


# ---------- second-AI audit (22 Nov 2026): every number treated as a claim ----------
audit = [
 dict(g="Data / formula", c="Net debt mixes cash bases; Hut 8 net debt $1,175m should be ~$7,569.5m", st="Confirmed", v="Old build netted Hut 8's $6.39bn restricted cash and investments. All companies now use unrestricted cash; Hut 8 net debt = $7,726.4m − $156.9m = $7,569.5m · Calc", src=["hutQ"]),
 dict(g="Data / formula", c="Post-quarter financing applied asymmetrically (Nebius, TeraWulf in; Oracle, Cipher out)", st="Confirmed", v="Headline is now strict quarter-end; a pro-forma toggle adds all raises. Nebius Citi $3.5bn (6-K 22 Oct) and Cipher $850m 0% 2032 converts (16 Oct, 10-Q subsequent events) confirmed", src=["nbis6kCiti","cifrQ"]),
 dict(g="Data / formula", c="TeraWulf $400m revolver adds liquidity", st="Corrected", v="At 30 Sep borrowings + LCs were capped at $75m before first lease commencement with $74.0m of LCs out (~$1m usable). The Oct amendment raised commitments to $400m but the pre-commencement cap only to $150m (~$76m usable, pro-forma)", src=["wulfQ","wulf8kRev"]),
 dict(g="Data / formula", c="Oracle Nov 2026 '$10B notes/equity'", st="Corrected", v="$10.0bn of notes (7.000-8.650%) and, separately, $10.0bn of common stock (86.2m shares): $20bn gross. Pro-forma adds +$20bn cash, +$10bn debt", src=["orcl8k"]),
 dict(g="Data / formula", c="Nebius $980.8m revenue includes $325.1m one-off; run-rate EBITDA $1,863m overstated", st="Confirmed", v="Filing: $325.1m 'revenue from strategic partnerships', recognised at a point in time. Recurring view: ($465.8m − $325.1m) × 4 = $563m; leverage ~16x vs 4.9x · Calc", src=["nbisFs"]),
 dict(g="Data / formula", c="Applied Digital debt shown as $6.7216000000000005bn", st="Confirmed (bug)", v="Floating-point display bug; all numbers now go through one formatter ($6.72bn)", src=["apldQ"]),
 dict(g="Rubric", c="Oracle: $43.8bn on-balance-sheet leases and $288bn uncommenced", st="Confirmed", v="Operating lease liabilities $34,621m + finance $9,185m = $43,806m; $288bn of leases not yet commenced (10-Q). Lease-adjusted view added", src=["orclQ"]),
 dict(g="Rubric", c="S&P sees Oracle lease-adjusted leverage in the mid-4x range", st="Confirmed", v="S&P (Jul 2026): mid-4x in FY27 after adding $260bn of leases and $13bn of power obligations; downgrade risk if >4.5x · News", src=["ppcSP"]),
 dict(g="Rubric", c="Oracle BBB-/Baa2 negative; CDS >300bp", st="Confirmed", v="Moody's affirmed Baa2, outlook negative, 2 Nov 2026; S&P BBB-; CDS above 300bp (18 Nov) · News", src=["moodysOrcl","ppcSP","cnbcCds"]),
 dict(g="Rubric", c="Applied Digital counterparty 15/15 despite CoreWeave anchoring Polaris Forge 1 (400 MW)", st="Confirmed", v="CoreWeave leases 400 MW of ~1.41 GW at Polaris Forge 1 (10-Q). Counterparty cut to 10/15", src=["apldQ"]),
 dict(g="Rubric", c="Hut 8 gets 10/10 rating on project notes with 0.31x coverage; CoreWeave 3/10 at ~16% yields and >1,100bp CDS", st="Confirmed", v="Hut 8 BBB-/Baa2 notes are project-level; corporate EBITDA/interest 0.31x · Calc. CoreWeave 2031s 15.64% (19 Nov) and CDS 1,100-1,200bp · News. Bucket now 5 agency + 5 market", src=["hutQ","aiTracker","cnbcCds"]),
 dict(g="Addition", c="24M maturity coverage: CoreWeave 0.68x vs TeraWulf 9.0x", st="Corrected", v="CoreWeave 0.73x using the Reported $5.7bn undrawn ((4,122 + 5,700) ÷ 13,400); TeraWulf 7.2x strict ((1,602 + 1) ÷ 224), 7.5x pro-forma; 9.0x only if the full $400m revolver were usable · Calc", src=["crwvQ","wulfQ","wulf8kRev"]),
 dict(g="Addition", c="Cipher 1.5 months corporate runway vs $2.2bn ring-fenced project cash", st="Confirmed", v="Restricted cash $2,196.6m (10-Q). Runway ~1.5 months corporate vs ~5.4 project-funded · Calc", src=["cifrQ"]),
 dict(g="Addition", c="CoreWeave ~$9bn prepayments vs ~$11.8bn unpaid PP&E", st="Confirmed", v="~$9bn prepayments/deposits expected in the next 3 months · Mgmt (call 10 Nov); $11.8bn unpaid PP&E liabilities · Reported", src=["foolCrwv","crwvQ"]),
 dict(g="Addition", c="Nebius prepayments ~$10bn (2026) and $17-20bn (2027)", st="Confirmed", v="Q3 call · Mgmt", src=["foolNbis"]),
 dict(g="Addition", c="CoreWeave undrawn liquidity ~$5bn", st="Corrected", v="$5.7bn undrawn under the revolver, DDTL 4.0 and DDTL 5.5 · Reported (10-Q); '~$5bn' was the call's DDTL-only figure", src=["crwvQ","foolCrwv"]),
 dict(g="Systemic", c="Fed: >$3tn off-balance-sheet AI obligations", st="Confirmed", v="Fed FSR (13 Nov 2026) Box 2.2: >$1tn not-yet-commenced leases + >$2tn take-or-pay and residual-value guarantees at seven firms; undiscounted", src=["fedFsr"]),
 dict(g="Systemic", c="Meta Hyperion $27bn at ~90% LTV", st="Confirmed", v="$27.3bn of notes (S&P) vs ~$30bn asset → ~90% (Van Nieuwerburgh, Brookings); vs S&P's $28.8bn committed cost ~95% · Calc", src=["spHyp","brook"]),
 dict(g="Systemic", c="Broadcom $63bn SPV; Nvidia $32bn + $105bn+ backstops", st="Confirmed", v="Broadcom 8-K: $63bn SPV, residual support up to ~$43bn. Nvidia: $32bn neocloud commitments; $118bn guarantees incl. up to $105bn for OpenAI Ohio (10-Q)", src=["avgo8k","avgoPr","cnbcNvda","cnbcNvdaQ3","nvda8k","nvda10q"]),
 dict(g="Systemic", c="~$1.4tn AI debt stack, ~50% banks / ~50% private credit", st="Unverifiable", v="An informal tally quoted at a Brookings event (8 Oct 2026), not a measured estimate. The Fed instead reports >$1.1tn of public advanced-computing debt held mainly by mutual funds, pensions and insurers; large-bank AI C&I ~$150bn outstanding (Chicago Fed). Not used", src=["brook","fedFsr","chiFed"]),
 dict(g="Systemic", c="$50-59bn of AI ABS/CMBS", st="Unverifiable", v="Not found in a readable dated source (the CREFC deck has no text layer). BIS puts SPV-linked bonds/ABS at $75-100bn in 2026. Not used", src=["bis140"]),
 dict(g="Systemic", c="Untraceable holders / opacity gap", st="Confirmed (qualitative)", v="Fed: private-credit and SPV structures make the debt hard to measure; Barr (16 Nov): hard to know where the risk resides. No number to verify", src=["fedFsr","barr"]),
 dict(g="Macro", c="$420bn hyperscaler issuance in 2027", st="Confirmed", v="Goldman Sachs forecast of gross hyperscaler debt issuance, 65-75% in USD IG (Reuters, 22 Sep 2026) · News", src=["rtGs"]),
 dict(g="Macro", c="US utility capex ~$1.3tn in 2026-30", st="Confirmed", v="S&P RRA: $1.295tn across 46 utilities (23 Apr 2026) · News", src=["spUtil"]),
 dict(g="Macro", c="191 GW of data-centre capacity at siting risk after the midterms", st="Confirmed", v="Orennia via Utility Dive (17 Nov 2026): ~191 GW of planned capacity faces new risk. Rystad's risked view: delays of ~1-3 GW (>10 GW if sustained) · News", src=["udive","rystad"]),
 dict(g="Macro", c="GAAP depreciation 5-6 years vs 3-4 year economic GPU life", st="Corrected", v="Nebius extended server lives from 4 to 5 years in 2026 · Reported; ECB cites 6-year accounting lives vs 1-3 year economic life · News. The '3-4 year' figure has no dated source", src=["nbisFs","ecb"]),
 dict(g="Prior pack", c="SpaceX xAI 12.5% notes outstanding", st="Corrected", v="Repaid 5 Mar 2026 (10-Q)", src=["spcxQ"]),
 dict(g="Prior pack", c="Saturn ~$44bn", st="Corrected (filing wins)", v="SpaceX 8-K (26 Oct): ~$40bn Apollo master finance lease; $44bn is Reuters' 20 Nov deal size · News", src=["spcx8kLease","rtSaturn"]),
]

# ---------- systemic (inside the AI vs 2008 tab) ----------
obs = [
 dict(k="Seven large AI firms (Fed)", v=">$3tn", d=">$1tn not-yet-commenced leases + >$2tn take-or-pay and residual-value guarantees; undiscounted", tag="News (Fed FSR)", src=["fedFsr"]),
 dict(k="Oracle uncommenced leases", v="$288bn", d="Data centres; commence Q2 FY27-FY29; 15-19 year terms", tag="Reported", src=["orclQ"]),
 dict(k="Nvidia guarantees", v="$118bn", d="Incl. up to $105bn credit-support guarantees for OpenAI Ohio; plus $32bn contingent neocloud capacity commitments (Q3 FY27 10-Q)", tag="Reported", src=["nvda10q","nvda8k","cnbcNvdaQ3","cnbcNvda"]),
 dict(k="Broadcom-Anthropic SPV", v="$63bn", d="Broadcom residual-value support up to ~$43bn", tag="Reported", src=["avgo8k","avgoPr"]),
 dict(k="SpaceX GPU finance lease", v="~$40bn", d="Apollo-managed; commences H1 2027", tag="Reported", src=["spcx8kLease"]),
 dict(k="Meta Hyperion (Beignet)", v="$27.3bn", d="Notes on a ~$30bn asset (~90% LTV · Calc); Meta 20% / Blue Owl 80%; 16-year residual-value guarantee", tag="News", src=["spHyp","metaHyp","brook"]),
]
holders = [
 dict(k="Public debt of advanced-computing firms", v=">$1.1tn outstanding; >$680bn issued in 2026 to Oct", d="Held mainly by mutual funds, pensions and insurers (Fed)", tag="News (Fed FSR)", src=["fedFsr"]),
 dict(k="Large-bank AI-adjacent C&I", v="~$450bn commitments / ~$150bn drawn", d="Late 2025", tag="News (Chicago Fed)", src=["chiFed"]),
 dict(k="SPV bonds / ABS", v="$75-100bn in 2026", d="BIS Bulletin 140", tag="News", src=["bis140"]),
 dict(k="Private credit (forecast)", v="~$800bn of a $1.5tn gap to 2028", d="Morgan Stanley, Jul 2025", tag="News", src=["ms"]),
 dict(k="2027 hyperscaler issuance (forecast)", v="~$420bn gross", d="65-75% in USD IG (Goldman)", tag="News", src=["rtGs"]),
 dict(k="Market price of AI credit", v="Median AI spread 437bp vs JNK 248bp", d="19 Nov 2026 prices", tag="News", src=["aiTracker"]),
 dict(k="'~$1.4tn, half with banks'", v="n/a", d="Informal tally at a Brookings event - not a measured estimate; not used", tag="Unverifiable", src=["brook"]),
]
grid = [
 dict(k="US utility capex 2026-30", v="~$1.3tn", d="S&P RRA $1.295tn across 46 utilities", tag="News", src=["spUtil"]),
 dict(k="Planned DC capacity facing new siting risk", v="~191 GW", d="Orennia via Utility Dive; Rystad risked delay ~1-3 GW (>10 GW if sustained)", tag="News", src=["udive","rystad"]),
 dict(k="Rates", v="+50bp floated for Dec FOMC", d="Waller, 18 Nov; use the refinancing-shock slider to see the hit to coverage", tag="News", src=["cnbcWaller"]),
 dict(k="GPU useful lives", v="5-6 yr accounting vs 1-3 yr economic", d="Nebius 4→5 yr (Reported); ECB on hyperscalers (News)", tag="Reported / News", src=["nbisFs","ecb"]),
]

discrepancies = [
 dict(t="Applied Digital bridge date and CoreWeave DDTL 4.5 size", d="Applied Digital: the 7 Dec 8-K dates the secured bridge agreement 20 Nov 2026; dashboard text uses 23 Nov, the date of the company press release (no conflict of substance). CoreWeave: the 7 Dec prospectus describes DDTL 4.5 as up to ~$4.3bn and not yet documented; IFR reported $4.347bn raised (Digitimes' $3.45bn was treated as an error on 5 Dec). Consistent with rounding; facility not counted until closed.", s="Filing used", src=["apld8kNotes","crwv424b","ifrCrwvTlb"]),
 dict(t="Hut 8 contracted base-term value", d="Q3 release (4 Nov): ~$26.6bn. 1 Dec release: +26% to ~$35.4bn after the $7.2bn lease, implying ~$28.2bn before it ($35.4bn − $7.2bn; '+26%' implies ~$28.1bn) · Calc. The ~$1.6bn gap is not explained in either release (possibly a definition or escalator change). The dashboard shows management's latest $35.4bn; display only, not a score input.", s="Open (Mgmt)", src=["hutPrLease","hutPr"]),
 dict(t="Nebius 2026 revenue guidance wording", d="Some news (Reuters, 24/7 Wall St.) describes the 12 Nov update as a cut to $3.0-3.2bn; the Q3 shareholder letter says revenue 'at the low end of our $3.0-3.4 billion range'. Management wording is used.", s="Resolved (Mgmt)", src=["nbisShlQ3","nbisPr"]),
 dict(t="Net debt and runway: one cash definition", d="Headline net debt and runway use unrestricted cash for every company; restricted / ring-fenced cash appears only on the project-funded basis. Hut 8 net debt $1,175m → $7,569.5m (the old figure netted $6.39bn of restricted cash and investments); Hut 8 runway 68 → ~11 months (68 on the project basis); Cipher ~1.5 months (5.4 project basis).", s="Method (audit)", src=["hutQ","cifrQ"]),
 dict(t="Post-quarter financing: strict vs pro-forma", d="Headline = strict quarter-end balances. The pro-forma toggle adds all post-quarter raises symmetrically: Nebius Citi $3.5bn, TeraWulf revolver (~$76m usable), Oracle $10bn notes + $10bn equity, Cipher $850m converts (less $165.9m exchanged), IREN ~$630m ATM, WhiteFiber $70m DDTL advance. Earlier versions counted Nebius' and TeraWulf's facilities but not Oracle's or Cipher's raises.", s="Method (audit)", src=["nbis6kCiti","wulf8kRev","orcl8k","cifrQ","irenQ","wyfi8k"]),
 dict(t="Rating bucket replaced", d="The 10-point agency bucket is now 5 points agency + 5 points market-implied cost (bond spread or, where no bonds trade, highest-rate borrowing − UST5). Hut 8 drops from 10 rating points to 7; CoreWeave from 3 to 1.", s="Method (audit)", src=["aiTracker","hutQ"]),
 dict(t="SpaceX xAI notes", d="Earlier pack listed xAI 12.5% notes; the 10-Q says they were repaid on 5 Mar 2026.", s="Corrected", src=["spcxQ"]),
 dict(t="Oracle debt after the 10-Q", d="Oracle issued $10bn notes and $10bn of common stock (86.2m shares) in early Nov 2026 (8-K). Since 15 Dec the headline uses the 30 Nov balance sheet, which already includes both; no pro-forma add-on remains. The Q2 10-Q (filed 15 Dec) matches every 8-K figure used (cash $33,884m, borrowings $134,851m, H1 OCF and capex, RPO), so verification moved from Pending to Yes on 16 Dec.", s="Verified (10-Q)", src=["orcl8k","orclQ2pr","orclQ2"]),
 dict(t="Oracle $15.7bn supplier facility: liquidity or not", d="The 10-Q shows a committed, undrawn $15.7bn Supplier Credit Agreement. The runway rule counts committed undrawn facilities, but this one can only fund specified equipment purchases and each draw is capped at the equipment price - the same profile as CoreWeave's DDTL 4.5, which is not counted until drawn. Treated the same way: shown in the drawer and pro-forma notes, excluded from liquidity on both bases. Counting it would lift Oracle's runway from ~4 to ~6 months, runway points 3 -> 8 and the score 74 -> 79 (Calc) - flagged as the main judgement call in Oracle's score. Lender identity (Nvidia) is News only (Semafor via Reuters).", s="Method (consistent with DDTL 4.5)", src=["orclQ2","rtOrclNvda","crwv8kDdtl45"]),
 dict(t="APLD escrow: Needham vs filing", d="The 9-15 Dec items carried the $989m APLD ComputeCo 4 escrow as Needham (News) and said it was not in the 8-K text. The 8-K main document (Item 1.01) and the indenture (Ex. 4.1) both describe it, with a 30 Jun 2027 Escrow Outside Date and special mandatory redemption. Now Reported; earlier wording corrected.", s="Corrected (filing)", src=["apld8kMain","apldEx41","bsNeedham"]),
 dict(t="Saturn size: KBRA final vs CNBC preliminary", d="KBRA's final ratings (15 Dec) cover ~$29.5bn of Class A-2/A-3 and ~$2.6bn of Class B (~$32.1bn, Calc); CNBC (1 Dec) cited Class A $27.2bn and Class B $2.4bn from the preliminary report; SpaceX's 8-Ks size the lease at ~$40bn principal and up to ~$51.3bn of equipment. Different scopes (rated notes vs lease principal vs equipment cost); none is in headline leverage until the lease commences.", s="Scope difference; not in headline", src=["kbraSaturn","cnbcSpvFin","spcx8kLease","spcx8kMel"]),
 dict(t="Oracle debt: Bloomberg vs 8-K", d="Bloomberg (via Headliner, 14 Dec) cites ~$124.5bn of Oracle debt outstanding; the 8-K balance sheet shows notes payable and other borrowings of $134,851m at 30 Nov ($9,924m current + $124,927m non-current). Filing figure used; the Bloomberg number may exclude current portion or use a different date - unresolved which, but not material to the choice.", s="Filing used", src=["orclQ2pr","hdlOrclCds"]),
 dict(t="Oracle RPO: year-on-year vs sequential", d="The 8-K headline says RPO is up $115bn year-on-year to $638bn; against the $664bn in the 31 Aug 10-Q it is down $26bn (-3.9%, Calc), which CNBC and investingLive also note. Management attributes part of this to contracts removed under the US remote-access rule (mostly replaced; no amounts given). Both views shown; the sequential decline is not an error.", s="Both shown", src=["orclQ2pr","orclQ","cnbcOrclQ2","ilOrclFour"]),
 dict(t="Saturn size: filing vs news", d="SpaceX's 8-K (26 Oct) describes an Apollo-managed master finance lease of ~$40bn aggregate principal; Reuters reported a ~$44bn deal on 20 Nov. Filing figure used. A3 is a tranche class (Apr 2033), not a rating. Not in headline leverage until the lease commences (H1 2027).", s="Filing used", src=["spcx8kLease","rtSaturn","handoff"]),
 dict(t="IREN backlog vs RPO", d="Management's $20.3bn backlog vs $6.3bn RPO in XBRL; backlog includes lease contracts that RPO excludes.", s="Definition", src=["irenQ","irenPr"]),
 dict(t="Core Scientific capex", d="Q3 capex $985.1m in the results release (incl. land) vs $541m PP&E purchases in the 10-Q cash-flow statement. Filing figure used.", s="Filing used", src=["corzQ"]),
 dict(t="CoreWeave cash & backlog", d="$6.5bn cash on the call (incl. securities) vs $6.4bn incl. restricted / $4.1bn unrestricted in the 10-Q; $132.5bn backlog vs $132.3bn RPO.", s="Minor", src=["crwvQ","crwvPr"]),
 dict(t="Nebius EBITDA quality", d="Q3 adj. EBITDA includes $325.1m of non-recurring revenue; excluding it, leverage is ~16x rather than 4.9x - now a switchable recurring-EBITDA view.", s="Quality", src=["nbisFs"]),
 dict(t="Nebius maturity wall", d="Handoff placed the undrawn $3.5bn Citi facility in the 2027 maturity bucket and in liquidity. It is now liquidity only.", s="Corrected", src=["nbisFs"]),
 dict(t="WhiteFiber RPO drop", d="RPO fell to $729.0m at 30 Sep from $1,008.0m at 30 Jun (10-Q XBRL) even as the 10-year ~$865m Nscale order started billing; reason not explained in the extract reviewed.", s="Open", src=["wyfiQ"]),
 dict(t="Fluidstack funding", d="Fluidstack says it raised $830m in January at $7.5bn (Bloomberg); Dealroom reports a $750m round at $7.5bn. An unverified '$15bn project debt' figure is excluded.", s="Unverified", src=["bbgFs","drFs"]),
 dict(t="Private-company figures dropped", d="Handoff items without a dated source were removed: Lambda $926m TLB / ~$1bn May facility / JPMorgan loan; Crusoe ~$2.2bn corporate facilities, ~$2bn 2026 revenue, Abilene JV loans.", s="Removed", src=["handoff"]),
 dict(t="Nscale", d="Q3 figures are preliminary and unaudited (S-1/A); debt jumped from $137m (30 Jun) to $5.5bn (30 Sep).", s="Preliminary", src=["nsclS1"]),
 dict(t="Debt: principal vs carrying", d="Another AI's comparison used carrying or non-current amounts (Nebius $14.2bn, IREN $8.9bn, Cipher $5.6bn). The dashboard uses principal per filing debt notes: Nebius $16.48bn, IREN $10.04bn, Cipher $6.02bn, Applied Digital $6.72bn.", s="Definition", src=["nbisFs","irenQ","cifrQ","apldQ"]),
 dict(t="CoreWeave capex", d="Q3 cash capex is $9.44bn (10-Q cash flow); a $14.5bn figure circulating is not in the 10-Q or 8-K. Accrual-basis additions are higher ($11.8bn unpaid PP&E liabilities).", s="Filing used", src=["crwvQ"]),
 dict(t="Van Nieuwerburgh '$1.4tn debt'", d="The NBER paper's estimate is ~$9.0tn of investment, not debt; the $1.4tn debt figure is an informal tally from a Brookings event.", s="Corrected", src=["nber","brook"]),
 dict(t="Lambda '$20bn Nvidia guarantees'", d="Reported only by The Information; inconsistent with Nvidia's $118bn guarantee breakdown. Unverified, excluded from calculations.", s="Unverified", src=["infoLambda","ttNvda"]),
 dict(t="CoreWeave GPUs up for 2027 renewal", d="Resolved: CEO Intrator on the Q3 call (10 Nov) said more than 130,000 GPUs come off contract in 2027 and another ~170,000 in 2028 (~$4bn incremental annualised revenue from 2027 renewals, ~$10bn incl. 2028; outside backlog). McBee (18 Nov) matches the 130k. Wells Fargo's 170,000-in-2027 (20 Nov) appears to apply the 2028 figure; the management figure is used. Not in a filing; not used in calculations.", s="Resolved (Mgmt)", src=["bzCrwvGpu","sfMcBee","wfCrwv"]),
 dict(t="Core Scientific undrawn revolver", d="The dashboard showed no undrawn facilities; the Q3 10-Q shows a $100m JPMorgan revolver (Aug 2026, matures Aug 2029) with no borrowings at 30 Sep, plus a $500m L/C facility. The revolver is now counted as committed undrawn (draws need a >=$3bn market cap); the L/C facility is not. Headline score unchanged (41).", s="Corrected (filing)", src=["corzQ"]),
 dict(t="Oracle capex guide", d="FY27 capex of $90-95bn (and ~$70bn net cash outlay) is now confirmed by management in the 14 Dec 8-K Ex. 99.1; it was News-only before. The 10-Q says only that FY27 capex will be higher than FY26 (no number).", s="Resolved (Mgmt, 8-K)", src=["orclQ2pr","orclQ2","handoff"]),
]
gaps = ("Not disclosed: active MW for Nebius, IREN, Oracle, Cipher and Hut 8; Galaxy dollar backlog; Nscale financing costs, maturities, capex and interest; "
        "TeraWulf Google backstop size; Oracle revolver availability (not in the Q2 10-Q; the $15.7bn supplier facility is equipment-only) and the 24-month ladder beyond the $9.9bn current portion; SpaceX ladder and undrawn lines; costs attributable to Nebius' $325.1m point-in-time revenue; CDS levels for names other than CoreWeave and Oracle; total debt for Lambda, Crusoe, Fluidstack and Together AI; Oracle full maturity ladder after the Nov notes. "
        "Street estimates not collected (management guidance used). Agency ratings come from the earlier research pack (agency/news), not filings - "
        "original links not retained. Several named-contract sizes (CoreWeave-Meta/OpenAI, Nebius-Meta, Oracle-OpenAI) are News from the earlier pack.")

edgar = dict(checked=now.strftime("%d %b %Y %H:%M SGT"),
  result=("EDGAR submissions checked for all 13 SEC registrants. No 10-Q/10-K/20-F/6-K newer than the handoff. Newer filings incorporated: "
          "Oracle 8-K (4 Nov 2026, $10bn notes + $10bn equity), Nebius 6-K (22 Oct, Citi facility), TeraWulf 8-K (23 Oct, revolver), SpaceX 8-K (26 Oct, GPU finance lease), WhiteFiber 10-Q and 8-Ks (3 and 10 Nov 2026), CoreWeave Form 144s (20 Nov 2026). Re-checked 23 Nov 2026: nothing newer than 20 Nov for any registrant (weekend). Re-checked 24 Nov 2026: Nvidia 8-K Item 5.02 (23 Nov, Huang reinstated as CEO) is the only new 8-K; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; Nvidia's Q3 FY27 10-Q still not filed; no Applied Digital 8-K yet for its 23 Nov lease and bridge facility (press releases used, Mgmt). Re-checked 25-26 Nov: Applied Digital 8-K Items 1.01/3.02/7.01 (24 Nov, PEPA raised to $2.5bn) incorporated; CoreWeave Forms 4 (RSU tax withholding). Re-checked 27 Nov 2026 (EDGAR closed 26 Nov for US Thanksgiving): no new 10-Q/10-K/20-F/6-K/8-K/424B for any registrant; IREN AGM results 8-K and Nvidia's Q3 FY27 10-Q still not filed; no new Nscale S-1 amendment since 12 Nov; Galaxy Forms 4 (25 Nov, CEO and CFO open-market purchases) and a Core Scientific director Form 4 (10b5-1 sale) reviewed. Re-checked 28 Nov 2026 (27 Nov US half day): Applied Digital 8-K Items 7.01/9.01 (dated 25 Nov, filed 27 Nov; investor presentation) incorporated as Mgmt; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; IREN AGM results 8-K, CoreWeave DDTL 8-K and Nvidia's Q3 FY27 10-Q still not filed; no new Nscale S-1 amendment; Jane Street Schedule 13G on TeraWulf (5.9% at 20 Nov) and an Applied Digital director Form 144 (93,750 shares, ~$1.17m) reviewed. Re-checked 30 Nov 2026 SGT (weekend): nothing new. Re-checked 1 Dec 2026 SGT (covering 30 Nov US): Core Scientific 8-K Items 1.01/2.03/7.01 (dated 23 Nov, filed 30 Nov; $1.125bn bridge) incorporated as Reported (pro-forma); Applied Digital POSASR (Series G resale shares) and Forms 4 (President purchase, director sale) and a Hut 8 8-K Item 8.01 (derivative settlement) reviewed; Nebius Form 144 (officer, 442 shares) not material; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; IREN AGM results 8-K, any CoreWeave TLB 8-K and Nvidia's Q3 FY27 10-Q still not filed; no new Nscale S-1 amendment. Re-checked 2 Dec 2026 SGT (covering 1 Dec US): IREN 8-K Item 5.07 (final 24 Nov AGM results; overdue item closed) and Hut 8 8-K Items 1.01/8.01 (27 Nov American Bitcoin master buyout; 1 Dec $7.2bn lease release) incorporated as Reported/Mgmt; Applied Digital Form 4 (director purchase), CoreWeave Form 144 (CFO) and Nebius Form 144 (director-linked trust) reviewed, not material; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; no CoreWeave TLB 8-K yet; Nvidia Q3 FY27 10-Q still not filed (due 4 Dec); no new Nscale S-1 amendment or SpaceX filing. Re-checked 3 Dec 2026 SGT (covering 2 Dec US): WhiteFiber 8-K Item 5.07 (1 Dec AGM; all proposals passed), Nebius Schedule 13G (Jane Street 5.8%), Cipher Form 4 (V3 Holding prepaid-forward settlement, 1,805,000 shares) and Core Scientific Form 4 (officer 10b5-1 sale) reviewed, not material; no new 10-Q/10-K/20-F/6-K, 8-K financing item or 424B for any registrant; no CoreWeave TLB 8-K yet (books close 3 Dec); Nvidia Q3 FY27 10-Q still not filed (due 4 Dec); no new Nscale S-1 amendment or SpaceX filing. Re-checked 4 Dec 2026 SGT (covering 3 Dec US): Nvidia Form 3 (Huang, re-appointed CEO), Nebius Forms 4 (CFO RSU tax sale; director 10b5-1 sale), CoreWeave Form 4 (CFO 10b5-1 sales) and Galaxy Forms 4 (RSU tax withholding) reviewed, not material; no new 10-Q/10-K/20-F/6-K, 8-K or 424B for any registrant; no CoreWeave TLB 8-K yet (books closed 3 Dec, flexed to S+300); Nvidia Q3 FY27 10-Q still not filed (due 4 Dec US); no new Nscale S-1 amendment (IPO pushed to 2027 per Bloomberg) or SpaceX filing. Re-checked 5 Dec 2026 SGT (covering 4 Dec US): Nvidia NT 10-Q (material weaknesses in ICFR; FY26 ICFR conclusion no longer relied upon; 10-Q due by 9 Dec); SpaceX 8-K Item 2.03 (definitive Apollo master equipment lease, up to ~$51.3bn, ~8.28%); Nvidia director Form 4 (gift) reviewed, not material; no new 10-Q/10-K/20-F/6-K, 8-K financing item or 424B for any other registrant; no CoreWeave TLB 8-K yet; no TeraWulf bond filing yet. Re-checked 7 Dec 2026 SGT (covering 4 Dec after-hours through the weekend): no new filings of any form for the 14 registrants since the 4 Dec NT 10-Q, SpaceX 8-K and Nvidia Form 4; Nvidia Q3 FY27 10-Q still pending (due by 9 Dec); no CoreWeave TLB 8-K, TeraWulf bond filing or Nscale S-1 amendment. Re-checked 8 Dec 2026 SGT (covering 4 Dec after-hours through 7 Dec US): CoreWeave S-3ASR and two 424B2 prospectus supplements (preliminary and final) for the $3.0bn Jane Street equity and warrant offering (7 Dec; Recent Developments: DDTL 4.5 still entering documentation; not yet closed) incorporated as Reported; Applied Digital 8-K Items 7.01/8.01/9.01 ($1.49bn APLD ComputeCo 4 senior secured notes proposed; investor deck) incorporated as Reported/Mgmt; SpaceX 8-K Item 8.01 (Tesla combination evaluation discontinued) incorporated; Nvidia director Form 144, Galaxy CEO Form 4 purchase and FMR Schedule 13G/A reviewed, not material; no new 10-Q/10-K/20-F/6-K for any registrant; Nvidia Q3 FY27 10-Q still pending (due by 9 Dec US); no CoreWeave DDTL 4.5 8-K, TeraWulf offering document or Nscale S-1 amendment. Re-checked 9 Dec 2026 08:40 SGT (covering 7 Dec after-hours through 8 Dec US): Applied Digital 8-K Item 8.01 ($1.49bn 8.500% APLD ComputeCo 4 notes priced at 95.607%, close ~11 Dec) incorporated as Reported; Galaxy CEO Form 4 purchase (406,087 shares), Oracle CAO and TeraWulf CAO Forms 4 reviewed, not material; no new 10-Q/10-K/20-F/6-K for any registrant; Nvidia Q3 FY27 10-Q still not filed (due 9 Dec US); no CoreWeave 8-K for the equity close or DDTL 4.5, no TeraWulf offering document, no Nscale S-1 amendment, no WhiteFiber NC-1 funding 8-K. Re-checked 10 Dec 2026 08:40 SGT (covering 8 Dec after-hours through 9 Dec US; via EDGAR company filing indexes because the data.sec.gov submissions API refused this run): CoreWeave 8-K Item 8.01 ($3.0bn equity offering closed 9 Dec, net ~$2,960.4m) incorporated as Reported and counted on the pro-forma basis; Nvidia Q3 FY27 10-Q filed 9 Dec (disclosure controls not effective, material weaknesses, no misstatement; $118.0bn guarantees and $32bn neocloud commitments confirmed) and 8-K Item 5.02 (CEO $1 salary, retention RSUs) incorporated as Reported; Nvidia director and Core Scientific officer 10b5-1 Forms 4 reviewed, not material; no new 10-Q/10-K/20-F/6-K for any other registrant; no CoreWeave DDTL 4.5 8-K, Applied Digital closing 8-K, TeraWulf offering document, Nscale S-1 amendment or WhiteFiber NC-1 funding 8-K. Re-checked 11 Dec 2026 08:45 SGT (covering 9 Dec after-hours through 10 Dec US; via EDGAR company filing indexes): Nvidia Forms 4 (8 Dec retention RSUs) and Kress Form 144, Cipher Form 4 (Bitfury prepaid-forward settlement) reviewed, not material; Bit Digital 8-K (WhiteFiber bridge repayment expected Q2 2027) noted as Reported/Mgmt, WhiteFiber inputs unchanged; no new 10-Q/10-K/20-F/6-K for any registrant; no CoreWeave DDTL 4.5 8-K, Applied Digital closing 8-K, TeraWulf offering document, Nscale S-1 amendment or WhiteFiber NC-1 funding 8-K. Re-checked 12 Dec 2026 08:50 SGT (covering 10 Dec after-hours through 11 Dec US; via EDGAR company filing indexes for 15 registrants incl. Bit Digital): Nvidia Forms 4 (RSU tax withholding; Kress 10b5-1 sales), Applied Digital Forms 4 (CEO and President PSU vesting) and CoreWeave CFO Form 144 reviewed, not material; no new 10-Q/10-K/20-F/6-K for any registrant; no Applied Digital closing 8-K, CoreWeave DDTL 4.5 8-K, TeraWulf offering document, Nscale S-1 amendment or WhiteFiber NC-1 funding 8-K. Re-checked 14 Dec 2026 08:45 SGT (covering 11 Dec after-hours through 13 Dec US; via EDGAR company filing indexes for 15 registrants incl. Bit Digital): SpaceX CFO Form 4 (charitable gift) reviewed, not material; no new 10-Q/10-K/20-F/6-K for any registrant; still no Applied Digital closing 8-K (expected close ~11 Dec US), CoreWeave DDTL 4.5 8-K, TeraWulf offering document, Nscale S-1 amendment or WhiteFiber NC-1 funding 8-K; Oracle Q2 FY27 not yet reported. "
          "Reviewed, not material to credit: Oracle 8-K Item 5.07 (20 Nov), SpaceX 8-K Item 5.02 (6 Nov), Applied Digital 8-K Item 5.07 (6 Nov), Applied Digital Schedule 13D/A (20 Nov), IREN Schedule 13G (19 Nov), Schedule 13G/13D and Form 4 filings."),
  src=["orcl8k","nbis6kCiti","wulf8kRev","spcx8kLease","wyfiQ","wyfi8k","wyfi8kb","crwv144","nvda8kCeo","apld8kPepa","crwv4Rsu","glxy4Buy","apld8kDeck","corz8kBridge","apldPosasr","hut8kDeriv","irenAgm8k","hut8kLease","insidersDec1","filingsDec2","cifr4V3","crwv424b","apld8kNotes","spcx8kTesla","filingsDec7","apld8kPrice","filingsDec8","crwv8kClose","nvda10q","nvda8kPay","filingsDec9","filingsDec10","btbt8kDec10","filingsDec11","filingsDec13","filingsDec14","orclQ2","glxy8kExch","filingsDec15","wulf8kPrice","corz8kErcot","shaz8kBrook","corz8kDraw200","wyfi8kFund","glxy8kBitgo","filingsDec22"])

out = dict(
  updated_iso=now.isoformat(timespec="seconds"), updated_sgt=now.strftime("%d %b %Y, %H:%M"), asof="26 Dec 2026",
  sources=S, companies=companies, agg=agg, cost=cost, news=news, earlier=earlier, upcoming=upcoming,
  scale=scale, sim=dict(factors=sim, score=simScore), telecom=telecom, verdict=verdict, macro=macro,
  discrepancies=discrepancies, claims=claims, gaps=gaps, edgar=edgar,
  audit=audit, changelog=changelog, obs=obs, holders=holders, grid=grid,
)
# integrity check: every src key exists
def keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "src" and isinstance(v, list):
                for x in v: yield x
            elif k == "filing" and isinstance(v, dict): yield v["src"]
            else: yield from keys(v)
    elif isinstance(o, list):
        for v in o:
            if isinstance(v, tuple) and len(v) == 3:
                for x in v[2]: yield x
            else: yield from keys(v)
missing = sorted({k for k in keys(out) if k not in S})
assert not missing, missing
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "..", "data.js"), "w") as f:
    f.write("// Neocloud Credit Dashboard data - generated by tools/build_data.py. Do not edit by hand.\n")
    f.write("window.NCD = " + json.dumps(out, ensure_ascii=False, indent=1) + ";\n")
print("built", out["updated_sgt"], "SGT | sim", simScore, "| scale", scale["score"], "| coreDebt", agg["coreDebt"])
for r in changelog: print(f"{r['name']:18} {r['old']} -> {r['new']} (pf {r['pf']}) | {r['note']}")
