#!/usr/bin/env python3
"""Render index.html from src/template.html + data/manual.json + data/auto.json.

Every number on the page comes from here. Text placeholders look like {{name}};
the charts read the DATA object injected at /*@@DATA@@*/. Also writes
data/flags.json listing anything that needs a person's attention (for example,
a new fiscal year's results being available).
"""
import datetime as dt
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(p):
    with open(os.path.join(ROOT, p)) as f:
        return json.load(f)


M = load("data/manual.json")
A = load("data/auto.json") if os.path.exists(os.path.join(ROOT, "data/auto.json")) else {}
FB = M["fallback"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
MON = [m[:3] for m in MONTHS]


# ---------------------------------------------------------------- formatting
def T(b, d=2):            # billions -> "$5.40T"
    return f"${b / 1000:.{d}f}T"


def Bn(b):                # billions -> "$381B"
    return f"${round(b):,}B"


def usd(x, step=1):       # dollars -> "$73,000"
    return f"${round(x / step) * step:,.0f}"


def rnd(x, d=0):
    """Round half up (Python's round() rounds 70.5 to 70)."""
    from decimal import Decimal, ROUND_HALF_UP
    q = Decimal(1).scaleb(-d)
    return float(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))


def pct(x, d=1):
    return f"{rnd(x, d):.{d}f}%"


def p0(x):
    return f"{rnd(x):.0f}%"


def long_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{MON[d.month - 1]} {d.day}, {d.year}"


def month_year(iso):
    d = dt.date.fromisoformat(iso[:10] if len(iso) > 7 else iso + "-01")
    return f"{MON[d.month - 1]} {d.year}"


def quarter(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"Q{(d.month - 1) // 3 + 1} {d.year}"


# ---------------------------------------------------------------- inputs
b = M["budget"]
rv, ou = b["revenue"], b["outlays"]
REV, OUT, DEF = b["revenue_total"], b["outlays_total"], b["deficit"]
INT = ou["net_interest"]
cbo, irs, tr = M["cbo"], M["irs"], M["trustees"]

debt = A.get("debt") or FB["debt"]
fred = A.get("fred", {})


def fv(key, fallback):
    e = fred.get(key)
    return (e["value"], e["date"]) if e else (fallback, None)


pi, pi_date = fv("personal_income", FB["personal_income"])
cp, cp_date = fv("corp_profits", FB["corp_profits"])
gdp_now, gdp_date = fv("gdp", FB["gdp"])
mort, mort_date = fv("mortgage30", FB["mortgage30"])
fedt_raw, fedt_date = fv("fed_treasuries", FB["fed_treasuries_T"] * 1e6)
FED_T = fedt_raw / 1e6
tic = A.get("tic") or FB["tic"]
imf = A.get("imf")

GROSS_T, PUB_T, INTRA_T = debt["total"] / 1e12, debt["public"] / 1e12, debt["intragov"] / 1e12
PER_SEC = debt["per_second"]
K = 100000 / OUT  # household scale: federal spending -> $100,000

V = {}
flags = []

# ---------------------------------------------------------------- hero
V.update(fy=str(b["fy"]),
         rev_T2=T(REV), out_T2=T(OUT), def_T2=T(DEF), rev_T1=T(REV, 1), out_T1=T(OUT, 1), def_T1=T(DEF, 1),
         deficit_pct_gdp=pct(b["deficit_pct_gdp"]),
         clock_initial=usd(debt["total"]),
         clock_per_sec=usd(PER_SEC, 100), clock_per_day=f"${PER_SEC * 86400 / 1e9:.1f} billion",
         per_household=usd(debt["total"] / (M["households_m"] * 1e6), 100),
         debt_date_long=long_date(debt["date"]), debt_month=month_year(debt["date"]),
         gross_T=f"${GROSS_T:.1f}T", gross_T3=f"${GROSS_T:.3f}T", pub_T=f"${PUB_T:.1f}T", intra_T=f"${INTRA_T:.1f}T",
         interest_T1=T(INT, 1))
ratio = PUB_T * 1000 / gdp_now
V["debt_gdp_years"] = "≈ 1 year" if 0.95 <= ratio < 1.05 else f"≈ {ratio:.1f} years"
V["debt_gdp_tip"] = (f"Debt held by the public ({V['pub_T']}) divided by GDP (about ${gdp_now / 1000:.1f}T, "
                     f"{quarter(gdp_date) if gdp_date else 'latest'} annual rate) is about {ratio * 100:.0f}%.")
V["unfunded_T"] = f"${tr['ss_unfunded_T'] + tr['medicare_unfunded_T']:.0f}T"

# hero bars (to scale; spending bar = 380px)
H = 380.0
rh = round(H * REV / OUT, 1)
dh = round(H - rh - 2, 1)
V.update(hero_rev_y=f"{H - rh:.1f}", hero_rev_h=f"{rh:.1f}", hero_def_h=f"{dh:.1f}",
         hero_rev_ty=f"{H - rh / 2 + 11:.0f}", hero_rev_ty2=f"{H - rh / 2 + 33:.0f}",
         hero_def_ty=f"{dh / 2 + 1:.0f}", hero_def_ty2=f"{dh / 2 + 21:.0f}")

# household strip
V.update(hh_pay=usd(REV * K, 1000), hh_borrow=usd(DEF * K, 1000), hh_owed=usd(PUB_T * 1000 * K, 1000),
         hh_int=usd(INT * K, 100), hh_pay_w=f"{REV / OUT * 100:.0f}", hh_borrow_w=f"{DEF / OUT * 100:.0f}",
         hh_int_w=f"{INT / OUT * 100:.1f}", hh_owed_x=f"{PUB_T * 1000 / OUT:.1f}")

# ---------------------------------------------------------------- section 1-2
cents = round(REV / OUT * 100)
V.update(rev_cents=f"{cents}¢", def_cents=f"{100 - cents}¢",
         budget_source=b["source"], budget_as_of=long_date(b["as_of"]),
         else_T=T(ou["other"]), else_source=M["else_breakdown"]["source"],
         mandatory_share=f"{(ou['social_security'] + ou['medicare'] + ou['medicaid'] + INT) / OUT * 100:.0f}%",
         primary_T=T(DEF - INT), interest_note=b["interest_note"])
beats = [n for n, k in [("national defense", "defense"), ("Medicare", "medicare")] if INT > ou[k]]
V["interest_headline"] = ("Interest now costs more than " + " or ".join(beats)) if beats else \
    "Interest is one of the fastest-growing bills in the budget"

# ---------------------------------------------------------------- section 3: closing the gap
ind, corp = rv["individual"], rv["corporate"]
need_pi = (ind + DEF) / pi * 100
V.update(pi_T=f"${pi / 1000:.1f} trillion", pi_when=month_year(pi_date) if pi_date else "latest",
         ind_share=pct(ind / pi * 100), ind_need_pts=f"{DEF / pi * 100:.1f}",
         ind_share_w=f"{ind / pi * 100:.1f}", ind_need_w=f"{DEF / pi * 100:.1f}",
         ind_up=f"+{DEF / ind * 100:.0f}%", ind_bill=usd(10000 * (1 + DEF / ind), 1000),
         cp_T=f"${cp / 1000:.2f} trillion", cp_T2=f"${cp / 1000:.2f}T", cp_when=quarter(cp_date) if cp_date else "latest",
         corp_B=f"${corp:,.0f} billion", corp_share=f"{corp / cp * 100:.0f}%",
         corp_share_w=f"{corp / cp * 100:.1f}", corp_need_w=f"{DEF / cp * 100:.1f}",
         corp_need=f"{(corp + DEF) / cp * 100:.0f}%", corp_mult=f"{(corp + DEF) / corp:.1f}×",
         pi_T2=f"${pi / 1000:.1f}T")

t1 = irs["top1"]
t1_need = (t1["tax"] + DEF) / t1["agi"] * 100
t1_after = t1["agi"] - t1["tax"]
V.update(irs_year=str(irs["tax_year"]), irs_returns=f"{irs['returns_m']}", t1_returns=f"{t1['returns_m']:.1f}",
         t1_threshold=usd(t1["threshold"]), t1_agi=f"${t1['agi'] / 1000:.2f} trillion", t1_agi_T=f"${t1['agi'] / 1000:.2f}T",
         t1_share_tax=p0(t1['share_tax']), t1_rate=pct(t1["rate"]), t1_rate0=p0(t1['rate']),
         t1_rate_w=f"{t1['rate']:.1f}", t1_extra_w=f"{t1_need - t1['rate']:.1f}", t1_left_w=f"{100 - t1_need:.1f}",
         t1_extra=f"+{t1_need - t1['rate']:.0f} pts", t1_left=f"{100 - t1_need:.0f}%",
         t1_need=f"~{round(t1_need / 5) * 5:.0f}%" if t1_need < 100 else "over 100%",
         t1_after=T(t1_after, 1), t1_years=("~1 year" if t1_after / DEF < 1.5 else f"~{t1_after / DEF:.0f} years"),
         t1_years_words=("one year" if t1_after / DEF < 1.5 else f"{t1_after / DEF:.0f} years"),
         t0001_threshold=f"${irs['top0001']['threshold_m']}M", t0001_rate=pct(irs["top0001"]["rate"]),
         top10_threshold=usd(irs["top10"]["threshold"], 1000), top10_inc=p0(irs['top10']['share_income']),
         top10_tax=p0(irs['top10']['share_tax']), b50_inc=p0(irs['bottom50']['share_income']),
         b50_tax=p0(irs['bottom50']['share_tax']),
         payroll_share=("about a third" if 0.29 <= rv["payroll"] / REV <= 0.37 else f"about {rv['payroll'] / REV * 100:.0f}%"))
V["cuts_compare"] = f"{T(ou['other'])} &lt; {T(DEF)}" if ou["other"] < DEF else f"{T(ou['other'])} vs. {T(DEF)}"
V["cuts_sentence"] = ("still doesn't close the gap" if ou["other"] < DEF else "barely closes the gap")
V["cut_all_pct"] = f"{DEF / (OUT - INT) * 100:.0f}%"
V.update(cbo_out_now=f"${cbo['outlays_now_T']:.1f}T", cbo_out_end=f"${cbo['outlays_2036_T']:.1f}T",
         cbo_end=str(cbo["end_year"]), cbo_growth=pct(cbo["real_growth"]), cbo_infl=pct(cbo["inflation"]),
         cbo_sp_growth=pct(((cbo["outlays_2036_T"] / cbo["outlays_now_T"]) ** (1 / 10) - 1) * 100),
         cbo_debt_end=f"{cbo['debt_pct_2036']}%", cbo_debt_end_n=str(cbo["debt_pct_2036"]), cbo_debt_2056=f"{cbo['debt_pct_2056']}%",
         cbo_as_of=MONTHS[int(cbo["as_of"][5:7]) - 1] + " " + cbo["as_of"][:4])

# ---------------------------------------------------------------- calculator
V.update(def_gdp=f"{DEF / b['gdp_fy'] * 100:.1f}", rev_gdp=pct(REV / b["gdp_fy"] * 100), out_gdp=pct(OUT / b["gdp_fy"] * 100),
         def_B=Bn(DEF), stabilize_T=T(PUB_T * 1000 * 0.04, 1))

# ---------------------------------------------------------------- owners
own_ss = tr["ss_trust_fund_T"]
own_other = INTRA_T - own_ss
foreign_T = tic["total"] / 1000
us_inv = PUB_T - FED_T - foreign_T
fshare = foreign_T / GROSS_T
V["foreign_phrase"] = ("about a fifth" if fshare < 0.2 else "a bit under a quarter" if fshare < 0.25
                       else "about a quarter" if fshare < 0.28 else "more than a quarter")
V.update(square_B=f"${GROSS_T * 10:.0f} billion", tic_month=month_year(tic["month"]),
         fed_hold_date=long_date(fedt_date) if fedt_date else "recent")
china = tic["countries"]["China"]
V["china_vs_peak"] = "less than half" if china / 1317 < 0.48 else "roughly half" if china / 1317 < 0.6 else "well below"
V["china_rank"] = ("Japan and the U.K. now hold more" if tic["countries"]["Japan"] > china and
                   tic["countries"]["United Kingdom"] > china else "other countries now rival it")

# ---------------------------------------------------------------- world
if imf and imf.get("countries"):
    W = dict(imf["countries"])
    imf_year, world, world_year = imf["year"], imf.get("world"), imf["year"]
    V["imf_note"] = (f"{imf_year} figures from the IMF World Economic Outlook database (latest edition), "
                     f"retrieved {long_date(imf['fetched'])}.")
else:
    W = dict(FB["imf"]["countries"])
    imf_year, world, world_year = FB["imf"]["year"], FB["imf"]["world"], FB["imf"]["world_year"]
    V["imf_note"] = f"{imf_year} projections, IMF World Economic Outlook ({FB['imf']['edition']})."
V["us_imf"] = f"{W['United States']}%"
world_rows = sorted(W.items(), key=lambda kv: -kv[1])
if world:
    world_rows.append((f"World ({world_year})", world))
    world_rows.sort(key=lambda kv: -kv[1])

# ---------------------------------------------------------------- rates
debt_gdp_now = round(PUB_T * 1000 / gdp_now * 100)
V.update(debt_gdp_now=f"{debt_gdp_now}%", debt_gdp_now_n=str(debt_gdp_now),
         mort=f"{mort:.2f}%", mort_date=long_date(mort_date) if mort_date else "recent")

# ---------------------------------------------------------------- series
def frac_series(entry, fallback):
    if entry and entry.get("year_end_T"):
        s = [list(p) for p in entry["year_end_T"]]
        d = dt.date.fromisoformat(entry["date"])
        if s and s[-1][0] == d.year and d.month < 12:
            s[-1][0] = round(d.year + (d.month - 12) / 12, 2)
        return s
    return fallback


MB = frac_series(fred.get("monetary_base"), FB["monetary_base_series_T"])
TR = frac_series(fred.get("fed_treasuries"), FB["fed_treasuries_series_T"])
hist = M["history"]
gross_s = [list(p) for p in hist["gross_T"]]
pub_s = [list(p) for p in hist["public_T"]]
dd = dt.date.fromisoformat(debt["date"])
xnow = round(dd.year + (dd.timetuple().tm_yday / 366) + 0.25, 2)   # fiscal-year position (FY starts Oct 1)
if xnow > gross_s[-1][0] + 0.05:
    gross_s.append([xnow, round(GROSS_T, 3)])
    pub_s.append([xnow, round(PUB_T, 3)])
mb_latest = MB[-1]
V.update(fed_latest=month_year(fred["monetary_base"]["date"]) if fred.get("monetary_base") else "latest")

# ---------------------------------------------------------------- iceberg
ICE = {"pub": PUB_T, "intra": INTRA_T, "ss": tr["ss_unfunded_T"], "med": tr["medicare_unfunded_T"]}
V.update(ice_on=f"${PUB_T + INTRA_T:.1f}T", ice_below=f"${ICE['ss'] + ICE['med']:.1f}T",
         ice_total=f"${sum(ICE.values()):.0f}T", ice_ss=f"${ICE['ss']:.1f}T", ice_med=f"${ICE['med']:.1f}T",
         ss_reserves=f"${tr['ss_reserves_T']:.2f}T", ss_reserves1=f"${tr['ss_reserves_T']:.1f}T",
         oasi_depletion=tr["oasi_depletion"], hi_depletion=tr["hi_depletion"], oasi_payable=f"{tr['oasi_payable_pct']}%",
         sosi=f"${tr['treasury_sosi_T']:.1f}T", trustees_year=str(tr["year"]))
hhv = lambda t: t * 1e12 * 100000 / (OUT * 1e9)  # noqa: E731  trillions -> household dollars


def kfmt(x):
    return f"${x / 1e6:.2f}M" if x >= 1e6 else f"${x / 1000:.0f}K"


V.update(hh_ice_pub=kfmt(hhv(ICE["pub"])), hh_ice_intra=kfmt(hhv(ICE["intra"])), hh_ice_ss=kfmt(hhv(ICE["ss"])),
         hh_ice_med=kfmt(hhv(ICE["med"])), hh_ice_on=kfmt(hhv(ICE["pub"] + ICE["intra"])),
         hh_ice_below=kfmt(hhv(ICE["ss"] + ICE["med"])),
         hh_ice_total=f"≈ ${hhv(sum(ICE.values())) / 1e6:.1f} million")
hh_sec = PER_SEC * (100000 / (OUT * 1e9))   # household dollars per second
V.update(hh_per_hour=f"${hh_sec * 3600:.2f}", hh_per_day=f"${hh_sec * 86400:.0f}", hh_per_year=usd(hh_sec * 86400 * 365, 100))


def iceberg_svg():
    """To-scale iceberg: each layer's area matches its dollar amount."""
    prof = [(0, 8), (30, 38), (70, 62), (120, 92), (200, 128), (290, 148), (360, 138), (420, 96), (455, 40), (470, 0)]
    step = 0.1
    ys = [i * step for i in range(int(470 / step) + 1)]

    def hw(y):
        for (y0, h0), (y1, h1) in zip(prof, prof[1:]):
            if y0 <= y <= y1:
                return h0 + (h1 - h0) * (y - y0) / (y1 - y0)
        return 0
    cum, tot = [], 0.0
    for y in ys:
        tot += 2 * hw(y) * step
        cum.append(tot)
    vals = [("pub", ICE["pub"]), ("intra", ICE["intra"]), ("ss", ICE["ss"]), ("med", ICE["med"])]
    total = sum(v for _, v in vals)
    cuts, c = [0.0], 0.0
    for _, v in vals:
        c += v / total
        target = c * tot
        cuts.append(next((y for y, a in zip(ys, cum) if a >= target), 470.0))
    cuts[-1] = 470.0
    CX, TOP = 230, 14

    def slab(y0, y1):
        yy = [y0 + (y1 - y0) * i / max(1, int((y1 - y0) / 4)) for i in range(max(1, int((y1 - y0) / 4)) + 1)]
        left = [(CX - max(hw(y) + 2.2 * math.sin(y / 9) + 1.4 * math.sin(y / 4.3), 0), TOP + y) for y in yy]
        right = [(CX + max(hw(y) + 2.2 * math.sin(y / 9) + 1.4 * math.sin(y / 4.3), 0) + 1.5 * math.sin(y / 6), TOP + y) for y in yy]
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in left + right[::-1])
    WL = TOP + cuts[2]
    fills = {"pub": "#ffffff", "intra": "url(#hatchI)", "ss": "#2a78d6", "med": "#1baf7a"}
    o = ['<svg viewBox="0 0 470 500" style="width:100%">',
         '<defs><linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d7e7f8"/><stop offset="1" stop-color="#8fb8e6"/></linearGradient>',
         '<pattern id="hatchI" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#c9def7"/><rect width="3" height="8" fill="#9cc2ee"/></pattern></defs>',
         f'<rect x="0" y="{WL:.1f}" width="470" height="{500 - WL:.1f}" fill="url(#sea)" rx="10"/>']
    for i, (k, _) in enumerate(vals):
        o.append(f'<polygon points="{slab(cuts[i], cuts[i + 1])}" fill="{fills[k]}" stroke="#13294b" '
                 f'stroke-width="{2 if k == "pub" else 1}" stroke-opacity="{1 if k == "pub" else .25}"/>')
    o.append(f'<path d="M0,{WL:.1f} Q59,{WL - 5:.1f} 117,{WL:.1f} T235,{WL:.1f} T352,{WL:.1f} T470,{WL:.1f}" fill="none" stroke="#2a78d6" stroke-width="2.5"/>')
    mid = lambda i: TOP + (cuts[i] + cuts[i + 1]) / 2  # noqa: E731
    o += [f'<text id="iv_pub" x="{CX}" y="{mid(0) + 2:.0f}" text-anchor="middle" font-weight="700" font-size="16" fill="#13294b">{V["pub_T"]}</text>',
          f'<text id="is_pub" x="{CX}" y="{mid(0) + 17:.0f}" text-anchor="middle" font-size="10.5" fill="#52514e">owed to outside lenders</text>',
          f'<text id="iv_intra" x="{CX}" y="{mid(1) + 4:.0f}" text-anchor="middle" font-weight="700" font-size="12" fill="#13294b">{V["intra_T"]} owed to trust funds</text>',
          f'<text id="iv_ss" x="{CX}" y="{mid(2) - 2:.0f}" text-anchor="middle" font-weight="700" font-size="17" fill="#fff">{V["ice_ss"]}</text>',
          f'<text id="is_ss" x="{CX}" y="{mid(2) + 15:.0f}" text-anchor="middle" font-size="11" fill="#fff">Social Security shortfall</text>',
          f'<text id="iv_med" x="{CX}" y="{mid(3) - 2:.0f}" text-anchor="middle" font-weight="700" font-size="24" fill="#fff">{V["ice_med"]}</text>',
          f'<text id="is_med" x="{CX}" y="{mid(3) + 18:.0f}" text-anchor="middle" font-size="12" fill="#fff">Medicare shortfall</text>']

    def bracket(y0, y1, lab1, lab2, col, tid):
        x = 34
        return (f'<path d="M{x + 8},{y0 + 1:.1f} H{x} V{y1 - 1:.1f} H{x + 8}" fill="none" stroke="{col}" stroke-width="1.6"/>'
                f'<text id="{tid}" transform="translate({x - 8},{(y0 + y1) / 2:.1f}) rotate(-90)" text-anchor="middle" font-size="10.5" font-weight="700" fill="{col}" letter-spacing=".06em">{lab1}</text>'
                f'<text transform="translate({x - 20},{(y0 + y1) / 2:.1f}) rotate(-90)" text-anchor="middle" font-size="10" fill="{col}">{lab2}</text>')
    o.append(bracket(TOP + cuts[0], TOP + cuts[2], f"ON THE BOOKS · {V['ice_on']}", f"gross national debt, {V['debt_month']}", "#13294b", "ib_on"))
    o.append(bracket(TOP + cuts[2], TOP + cuts[4], f"BELOW THE SURFACE · {V['ice_below']}", "unfunded promises, 75-yr present value", "#0d4f37", "ib_below"))
    o.append("</svg>")
    return "\n".join(o)


V["iceberg_svg"] = iceberg_svg()

# ---------------------------------------------------------------- footer / freshness
V["auto_updated"] = long_date(A.get("_run", dt.date.today().isoformat())[:10])
V["fed_note_latest"] = V["fed_latest"]

# ---------------------------------------------------------------- flags for a person
mts = A.get("mts", {})
if mts.get("last_full_fy", {}).get("fy", 0) > b["fy"]:
    flags.append(f"Treasury has published final results for FY{mts['last_full_fy']['fy']}. "
                 f"Update the budget section in data/manual.json (the site still shows FY{b['fy']}).")
for name, err in (A.get("_errors") or {}).items():
    stale = False
    src = A.get(name.split(".")[0]) if "." not in name else fred.get(name.split(".")[1])
    if src and src.get("fetched"):
        stale = (dt.date.today() - dt.date.fromisoformat(src["fetched"])).days > 14
    if stale:
        flags.append(f"Automatic source '{name}' has failed for over two weeks: {err}")

# ---------------------------------------------------------------- data for the charts
DATA = {
    "rev": [["Individual income tax", rv["individual"]], ["Payroll taxes", rv["payroll"]], ["Corporate tax", corp],
            ["Tariffs (customs)", rv["customs"]], ["Other", rv["other"]]],
    "out": [["Social Security", ou["social_security"]], ["Medicare", ou["medicare"]], ["Medicaid", ou["medicaid"]],
            ["Defense", ou["defense"]], ["Net interest", INT], ["Everything else", ou["other"]]],
    "REV": REV, "OUT": OUT, "DEF": DEF, "GDP": b["gdp_fy"], "fy": b["fy"],
    "else": M["else_breakdown"]["items"],
    "clock": {"base": debt["total"], "t0": debt["date"] + "T23:59:00Z", "rate": PER_SEC},
    "K": 100000 / (OUT * 1e9),
    "own": [own_ss, own_other, FED_T, foreign_T, us_inv],
    "foreign": [[k, v] for k, v in tic["countries"].items()] + [["All other countries", tic["total"] - sum(tic["countries"].values())]],
    "gross": GROSS_T,
    "t1": {"agi": t1["agi"]},
    "irs": irs["groups"],
    "cbo": cbo,
    "calc": {"ind": ind, "pay": rv["payroll"], "corp": corp, "oth": rv["customs"] + rv["other"],
             "ss": ou["social_security"], "hc": ou["medicare"] + ou["medicaid"], "def": ou["defense"], "else": ou["other"],
             "revg": round(REV / b["gdp_fy"] * 100, 1), "spg": round(OUT / b["gdp_fy"] * 100, 1),
             "defg": round(DEF / b["gdp_fy"] * 100, 2), "stab": PUB_T * 1000 * 0.04, "avgrate": irs["avg_rate_all"]},
    "hist": {"pct": hist["pct_gdp"], "proj": hist["cbo_projection"], "gross": gross_s, "pub": pub_s},
    "mb": MB, "tr": TR,
    "world": world_rows,
    "rates": {"mort": mort, "debtNow": debt_gdp_now, "debtEnd": cbo["debt_pct_2036"]},
    "ice": {"nat": {}, "hh": {}},
}
DATA["ice"]["nat"] = {"pub": V["pub_T"], "intra": f"{V['intra_T']} owed to trust funds", "ss": V["ice_ss"], "med": V["ice_med"],
                      "on": f"ON THE BOOKS · {V['ice_on']}", "below": f"BELOW THE SURFACE · {V['ice_below']}",
                      "lpub": V["pub_T"], "lintra": V["intra_T"], "lss": V["ice_ss"], "lmed": V["ice_med"],
                      "tot": f"≈ {V['ice_total']}", "grp": f"On the books: the {V['ice_on']} national debt ({V['debt_month']})"}
DATA["ice"]["hh"] = {"pub": V["hh_ice_pub"], "intra": f"{V['hh_ice_intra']} borrowed from its own savings funds",
                     "ss": V["hh_ice_ss"], "med": V["hh_ice_med"], "on": f"ON THE BOOKS · {V['hh_ice_on']}",
                     "below": f"BELOW THE SURFACE · {V['hh_ice_below']}", "lpub": V["hh_ice_pub"], "lintra": V["hh_ice_intra"],
                     "lss": V["hh_ice_ss"], "lmed": V["hh_ice_med"], "tot": V["hh_ice_total"],
                     "grp": f"On the books: {V['hh_ice_on']} of debt",
                     "note": f"Earns <b>{V['hh_pay']}</b>, spends <b>$100,000</b>, puts <b>{V['hh_borrow']}</b> on the card each year, and <b>{V['hh_int']}</b> of its spending is interest."}
DATA["ice"]["side"] = {"nat": f"Growing about <b>{V['clock_per_sec']} every second</b><br>That's {V['clock_per_day']} a day",
                       "hh": f"Growing about <b>{V['hh_per_hour']} an hour</b><br>That's about {V['hh_per_day']} a day, {V['hh_per_year']} a year"}


# ---------------------------------------------------------------- render
def render():
    with open(os.path.join(ROOT, "src/template.html")) as f:
        t = f.read()
    with open(os.path.join(ROOT, "vendor/chart.umd.js")) as f:
        chart = f.read()
    t = t.replace("/*@@CHARTJS@@*/", chart)
    t = t.replace("/*@@DATA@@*/", "const DATA=" + json.dumps(DATA, ensure_ascii=False, separators=(",", ":")) + ";")
    import re
    missing = set()

    def sub(m):
        k = m.group(1)
        if k not in V:
            missing.add(k)
            return m.group(0)
        return str(V[k])
    t = re.sub(r"\{\{([a-zA-Z0-9_]+)\}\}", sub, t)
    if missing:
        raise SystemExit(f"Template placeholders with no value: {sorted(missing)}")
    with open(os.path.join(ROOT, "index.html"), "w") as f:
        f.write(t)
    with open(os.path.join(ROOT, "data/flags.json"), "w") as f:
        json.dump(flags, f, indent=1)
        f.write("\n")
    print(f"Built index.html ({len(t):,} bytes); {len(flags)} flag(s)")
    for fl in flags:
        print("FLAG:", fl)


if __name__ == "__main__":
    render()
