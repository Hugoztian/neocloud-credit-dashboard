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
 "orcl": "Rating 8 → agency 4 (BBB band) + market 3 (318bp); Nov raises only on pro-forma",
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
 dict(date="2026-12-08", co="APLD", tag="Reported", h="Applied Digital 8-K (Item 8.01): APLD ComputeCo 4 prices its $1.49bn of 8.500% senior secured notes due 2031 at an issue price of 95.607%; expected to close on or around 11 Dec; funds the 150 MW Delta Forge 1 building (Meta subsidiary tenant), repays the 20 Nov bridge and funds the debt-service reserve",
      d="Secured by first-priority liens on substantially all ComputeCo 4 and subsidiary-guarantor (APLD AEX-01 HoldCo, AEX-01, AEX-01 LandCo) assets and a pledge of ComputeCo 4's equity; Applied Digital gives a customary completion guarantee (Reported). Gross proceeds ~$1,424.5m before fees (1,490 x 95.607%; Calc) - a ~4.4-point discount on top of the 8.5% coupon, above the 8.25% illustrative coupon in the 7 Dec investor-deck model (Mgmt). TIKR notes Applied Digital's June project notes priced at 7.000% at par (News) - the step-up is the read-across for lease-backed data-centre HY. Not counted until closed; the $300m bridge is not counted either. Score unchanged.", src=["apld8kPrice","apldPrPrice","apld8kNotes","tikrOrclJupiter"]),
 dict(date="2026-12-08", co="Nvidia", tag="News", h="Semafor: Nvidia's finance team expects to finalise the delayed Q3 FY27 10-Q on Wednesday (9 Dec US, the NT 10-Q deadline), but some directors would rather take more time; changes could range from expanded risk-factor and controls disclosure to reclassifying revenue tied to Megaspeed - 10-Q not on EDGAR as of 9 Dec 08:40 SGT",
      d="If the deadline is missed, Nasdaq issues a deficiency notice that Nvidia must disclose; Nvidia then has 60 days to submit a compliance plan and up to 180 days from 9 Dec to file (Motley Fool, 8 Dec). Separately, a shareholder (Jennis Trust) filed a derivative suit in the Delaware Court of Chancery on 4 Dec against Huang and ten directors over his reinstatement (CNBC, 8 Dec); a federal securities class action and SEC/DOJ probes are already pending. News; supplier read-across only (S&P AA CreditWatch negative unchanged). Inputs unchanged.", src=["semNvda10q","foolNvda10q","cnbcNvdaSuit","nvdaNt"]),
 dict(date="2026-12-08", co="CIFR", tag="Mgmt", h="Cipher (Wells Fargo TMT Summit, 8 Dec; third-party summary): its last project financing reached 98% loan-to-cost, but it now expects ~80-85% to be available; avoiding dilutive equity at current prices - options include tenant capex reimbursements, selling part of the cash flows, or refinancing the first project bonds when they become callable in ~9-10 months",
      d="Mgmt via Quartr's event summary (not a filing): three campuses totalling 700 gross MW under construction for Amazon and an LLM tenant, full handover expected by mid-2027; leases average 17 years with ~$860m average annual NOI over their term (Mgmt); deep negotiations on 270 gross MW in Ohio and Texas; an ERCOT update on the 1 GW Colchis site is expected Thursday (10 Dec). Lower future LTC means more equity per new project - pipeline growth, not the existing contracted build, is what tightens. Inputs and score unchanged.", src=["quartrCifr"]),
 dict(date="2026-12-08", co="HUT / GLXY / CIFR", tag="News", h="ERCOT told Texas regulators (3 Dec) it wants to resume energisation approvals for nine large loads (~5 GW peak) expected to pass the Batch Zero eligibility audit on 10 Dec; Blockspace says Hut 8 Beacon Point, Galaxy Helios and Cipher Stingray could be among them (ERCOT has not named the projects)",
      d="Hut 8's Beacon Point Phase 2 project financing is gated by the 10 Dec audit and 17 Dec unconditional classification (already in Coming up). Galaxy's president (Goldman Sachs conference, 7 Dec; third-party summary) said the Texas election result 'definitely creates an overhang' - Helios I and II have a clear path, Helios III and other Batch Zero projects a slower one - and that 'money is more expensive than I have ever seen' (Mgmt). News; not counted.", src=["bsErcotNames","bsErcot","rtoErcot","druckGlxy"]),
 dict(date="2026-12-08", co="Oracle", tag="Opinion", h="Opinion: Citi (Radke) says Oracle's funding needs have fallen materially - it models ~$20-30bn a year of cash-capex relief from customer prepayments, supplier financing and customer-provided hardware, FCF-positive in 2H FY28 and no further raises assumed after the $20bn November financing; Oracle confirms Q2 FY27 results for 14 Dec after the close",
      d="Third-party analyst opinion, not an input. Management guidance (Oracle analyst day, via Citi): upfront cash requirements cut by about half through FY29 (Mgmt). Market context (News): Oracle fell 2.79% to $94.80 on 7 Dec, a 52-week low, after the Semafor report on New Mexico (Project Jupiter) loan sales; earlier HSBC sale of ~$300m at mid-80s (Bloomberg, via TIKR). The date is now confirmed by Oracle's own 7 Dec release. Inputs unchanged pending the 10-Q.", src=["yfCitiOrcl","orclDatePr","tikrOrclJupiter"]),
 dict(date="2026-12-08", co="Neoclouds", tag="News", h="Premarket rebound fades: CoreWeave closes -0.8% at $44.87 (after +5.3% premarket), Nebius -1.25% at ~$92.54, IREN +0.6% at $13.35; William Blair and Citizens JMP keep Buy on CoreWeave after the funding package (third-party opinions)",
      d="IFR: Jane Street was the sole investor; the 50m $95 warrants could bring up to a further $4.75bn if exercised (50m x $95; Calc matches IFR); JPMorgan was lead-left bookrunner. Citizens JMP: equity preferable to ~18% debt (Opinion). Fed decision due 9 Dec US (~03:00 SGT 10 Dec). CoreWeave equity close expected 9 Dec US - not yet confirmed. News; inputs unchanged.", src=["tipCrwvDec8","ifrCrwvJs","stkCrwvHist","stooqNbis","yfIrenHist"]),
 dict(date="2026-12-08", co="Nscale", tag="News", h="Nscale signs a five-year physical power-supply agreement with NTE Energi for its Narvik (Bjerkvik) data centre (NRK, 7 Dec); Opinion: Bloomberg Intelligence halves its estimate of Nscale's investment through 2030 ('nearly every condition for growth has weakened')",
      d="Power contract terms not disclosed (News). The Bloomberg Intelligence cut is a third-party opinion, part of its 7 Dec ~40% neocloud capex forecast cut; not an input. No Nscale S-1 amendment on EDGAR. IPO still expected Q1 2027 (Bloomberg, 3 Dec).", src=["nrkNscl","finNsclBi","bbgNsclIpo"]),
 dict(date="2026-12-08", co="APLD / GLXY / ORCL / WULF", tag="Reported", h="Filings (9 Dec 08:40 SGT EDGAR check): Applied Digital 8-K Item 8.01 (notes priced, above); Galaxy CEO Novogratz second Form 4 purchase - 406,087 shares at ~$9.89 (8 Dec), indirect holding 1.87m; Oracle CAO RSU tax-withholding Form 4; TeraWulf CAO Form 4 (Oct RSU vesting) - not material",
      d="No new 10-Q/10-K/20-F/6-K for any registrant; Nvidia Q3 FY27 10-Q still not filed (due 9 Dec US); no CoreWeave 8-K for the equity close or DDTL 4.5; no TeraWulf offering document; no Nscale S-1 amendment; no WhiteFiber NC-1 funding 8-K. Inputs unchanged.", src=["filingsDec8","apld8kPrice"]),
 dict(date="2026-12-07", co="CRWV", tag="Reported", h="CoreWeave prices a $3.0bn equity offering (424B2, S-3ASR): 7.0m Class A shares plus 43.0m pre-funded warrants at $60.00 (25% above the 4 Dec close of $47.94), each with a detachable five-year warrant - 50.0m warrants at a $95.00 strike; net proceeds ~$2,960.4m for general corporate purposes; Jane Street is the buyer (Mgmt); expected to close 9 Dec",
      d="Prospectus: 464.1m Class A shares outstanding at 30 Sep (excl. 90.3m Class B); 471.1m after the offering, 564.1m if all 93.0m warrants are exercised (Reported); 13.1m shares were also sold under the ATM after 30 Sep (Reported; ~$650m of proceeds in Q4 per management). 60-day lock-up on the company and insiders with a carve-out for a private placement to OpenAI, Inc. (no size or price given). Prospectus Recent Developments: the ~$4.3bn DDTL 4.5 facility is still 'in the process of entering into', to be fully funded at closing with part paid to CoreWeave and the rest in escrow - i.e. not yet closed (filing wins; IFR's $4.347bn is consistent with 'approximately $4.3bn'). Mgmt (7 Dec release): with the ~$650m ATM, a >$1.5bn new-customer prepayment still to come and the $9bn announced at Q3, prepayments and deposits total >$10.5bn over three months; parent-level capital for the existing backlog through 2027 is now 'satisfied', later raises opportunistic. Equity not counted until closed (9 Dec); the >$1.5bn prepayment is not counted. Scores unchanged.", src=["crwv424b","crwvPricePr","crwvFinPr","stkCrwvJs"]),
 dict(date="2026-12-07", co="APLD", tag="Reported", h="Applied Digital 8-K (Items 7.01/8.01): subsidiary APLD ComputeCo 4 LLC proposes $1.49bn of 144A senior secured notes due 2031 to fund a 150 MW (critical IT) building at Delta Forge 1 (Boyce, Louisiana; leased to a Meta subsidiary), repay the 20 Nov 2026 bridge, fund a debt-service reserve and pay costs; Applied Digital gives a completion guarantee",
      d="Not priced; coupon and terms not disclosed - Goldman Sachs leads per Bloomberg (News). An investor-deck model for AEX-01 Phase 1 (Mgmt, all figures estimates) assumes an 8.25% illustrative coupon, commencement 1 Jun 2027, total rent $3,725m and NOI $3,348m over 2026-42, DSCR 1.00x in 2027 and 1.15x in 2028, and $1,489m of mandatory amortisation through 2042. Proceeds would repay the $300m Delta Forge 1 bridge (the 8-K dates the bridge agreement 20 Nov; the 23 Nov date used elsewhere is the press-release date). Not counted until priced and closed; the earlier Q1 2027 project-finance target for Delta Forge 1 is brought forward.", src=["apld8kNotes","apldPrNotes","bbgJunkDec7"]),
 dict(date="2026-12-07", co="WULF", tag="News", h="Bloomberg: TeraWulf plans to sell about $5.25bn of notes for the Anthropic-leased Hawesville, Kentucky data centre as soon as this week (Morgan Stanley); details not final - still not launched or filed",
      d="Up from the FT's ~$5bn (3 Dec; same deal, size not final). The Alphabet/Google backstop of ~$19bn of Anthropic lease commitments underpins the structure (TeraWulf's earlier $3.2bn 2025 bond also relied on a Google backstop). Bloomberg frames the two deals as data-centre developers' return to the junk-bond market; the coupon and tenor are not yet known. No TeraWulf 8-K, 424B or offering notice on EDGAR (checked 8 Dec SGT) - not counted.", src=["bbgJunkDec7","rtWulfBond","ntWulfBond"]),
 dict(date="2026-12-07", co="Neoclouds", tag="Opinion", h="Opinion: Bloomberg Intelligence (analysts Singh, Kasibhotla) cuts its 2027-30 neocloud and data-centre-developer capex forecast ~40% to $754.8bn from $1.27tn, citing funding costs, permitting and construction delays; neocloud stocks fall - CoreWeave -5.65% to $45.23, IREN -8.4%, Nebius -7.8%, TeraWulf -3.9%",
      d="Third-party analyst opinion, not an input. Bloomberg Intelligence expects spend growth to slow from ~40% in 2027 to high single digits in 2028 and says 'nearly every enabling condition has since weakened'. Market moves (MarketWatch, 7 Dec US close): CoreWeave's fall also reflects the $3bn equity sale and dilution concerns. Read-across: Nebius could need ~$11bn from other sources for 2027 and IREN ~$6bn (company/analyst figures, Mgmt/News).", src=["yfBiCut","mwNeoDec7","yfBbgSlide"]),
 dict(date="2026-12-07", co="Oracle", tag="News", h="Semafor: more than 20 banks that funded an $18bn loan for Oracle's New Mexico (Project Jupiter) data centre are feeling out buyers for slices after a sale restriction lapsed; Oracle told investors in September that permitting issues could delay lease payments; Oracle's 5-year CDS and bond yields hit records on 4 Dec (Reuters)",
      d="Oracle's 10-Q shows $288bn of uncommenced lease commitments at 31 Aug (Reported, already in the dashboard). Semafor also says markets are uneasy about whether Nvidia's delayed 10-Q will change how its lease guarantees, customer financing and investments are reported. News; no Oracle filing. Oracle Q2 FY27 results are due 14 Dec. Inputs and score unchanged.", src=["semJupiter","rtOrclCds"]),
 dict(date="2026-12-07", co="GLXY", tag="Mgmt", h="Galaxy (Goldman Sachs conference, 7 Dec; third-party summary of the transcript): Helios I Phase One is delivered and paying rent from CoreWeave; Helios II is >50% built and fully financed (2026 equity plus high-yield bonds); Helios III debt targeted late Q1 / early Q2 2027, no new financing needed until H1 2027",
      d="Mgmt remarks via an Investing.com AI-assisted transcript summary - not a filing. Texas backlog >5.5 GW; Galaxy calls today's debt market 'the most expensive' in the speaker's career; Helios III and Batch Zero timing depends on power and permitting. The 10-Q figures (133 MW delivered / 526 MW contracted; Helios II 9.875% 2031 notes) are unchanged and filing-based. Helios III financing adds a Q1/Q2 2027 line to Coming up; not counted.", src=["invGlxyGs","glxyQ"]),
 dict(date="2026-12-07", co="SPCX", tag="Reported", h="SpaceX 8-K (Item 8.01): the board special committee has discontinued its evaluation of a potential combination with Tesla after the parties could not agree on price and other terms; committee dissolved, SpaceX to continue stand-alone",
      d="Tesla filed a matching 8-K the same day (AP: talks ended over valuation). No credit impact on the Apollo master equipment lease disclosed; no change to inputs (lease still shown only in the lease-adjusted view, never added to headline debt). SpaceX score unchanged.", src=["spcx8kTesla","apTeslaSpcx"]),
 dict(date="2026-12-07", co="NVDA / GLXY", tag="Reported", h="Filings: Nvidia Q3 FY27 10-Q still not filed as of the 8 Dec 08:40 SGT EDGAR check (due by Wed 9 Dec US under the NT 10-Q); Nvidia director John Dabiri Form 144 (439 shares, ~$57k); Galaxy CEO Novogratz Form 4 buy (202,000 shares at ~$9.92, 7 Dec) and FMR Schedule 13G/A (1.7%)",
      d="No new 10-Q/10-K/20-F/6-K or other 8-K financing item for the other registrants beyond the CoreWeave 424B2/S-3ASR and Applied Digital and SpaceX 8-Ks above; no CoreWeave DDTL 4.5 8-K and no TeraWulf offering document yet; no Nscale S-1 amendment. Form 144, Form 4 and 13G/A not material to credit; inputs unchanged.", src=["filingsDec7"]),
 dict(date="2026-12-05", co="CRWV", tag="Mgmt", h="CoreWeave CFO Agrawal (X post via the company account) confirms the ~$4.3bn Meta-backed delayed-draw term loan priced at SOFR+300bp - its eighth DDTL, rated investment grade at the facility level; agency detail: Fitch A-(EXP) and Morningstar DBRS (P) A (low), both 1 Dec",
      d="DBRS: borrower CoreWeave Financing DDTL IV-V, LLC (bankruptcy-remote SPV) funds Nvidia GPUs (bought via Dell) for the Dalton 4, Georgia site under Meta Order Form 5; single draw into escrow at close, released as three GPU tranches are installed (Nov 2026 - Apr 2027); sized to a 1.20x DSCR, amortises over ~5 years with no refinancing risk, 95% hedged after the draw period; Data Hall 1 ready-for-service ~one month late (agency, News). The CFO did not say the loan had closed or funded. Facility ratings do not change CoreWeave's corporate agency score. Still no 8-K on EDGAR (checked 7 Dec SGT), so not counted; pro-forma text updated.", src=["invCrwvCfo","dbrsCrwvTlb","fitchCrwvTlb","ifrCrwvTlb"]),
 dict(date="2026-12-05", co="SpaceX", tag="Mgmt", h="Musk: SpaceX 'desperately' wants to rent GB300 compute that is online now for Grok inference so unrented Colossus 2 can go to training; rental prices rising for large, well-networked GPU blocks, falling for blocks below ~5,000 GPUs",
      d="X posts 5 Dec, replying to SemiAnalysis, which said B300/GB300 rental contract prices eased ~10% month on month in November - for many contracts the first monthly easing it had seen (third-party data). On 6 Dec Musk said Colossus 2 (Epoch AI: ~1,246 MW, the largest AI site it tracks) will be '~double that number within ~30 days' - a forecast, unverified; Epoch projects 1,776 MW in Q1 2027. Read-across: pricing support for neoclouds with large contiguous GB300 clusters (CoreWeave, Nebius); weaker for small-block sellers. No price, term or amount given; inputs unchanged.", src=["scdSpcxRent"]),
 dict(date="2026-12-06", co="Nscale", tag="News", h="Telegraph: Macquarie could demand early repayment of an Iceland-linked Nscale facility of up to $332m if US rules stop Nscale renting Nvidia chips to ByteDance; a $105m Norway facility is understood to be fully repaid",
      d="Per the report: the Iceland facility (agreed Jul 2026) is active and partly repaid - $332m is the facility size, not the balance; a replacement customer would need the bank's approval; ByteDance was almost 75% of Nscale's 2025 revenue. Existing China-HQ remote access needs a BIS licence by ~17 Feb 2027 (90-day route). Adds to the FT's ~$3bn Tencent/ByteDance leases (1 Dec) and the IPO slipping to 2027. Not in the S-1 as a covenant figure; inputs unchanged.", src=["telNscale","neoNscale","bisRemote"]),
 dict(date="2026-12-06", co="Nvidia", tag="News", h="US Attorney General Blanche: no evidence so far that Nvidia or Huang committed a crime, but federal export-control investigations into possible diversion of Nvidia servers to China continue; Nvidia is cooperating",
      d="Comments on CBS 'Face the Nation' and ABC 'This Week' (6 Dec): Nvidia 'up to this point today is a good corporate citizen'; DOJ has 'multiple investigations' into companies that may be violating export laws. Lowers near-term criminal-charge tail risk but does not resolve the board probe, the material weaknesses or S&P's AA CreditWatch negative. Nvidia still expects to file its Q3 FY27 10-Q by Wednesday 9 Dec (Motley Fool/CNBC); not filed as of this run. Inputs unchanged.", src=["cnbcBlanche","foolNvda10q","nvdaNt","spNvda"]),
 dict(date="2026-12-04", co="Nvidia", tag="Reported", h="Nvidia files an NT 10-Q: Q3 FY27 10-Q late for the first time since 2006; material weaknesses in internal control over financial reporting ('tone at the top'; undisclosed relationships); FY26 10-K ICFR conclusion and PwC's ICFR opinion no longer to be relied upon",
      d="Form 12b-25 (accepted 16:45 ET 4 Dec): the board's independent investigation (opened 8 Nov) of Huang's relationship with a former Megaspeed executive now also covers his relationships with employees, former EVP Ajay Puri's relationship with a former Super Micro sales leader, and possible export-control violations. Disclosure-controls conclusions in the Q1 and Q2 FY27 10-Qs are also withdrawn; Nvidia is re-evaluating certain controlled-product shipments in Taiwan and its disclosures after the Congressional hearings. The weaknesses 'did not result in a misstatement' of past financial statements (Reported). Nvidia intends to file within the five-day extension (by 9 Dec; CNBC: 'by Wednesday'). Shares -7.8% on 4 Dec (CNBC). Adds to S&P's AA CreditWatch negative (resolution by ~23 Feb). No change to the $32bn neocloud commitments disclosed so far; supplier-support inputs unchanged pending the 10-Q.", src=["nvdaNt","cnbcNvdaNt","axiosNvdaNt","spNvda"]),
 dict(date="2026-12-04", co="SpaceX", tag="Reported", h="SpaceX 8-K (Item 2.03): definitive Master Equipment Lease signed 1 Dec with an Apollo-managed lessor - up to ~$51.3bn of GPU pods and equipment, ~8.28% weighted-average rate, ~5-year schedules; financed portion of rent ~$43.6bn",
      d="Rent is quarterly: one-nineteenth of each tranche's financed cost plus interest; SpaceX pays an initial rent of 15% before each tranche is acquired (~$7.7bn if all $51.3bn is taken) and can buy the equipment for nominal consideration at lease end; early termination needs a make-whole (Reported). Supersedes the ~$40bn aggregate principal in the 26 Oct commitment 8-K (filing beats the ~$44bn Saturn press figure). Uncommenced-lease figure updated to the $43.6bn financed portion (shown only, never added); score unchanged.", src=["spcx8kMel","spcx8kLease"]),
 dict(date="2026-12-03", co="CRWV", tag="News", h="IFR: CoreWeave raises $4.347bn on its Meta-backed six-year delayed-draw TLB at S+300 / OID 98.75 - 75bp wider than the S+225 floating tranche of its near-identical $8.5bn March DDTL; CoreWeave has now signed eight DDTLs totalling just over $34bn (person close to the deal)",
      d="Proceeds fund almost 60,000 GPUs at Dalton, Georgia under the six-year Meta MSA; the loan was sold to the institutional TLB market to widen the lender base (prior deal went mainly to banks and Blackstone) and is fully funded into escrow. IFR also quotes investor concern that pledging ever more GPUs and contracts leaves unsecured bondholders with fewer claims (third-party views). Digitimes (4 Dec) put the loan at $3.45bn - conflicts with IFR/Bloomberg ($4.3-4.35bn), treated as an error. Still no 8-K at this run (EDGAR checked 5 Dec SGT), so not counted in liquidity; pro-forma text updated.", src=["ifrCrwvTlb","dtCrwvTlb","bbgCrwvFlex"]),
 dict(date="2026-12-03", co="WULF", tag="News", h="FT: TeraWulf plans a ~$5bn high-yield bond (Morgan Stanley) to launch within days, plus ~$1bn of TeraWulf equity, to build three buildings and power infrastructure for Anthropic's 401 MW, ~$19bn 20-year leases at Hawesville, Kentucky",
      d="Structured around Anthropic reaching an investment-grade rating; Google backstops Anthropic's rent until it has held IG for three months but only once the final hall is operating (first late 2027, rest by mid-2028); fixed delivery dates and a cost cap from contractor Fluor. CFO Fleury: 'the first bond coming to market with this new structure'; too early for pricing; the first project bond yielded ~7% (Mgmt via FT). Not launched, priced or filed - not counted; pro-forma watch text added. Shares -13.4% to $11.17 at midday 4 Dec (StreetInsider).", src=["rtWulfBond","ntWulfBond","siWulfBond"]),
 dict(date="2026-12-04", co="Neoclouds", tag="News", h="WSJ: OpenAI ended November at ~$50bn annualised revenue, ~20% below its internal Q4 target and flat since September; neoclouds slide - CoreWeave -12.2%, Nebius -11.5%, IREN -11.2%, Nvidia -7.8% (CNBC)",
      d="OpenAI says enterprise run-rate doubled in Q3 and advertising is scaling (company statement). The WSJ puts OpenAI's compute commitments at ~$750bn through 2030. Counterparty read-across: CoreWeave's OpenAI contracts total up to ~$22.4bn (~one-sixth of its $132.5bn backlog) and Oracle's RPO includes ~$300bn of OpenAI (News). Equity signal only; credit inputs unchanged.", src=["cnbcOaiWsj","tipNeoDec4","aaOaiDec4"]),
 dict(date="2026-12-04", co="HUT / WULF / WYFI", tag="Opinion", h="Opinion: B. Riley Securities (4 Dec, after its Convergence conference) prefers Hut 8 and TeraWulf for their lower cost of capital; investors 'increasingly focused on downside risk'",
      d="Third-party sell-side view, not an input. The note reports Hut 8 does not expect to issue equity for its $7.2bn lease (parent liquidity or project cash flows; consistent with the 1 Dec 8-K, Mgmt), expects TeraWulf to close Kentucky project financing by year-end, and says WhiteFiber is in advanced talks on ~105 MW for 2027 and will replace the NC-1 bridge with the five-year term loan. B. Riley discloses banking fees from WhiteFiber. Hut 8 backlog gap still unexplained; inputs unchanged.", src=["bsBriley"]),
 dict(date="2026-12-04", co="NVDA / SPCX", tag="Reported", h="Filings: Nvidia NT 10-Q (see above); SpaceX 8-K Item 2.03 on the definitive Apollo master equipment lease; Nvidia director Tench Coxe Form 4 (gift of 500,000 shares by trust, 2 Dec, under a 10b5-1 plan)",
      d="No new 10-Q/10-K/20-F/6-K, 8-K financing item or 424B for any other registrant on 4 Dec US; no CoreWeave TLB 8-K yet; no TeraWulf bond 8-K/offering notice yet; no Nscale S-1 amendment. Gift Form 4 not material; inputs unchanged except the SpaceX uncommenced-lease figure.", src=["filingsDec4"]),
 dict(date="2026-12-03", co="CRWV", tag="News", h="Bloomberg: CoreWeave tightens its $4.3bn Meta-backed TLB to SOFR+300bp (from S+325) at an OID of 98.75 (midpoint) as orders top $10bn; all-in yield under half the 15.2% on its 2032 notes",
      d="Reverse flex after books closed early (noon ET 3 Dec); Morgan Stanley and MUFG led. Borrower is the ring-fenced CoreWeave Financing DDTL IV-V LLC; proceeds go to escrow for Nvidia GPUs at the Dalton, Georgia site (Core Scientific partnership) serving Meta. Bloomberg puts CoreWeave's net debt at ~$42.7bn (News; dashboard keeps the 10-Q figure). Still no signing/funding confirmation or 8-K at this run (EDGAR checked 4 Dec SGT), so not counted in liquidity; pro-forma watch text updated. Market-cost input (15.64%, 19 Nov tracker) unchanged.", src=["bbgCrwvFlex","pbCrwvTlb","qzCrwvTlb"]),
 dict(date="2026-12-03", co="Nvidia", tag="News", h="Huang's ~3.5-hour public Senate Banking hearing is hostile from both parties: he concedes computers containing Nvidia chips are being smuggled into China through supply-chain 'leakages' but says Nvidia has not knowingly sold to diverters",
      d="Prepared statement: new Chief Compliance Officer and VP of Global Intelligence roles, a board National Security and Export Control Oversight Committee, 'Fleet Intelligence' chip-location technology, and the Chief Security Officer now reporting to him (Mgmt). Senators also pressed on his affairs and Nvidia's lack of a succession plan; lawmakers of both parties plan to widen the inquiry; Commerce Secretary Lutnick is due before the same committee on 17 Dec (subpoena authorised). Trump told the NYT he could 'very easily change my mind' on Huang's standing. Governance risk feeds S&P's Nvidia AA CreditWatch negative (resolution by ~23 Feb); no supplier-support change for neoclouds; inputs unchanged.", src=["cnbcHuangRecap","senHuangStmt","rtHuangSen","spNvda"]),
 dict(date="2026-12-03", co="Nscale", tag="News", h="Bloomberg: Nscale pushes its IPO into 2027 (March the likeliest window); it needs at least $30bn of debt and equity to finish the Monarch campus in West Virginia for Anthropic's six-year, $44.6bn contract",
      d="Per the IPO filings cited by Bloomberg, Anthropic can terminate if Nscale fails to secure financing or deliver on schedule. Investors reportedly indicated a $16-19bn valuation vs the >$30bn hoped for; Nscale has said it needs more funding in 2027 and slowed hiring until the IPO. The $3.36bn September convertible notes (incl. $1bn from Nvidia) convert only on IPO completion. Raises financing and counterparty risk for Nscale and for WhiteFiber (Nscale is the sole NC-1 tenant). Coming up updated; inputs unchanged (Nscale unscored).", src=["bbgNsclIpo","invNsclIpo","nsclS1"]),
 dict(date="2026-12-03", co="Neoclouds", tag="News", h="Neocloud rally extends: closes Nebius +12.3% ($114.85), CoreWeave +4.8% ($54.62), Cipher +5.0%, Applied Digital +3.1% ($16.17), IREN +0.3% ($16.30), TeraWulf -1.2%; five-day gains of ~27-35% across the group",
      d="Drivers cited: the oversubscribed CoreWeave loan, SemiAnalysis founder Dylan Patel saying CoreWeave and Nebius have 'struck gold' (third-party opinion; he discloses a Fluidstack investment) and Rosenblatt reaffirming Buy ratings. Oracle -0.4% intraday. Equity signal only; credit inputs unchanged.", src=["csNeoDec3","invCrwvDec3","ws247Dec3"]),
 dict(date="2026-12-02", co="Financing market", tag="News", h="Bloomberg: ST Telemedia Global Data Centres' S$3.1bn three-year syndicated loan (SORA+165bp, no maintenance covenants) slips - bank commitment deadline moved from 4 Dec to 18 Dec and could slip further",
      d="Banks need more time for internal credit approval and have asked for customer information, which STT GDC has not provided; lenders are reviewing data-centre clients after the US remote-access chip rule. Not in the coverage set (Singapore; KKR/Singtel-owned) but a read-across on bank appetite for Asia-sited AI data-centre risk, alongside earlier stalled Asia DC loans. Inputs unchanged.", src=["zbSttGdc","bisRemote"]),
 dict(date="2026-12-03", co="NVDA / NBIS / CRWV / GLXY", tag="Reported", h="Filings: Huang files a Form 3 on his re-appointment as Nvidia President and CEO (22 Nov); Nebius CFO RSU tax sale and director Boynton 10b5-1 sale (8,306 shares at $100); CoreWeave CFO Agrawal 10b5-1 sales (5,221 shares, 1 Dec); Galaxy RSU tax withholding",
      d="Huang's Form 3 lists ~69.8m shares held directly plus trust/LLC holdings and corrects earlier Forms 4 on the sole members of four TARG LLCs. No new 10-Q/10-K/20-F/6-K, 8-K financing item or 424B for any registrant; no CoreWeave TLB 8-K yet; Nvidia's Q3 FY27 10-Q still not filed at this run (due 4 Dec US; 9 Dec if an NT 10-Q is filed). None material to credit; inputs unchanged.", src=["filingsDec3"]),
 dict(date="2026-12-02", co="CRWV", tag="News", h="Bloomberg: CoreWeave's $4.3bn Meta-backed TLB draws more than $8bn of orders (~2x covered); books now close at noon ET on 3 Dec, five hours early; Moody's rates the loan Baa1; expected yield ~7.6% vs ~15.7% on CoreWeave's 2032 notes",
      d="Borrower is the ring-fenced CoreWeave Financing DDTL IV-V LLC; proceeds sit in escrow for Nvidia GPUs at the Dalton, Georgia site serving Meta. The $1.25bn 2032 notes traded as low as 71.75 last week (Bloomberg). Final pricing, signing and any 8-K were still pending at this run (books close ~01:00 SGT 4 Dec). Not signed or funded, so not counted in liquidity; pro-forma watch text updated. Market-cost input (15.64%, 19 Nov tracker) unchanged.", src=["qzCrwvTlb","invCrwvTlb","pbCrwvTlb"]),
 dict(date="2026-12-02", co="NBIS", tag="Mgmt", h="Nebius (UBS conference) details 2027 funding: capex $40-45bn ($10bn for post-2027 foundations), customer prepayments $17-20bn ('a baseline, not a ceiling') plus $10-15bn of investment-grade asset-backed financing on the Microsoft and Meta deals = ~75-85% coverage",
      d="Management: cash cost of debt in the mid-single digits incl. converts; 1 GW to be added in 2027, ~50% on first-party sites (Missouri ahead of schedule, Alabama, Finland, Pennsylvania); the Nvidia relationship is 'operational and technological, not financial' - no guarantees, backstop or revenue share beyond the $2bn March investment; ClickHouse, Avride, TripleTen and Toloka stakes excluded from coverage. Consistent with the Q3 call (already shown as Mgmt); the ~15-25% residual still needs external capital. Inputs unchanged.", src=["ubsNbis"]),
 dict(date="2026-12-02", co="Nvidia", tag="News", h="Ahead of Huang's public Senate Banking testimony (3 Dec, 10am ET / 11pm SGT), lawmakers say he acknowledged in the House interview that chip diversion to China exists (not via Megaspeed); chief legal officer Teter's closed-door session 'contradicted' Huang in places (Rep. Mast)",
      d="Huang denied knowledge of diversion through Megaspeed and said Nvidia complied with export controls; DOJ treats Nvidia as a witness, not a suspect (BBC). Commerce Secretary Lutnick faces a transcribed interview later in December. Governance risk feeds S&P's Nvidia CreditWatch (resolution by ~23 Feb); hearing outcome not yet known at this run.", src=["bbcHuang","pbsHuang","senBankHuang"]),
 dict(date="2026-12-02", co="Neoclouds", tag="News", h="Neoclouds dip pre-market on Kress' 'selective' remark, then recover: CoreWeave +2.7% to $52.41 in morning trade after opening at its $49.01 low; Applied Digital closes $15.69 (+2.6%)",
      d="TipRanks ties the early fall to Nvidia's stricter neocloud standards (site, timing, capital, offtake); StreetInsider credits the oversubscribed CoreWeave loan for the recovery. Equity signal only; inputs unchanged.", src=["tipNeoDec2","siCrwvDec2"]),
 dict(date="2026-12-02", co="WYFI / NBIS / CIFR / CORZ", tag="Reported", h="Filings: WhiteFiber 8-K - all five directors re-elected and auditor ratified at the 1 Dec AGM; Jane Street reports 5.8% of Nebius (13G); Bitfury's V3 Holding delivers 1,805,000 Cipher shares to settle the last prepaid-forward tranche; Core Scientific officer 10b5-1 sale",
      d="Cipher: settlement price $6.24 vs the $21.4881 floor, so the full tranche was delivered (V3 received $100m upfront in Nov 2025 for up to 5.415m shares); Bitfury-linked holders still own ~49.2m shares. Core Scientific: Todd DuChene sold 10,000 shares at ~$12.13 (30 Nov). None is material to credit; inputs unchanged.", src=["filingsDec2","cifr4V3"]),]
earlier = [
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
 dict(date="2026-11-25", h="Sell-off resumes (IREN -11.7% to a 52-week low); Galaxy CEO and CFO buy shares; BEA second estimate lifts Q3 nominal GDP to $33,056.2bn (scale denominator)", src=["rtAiSlide","glxy4Buy","beaQ3"]),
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
 dict(when="Imminent (date n/a)", what="CoreWeave Meta-backed DDTL 4.5 closing/funding into escrow and any 8-K (priced 3 Dec: $4.347bn at S+300, OID 98.75, orders >$10bn per IFR/Bloomberg; CFO confirmed pricing 5 Dec; 7 Dec prospectus: up to ~$4.3bn, still entering definitive documents; Moody's Baa1, Fitch A-(EXP), DBRS (P) A (low))", kind="Financing", src=["crwv424b","ifrCrwvTlb","invCrwvCfo","bbgCrwvFlex","pbCrwvTlb","fitchCrwvTlb","dbrsCrwvTlb"]),
  dict(when="9 Dec 2026 US (no closing 8-K as of 9 Dec 08:40 SGT)", what="CoreWeave $3.0bn equity offering (Jane Street; 50m shares/pre-funded warrants at $60 plus 50m $95 warrants) expected to close; 60-day lock-up to ~5 Feb 2027 (Calc), with a carve-out for an OpenAI private placement", kind="Financing", src=["crwv424b","crwvPricePr"]),
 dict(when="As soon as this week (Bloomberg, 7 Dec; not launched as of 9 Dec SGT)", what="TeraWulf ~$5.25bn high-yield note sale for the Kentucky (Anthropic, 401 MW) campus (FT, 3 Dec: ~$5bn), alongside ~$1bn equity; B. Riley expects project financing to close by year-end", kind="Financing", src=["bbgJunkDec7","rtWulfBond","ntWulfBond","bsBriley"]),
 dict(when="~11 Dec 2026 (expected close)", what="Applied Digital / APLD ComputeCo 4 $1.49bn 8.500% senior secured notes due 2031 (priced 8 Dec at 95.607%) - closing; repays the Delta Forge 1 bridge", kind="Financing", src=["apld8kPrice","apldPrPrice","apld8kNotes"]),
 dict(when="18 Dec 2026", what="STT GDC S$3.1bn syndicated loan - bank commitment deadline (moved from 4 Dec; banks asking for customer data; could slip again)", kind="Financing", src=["zbSttGdc"]),
 dict(when="17 Dec 2026", what="Commerce Secretary Lutnick before Senate Banking on export controls (subpoena authorised); follows Huang's 3 Dec hearing - Nvidia governance / S&P CreditWatch read-across", kind="Nvidia / policy", src=["cnbcHuangRecap","spNvda"]),
 dict(when="Rest of 2026", what="CoreWeave principal due: $2.4bn", kind="Maturity", src=["crwvQ"]),
 dict(when="Rest of 2026", what="Galaxy 2026 exchangeable notes (~$0.45bn) mature", kind="Maturity", src=["glxyQ"]),
 dict(when="By ~9 Dec 2026 (no funding 8-K as of 9 Dec SGT; two 30-day extensions allowed)", what="WhiteFiber NC-1 $200m initial term-loan funding window (30 days from 9 Nov close; two 30-day extensions allowed)", kind="Deal closing", src=["wyfi8k"]),
 dict(when="9 Dec 2026 US (~03:00 SGT 10 Dec)", what="FOMC decision (Waller floated +50bp)", kind="Macro", src=["fomc","cnbcWaller"]),
 dict(when="11 Dec 2026 (after US close); effective 21 Dec", what="Nasdaq-100 annual reconstitution: IBD (28 Nov) projects CoreWeave and Nebius to be removed on 27 Nov closing ranks (equity-funding read-across)", kind="Market", src=["infNdx"]),
 dict(when="10 & 17 Dec 2026", what="Hut 8 Beacon Point: ERCOT audit results (10 Dec) and unconditional base-load classification (17 Dec); gates Phase 2 project financing. ERCOT expects nine loads (~5 GW) to pass the 10 Dec audit (projects not named); Cipher expects an ERCOT update on its 1 GW Colchis site the same day (Mgmt)", kind="Financing", src=["bsHut","bsErcot","bsErcotNames","quartrCifr"]),
 dict(when="14 Dec 2026 (after US close; confirmed by Oracle 7 Dec)", what="Oracle Q2 FY27 results (quarter to 30 Nov): New Mexico timing, net cash capex vs the FY cap, RPO and lease commitments", kind="Earnings", src=["orclDatePr","bcOrcl"]),
 dict(when="By 9 Dec 2026 US (NT 10-Q filed 4 Dec; not filed as of 9 Dec 08:40 SGT; Semafor: finance team aims for Wednesday, some directors would rather take longer; a miss brings a Nasdaq deficiency notice)", what="Nvidia Q3 FY27 10-Q: material-weakness disclosure, Taiwan shipment review, detail on the $32bn neocloud commitments and the new $9.5bn power-and-systems guarantee", kind="Filing", src=["nvdaNt","cnbcNvdaNt","cnbcNvda","sotNvdaQ","semNvda10q","foolNvda10q"]),
 dict(when="Coming weeks", what="OpenAI round's remaining up to ~$9bn", kind="Funding", src=["bbgOai"]),
 dict(when="Q1 2027 (March likeliest; Bloomberg 3 Dec)", what="Nscale IPO, pushed from 2026; needs at least $30bn for the Anthropic Monarch campus; $3.36bn convertible notes convert on IPO; investors indicated $16-19bn valuation", kind="Deal closing", src=["bbgNsclIpo","invNsclIpo","nsclS1"]),
 dict(when="Q4 2026", what="Cipher Barber Lake first delivery; TeraWulf CB-4; Applied Digital Polaris Forge 2 initial ops; Lambda $4bn round", kind="Delivery / funding", src=["cifrQ","wulfDeck","apldQ","tcLambda"]),
 dict(when="23 Dec 2026", what="BEA third estimate of Q3 GDP (denominator for the scale score)", kind="Macro", src=["beaQ3","fredQ3"]),
 dict(when="~11 Jan 2027 (45 days from 27 Nov notice)", what="American Bitcoin to vacate ~200 MW of Hut 8 hosting sites for the new frontier-AI lease; $25.0m removal payment then up to ~$410.7m of monthly payments over 36 months start (Hut 8 8-K)", kind="Obligation", src=["hut8kLease"]),
 dict(when="14 Jan 2027", what="Hut 8 derivative-suit settlement hearing (S.D. Fla.; governance reforms + $500k fee) - not credit-material", kind="Legal", src=["hut8kDeriv"]),
 dict(when="~17 Feb 2027 (90 days from 19 Nov; Calc)", what="Licence deadline for data centres already serving China-HQ customers under the remote-access rule - Nscale's ~$3bn Tencent/ByteDance leases (FT, 1 Dec)", kind="Policy / licence", src=["bisRemote","ftNsclChina"]),
 dict(when="19 Jan 2027", what="Comment deadline on the US remote-access chip rule (already in effect since 19 Nov)", kind="Policy", src=["bisRemote"]),
 dict(when="By ~23 Feb 2027 (90 days)", what="S&P resolves Nvidia's AA CreditWatch negative (one-notch cut to AA- if governance deficiencies remain)", kind="Rating", src=["spNvda"]),
 dict(when="21 Feb / 22 May / 20 Aug 2027", what="Core Scientific bridge margin step-ups (+25bp / +50bp / +50bp to SOFR+475bp); delayed-syndication fees from ~23 Feb", kind="Financing cost", src=["corz8kBridge"]),
 dict(when="Early 2027 (Mgmt)", what="Core Scientific project bonds, expected to take out the $925m drawn bridge", kind="Financing", src=["corzPrBridge"]),
 dict(when="Late Q1 / early Q2 2027 (Mgmt, 7 Dec)", what="Galaxy Helios Phase III (Helios 5) debt financing; no new financing needed before H1 2027", kind="Financing", src=["invGlxyGs"]),
 dict(when="Q1 2027 (target)", what="Applied Digital project finance for Delta Forge 1 and Polaris Forge 3 (Delta Forge 2 in Q2 2027); takes out the $300m bridge - Delta Forge 1 notes brought forward: $1.49bn 8.500% priced 8 Dec, closing ~11 Dec", kind="Financing", src=["apldLease","apldBridge","apld8kNotes","apld8kPrice"]),
 dict(when="Early Jan 2027 (date n/a)", what="Applied Digital FQ2 FY27 results (quarter to 30 Nov)", kind="Earnings", src=["apldQ"]),
 dict(when="Jan-Feb 2027", what="IREN Microsoft capacity online; >$4bn ARR target", kind="Delivery", src=["irenPr"]),
 dict(when="31 Mar 2027", what="Base Electron PPA: may be terminated if the plant's financial close has not occurred (Applied Digital North Dakota power; related party)", kind="Power / financing", src=["apld8kDeck"]),
 dict(when="H1 2027", what="Saturn GPU lease schedules start (SpaceX)", kind="Delivery", src=["rtSaturn"]),
 dict(when="Q2 2027 (target)", what="Hut 8 completes the self-performed build-out for the 18-year $7.2bn frontier-AI lease (~200 MW); project-level funding not yet announced", kind="Delivery / financing", src=["hutPrLease"]),
 dict(when="Apr 2027", what="Hut 8 FalconX loan ($0.2bn, 7%) matures", kind="Maturity", src=["hutQ"]),
 dict(when="~22 Nov 2027", what="Core Scientific $1.125bn bridge matures (364 days from 23 Nov 2026; $925m drawn)", kind="Maturity", src=["corz8kBridge"]),
 dict(when="2027", what="CoreWeave maturities $11.0bn (largest single-year wall in the set)", kind="Maturity", src=["crwvQ"]),
]

# ---------- AI vs 2008 ----------
GDP07 = 14474.2; GDP26 = 33056.2; MORT07 = 11079.9; SUB07 = 1200.0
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
  dict(k="Nvidia support", v="Neocloud commitments $32bn (down from $36bn), contingent on financing and deployment; total guarantees $118bn incl. $105bn OpenAI Ohio", src=["cnbcNvda","cnbcNvdaQ3"]),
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
 dict(c="Nvidia $118bn total guarantees", st="Confirmed", v="$118bn at 25 Oct 2026 ($105bn Ohio + $9.5bn power/systems + $3.5bn neocloud land/power/shell); no payments made. Up from $108.5bn", src=["cnbcNvdaQ3","ttNvda"]),
 dict(c="Nvidia $32bn neocloud capacity commitments", st="Confirmed", v="$32bn at end-Q3 FY27 (from $36bn), effective only after financing, deployment and acceptance", src=["cnbcNvda","ttNvda"]),
 dict(c="Meta Hyperion / Beignet: $27bn debt on ~$30bn asset, Meta 20%", st="Confirmed", v="$27.3bn A+ notes due 2049; total committed $28.8bn (S&P) / ~$27bn development cost (Meta); Blue Owl funds 80%, Meta 20%; Meta residual value guarantee for 16 years", src=["spHyp","metaHyp","bis140"]),
 dict(c="Oracle $288bn uncommenced leases", st="Confirmed", v="10-Q (31 Aug 2026): $288bn of additional lease commitments, substantially all data centres, commencing Q2 FY27-FY29, 15-19 year terms, off balance sheet", src=["orclQ"]),
 dict(c="Broadcom $63bn SPV", st="Confirmed", v="$63bn SPV (BofA, Citi, Morgan Stanley first lien; Blackstone second lien) buys Broadcom XPU racks to lease to Anthropic; Broadcom residual value support, max ~$43bn (8-K)", src=["avgoPr","avgo8k"]),
 dict(c="Van Nieuwerburgh ~$1.4tn AI DC debt estimate", st="Corrected", v="The NBER paper estimates ~$9.0tn of US AI DC investment 2025-32 (3.2% of GDP a year), not debt. The '$1.4tn of debt issued to date' is an informal tally quoted at a Brookings event, not a paper estimate; not used in the scale score", src=["nber","brook"]),
 dict(c="Lambda ~$20bn Nvidia lease guarantees", st="Unverifiable", v="Only The Information (paywalled) reports it; it does not fit Nvidia's disclosed $118bn guarantee breakdown. Shown as unverified News on Lambda's card; excluded from calculations", src=["infoLambda","ttNvda"]),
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
 dict(g="Systemic", c="Broadcom $63bn SPV; Nvidia $32bn + $105bn+ backstops", st="Confirmed", v="Broadcom 8-K: $63bn SPV, residual support up to ~$43bn. Nvidia: $32bn neocloud commitments; $118bn guarantees incl. up to $105bn for OpenAI Ohio", src=["avgo8k","avgoPr","cnbcNvda","cnbcNvdaQ3","nvda8k"]),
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
 dict(k="Nvidia guarantees", v="$118bn", d="Incl. up to $105bn residual-value guaranties for OpenAI Ohio; plus $32bn contingent neocloud capacity commitments", tag="Reported / News", src=["nvda8k","cnbcNvdaQ3","cnbcNvda"]),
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
 dict(t="Oracle debt after the 10-Q", d="Oracle issued $10bn notes and $10bn of common stock (86.2m shares) in early Nov 2026 (8-K), after the 31 Aug 10-Q. Headline uses 10-Q balances; the pro-forma toggle adds both.", s="Newer filing", src=["orcl8k"]),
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
 dict(t="Oracle capex guide", d="FY27 capex of $90-95bn is from news, not the 10-Q.", s="News-only", src=["handoff"]),
]
gaps = ("Not disclosed: active MW for Nebius, IREN, Oracle, Cipher and Hut 8; Galaxy dollar backlog; Nscale financing costs, maturities, capex and interest; "
        "TeraWulf Google backstop size; Oracle undrawn committed facilities (n/a in the 10-Q extract) and the 24-month ladder beyond the $7.6bn current portion; SpaceX ladder and undrawn lines; costs attributable to Nebius' $325.1m point-in-time revenue; CDS levels for names other than CoreWeave and Oracle; total debt for Lambda, Crusoe, Fluidstack and Together AI; Oracle full maturity ladder after the Nov notes. "
        "Street estimates not collected (management guidance used). Agency ratings come from the earlier research pack (agency/news), not filings - "
        "original links not retained. Several named-contract sizes (CoreWeave-Meta/OpenAI, Nebius-Meta, Oracle-OpenAI) are News from the earlier pack.")

edgar = dict(checked=now.strftime("%d %b %Y %H:%M SGT"),
  result=("EDGAR submissions checked for all 13 SEC registrants. No 10-Q/10-K/20-F/6-K newer than the handoff. Newer filings incorporated: "
          "Oracle 8-K (4 Nov 2026, $10bn notes + $10bn equity), Nebius 6-K (22 Oct, Citi facility), TeraWulf 8-K (23 Oct, revolver), SpaceX 8-K (26 Oct, GPU finance lease), WhiteFiber 10-Q and 8-Ks (3 and 10 Nov 2026), CoreWeave Form 144s (20 Nov 2026). Re-checked 23 Nov 2026: nothing newer than 20 Nov for any registrant (weekend). Re-checked 24 Nov 2026: Nvidia 8-K Item 5.02 (23 Nov, Huang reinstated as CEO) is the only new 8-K; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; Nvidia's Q3 FY27 10-Q still not filed; no Applied Digital 8-K yet for its 23 Nov lease and bridge facility (press releases used, Mgmt). Re-checked 25-26 Nov: Applied Digital 8-K Items 1.01/3.02/7.01 (24 Nov, PEPA raised to $2.5bn) incorporated; CoreWeave Forms 4 (RSU tax withholding). Re-checked 27 Nov 2026 (EDGAR closed 26 Nov for US Thanksgiving): no new 10-Q/10-K/20-F/6-K/8-K/424B for any registrant; IREN AGM results 8-K and Nvidia's Q3 FY27 10-Q still not filed; no new Nscale S-1 amendment since 12 Nov; Galaxy Forms 4 (25 Nov, CEO and CFO open-market purchases) and a Core Scientific director Form 4 (10b5-1 sale) reviewed. Re-checked 28 Nov 2026 (27 Nov US half day): Applied Digital 8-K Items 7.01/9.01 (dated 25 Nov, filed 27 Nov; investor presentation) incorporated as Mgmt; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; IREN AGM results 8-K, CoreWeave DDTL 8-K and Nvidia's Q3 FY27 10-Q still not filed; no new Nscale S-1 amendment; Jane Street Schedule 13G on TeraWulf (5.9% at 20 Nov) and an Applied Digital director Form 144 (93,750 shares, ~$1.17m) reviewed. Re-checked 30 Nov 2026 SGT (weekend): nothing new. Re-checked 1 Dec 2026 SGT (covering 30 Nov US): Core Scientific 8-K Items 1.01/2.03/7.01 (dated 23 Nov, filed 30 Nov; $1.125bn bridge) incorporated as Reported (pro-forma); Applied Digital POSASR (Series G resale shares) and Forms 4 (President purchase, director sale) and a Hut 8 8-K Item 8.01 (derivative settlement) reviewed; Nebius Form 144 (officer, 442 shares) not material; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; IREN AGM results 8-K, any CoreWeave TLB 8-K and Nvidia's Q3 FY27 10-Q still not filed; no new Nscale S-1 amendment. Re-checked 2 Dec 2026 SGT (covering 1 Dec US): IREN 8-K Item 5.07 (final 24 Nov AGM results; overdue item closed) and Hut 8 8-K Items 1.01/8.01 (27 Nov American Bitcoin master buyout; 1 Dec $7.2bn lease release) incorporated as Reported/Mgmt; Applied Digital Form 4 (director purchase), CoreWeave Form 144 (CFO) and Nebius Form 144 (director-linked trust) reviewed, not material; no new 10-Q/10-K/20-F/6-K or 424B for any registrant; no CoreWeave TLB 8-K yet; Nvidia Q3 FY27 10-Q still not filed (due 4 Dec); no new Nscale S-1 amendment or SpaceX filing. Re-checked 3 Dec 2026 SGT (covering 2 Dec US): WhiteFiber 8-K Item 5.07 (1 Dec AGM; all proposals passed), Nebius Schedule 13G (Jane Street 5.8%), Cipher Form 4 (V3 Holding prepaid-forward settlement, 1,805,000 shares) and Core Scientific Form 4 (officer 10b5-1 sale) reviewed, not material; no new 10-Q/10-K/20-F/6-K, 8-K financing item or 424B for any registrant; no CoreWeave TLB 8-K yet (books close 3 Dec); Nvidia Q3 FY27 10-Q still not filed (due 4 Dec); no new Nscale S-1 amendment or SpaceX filing. Re-checked 4 Dec 2026 SGT (covering 3 Dec US): Nvidia Form 3 (Huang, re-appointed CEO), Nebius Forms 4 (CFO RSU tax sale; director 10b5-1 sale), CoreWeave Form 4 (CFO 10b5-1 sales) and Galaxy Forms 4 (RSU tax withholding) reviewed, not material; no new 10-Q/10-K/20-F/6-K, 8-K or 424B for any registrant; no CoreWeave TLB 8-K yet (books closed 3 Dec, flexed to S+300); Nvidia Q3 FY27 10-Q still not filed (due 4 Dec US); no new Nscale S-1 amendment (IPO pushed to 2027 per Bloomberg) or SpaceX filing. Re-checked 5 Dec 2026 SGT (covering 4 Dec US): Nvidia NT 10-Q (material weaknesses in ICFR; FY26 ICFR conclusion no longer relied upon; 10-Q due by 9 Dec); SpaceX 8-K Item 2.03 (definitive Apollo master equipment lease, up to ~$51.3bn, ~8.28%); Nvidia director Form 4 (gift) reviewed, not material; no new 10-Q/10-K/20-F/6-K, 8-K financing item or 424B for any other registrant; no CoreWeave TLB 8-K yet; no TeraWulf bond filing yet. Re-checked 7 Dec 2026 SGT (covering 4 Dec after-hours through the weekend): no new filings of any form for the 14 registrants since the 4 Dec NT 10-Q, SpaceX 8-K and Nvidia Form 4; Nvidia Q3 FY27 10-Q still pending (due by 9 Dec); no CoreWeave TLB 8-K, TeraWulf bond filing or Nscale S-1 amendment. Re-checked 8 Dec 2026 SGT (covering 4 Dec after-hours through 7 Dec US): CoreWeave S-3ASR and two 424B2 prospectus supplements (preliminary and final) for the $3.0bn Jane Street equity and warrant offering (7 Dec; Recent Developments: DDTL 4.5 still entering documentation; not yet closed) incorporated as Reported; Applied Digital 8-K Items 7.01/8.01/9.01 ($1.49bn APLD ComputeCo 4 senior secured notes proposed; investor deck) incorporated as Reported/Mgmt; SpaceX 8-K Item 8.01 (Tesla combination evaluation discontinued) incorporated; Nvidia director Form 144, Galaxy CEO Form 4 purchase and FMR Schedule 13G/A reviewed, not material; no new 10-Q/10-K/20-F/6-K for any registrant; Nvidia Q3 FY27 10-Q still pending (due by 9 Dec US); no CoreWeave DDTL 4.5 8-K, TeraWulf offering document or Nscale S-1 amendment. Re-checked 9 Dec 2026 08:40 SGT (covering 7 Dec after-hours through 8 Dec US): Applied Digital 8-K Item 8.01 ($1.49bn 8.500% APLD ComputeCo 4 notes priced at 95.607%, close ~11 Dec) incorporated as Reported; Galaxy CEO Form 4 purchase (406,087 shares), Oracle CAO and TeraWulf CAO Forms 4 reviewed, not material; no new 10-Q/10-K/20-F/6-K for any registrant; Nvidia Q3 FY27 10-Q still not filed (due 9 Dec US); no CoreWeave 8-K for the equity close or DDTL 4.5, no TeraWulf offering document, no Nscale S-1 amendment, no WhiteFiber NC-1 funding 8-K. "
          "Reviewed, not material to credit: Oracle 8-K Item 5.07 (20 Nov), SpaceX 8-K Item 5.02 (6 Nov), Applied Digital 8-K Item 5.07 (6 Nov), Applied Digital Schedule 13D/A (20 Nov), IREN Schedule 13G (19 Nov), Schedule 13G/13D and Form 4 filings."),
  src=["orcl8k","nbis6kCiti","wulf8kRev","spcx8kLease","wyfiQ","wyfi8k","wyfi8kb","crwv144","nvda8kCeo","apld8kPepa","crwv4Rsu","glxy4Buy","apld8kDeck","corz8kBridge","apldPosasr","hut8kDeriv","irenAgm8k","hut8kLease","insidersDec1","filingsDec2","cifr4V3","crwv424b","apld8kNotes","spcx8kTesla","filingsDec7","apld8kPrice","filingsDec8"])

out = dict(
  updated_iso=now.isoformat(timespec="seconds"), updated_sgt=now.strftime("%d %b %Y, %H:%M"), asof="9 Dec 2026",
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
