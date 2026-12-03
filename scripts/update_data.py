#!/usr/bin/env python3
"""Fetch the frequently updated numbers for the national debt primer.

Writes data/auto.json. Every source is fetched independently: if one fails,
its previous values are kept and the failure is listed under "_errors", so a
single flaky website never breaks the site or blanks out a number.

Standard library only, so the GitHub workflow needs no installs.
"""
import csv
import datetime as dt
import io
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "auto.json")
UA = "national-debt-primer/1.0 (github.com/wrigh1ca-code/national-debt)"
FISCAL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def get(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def today():
    return dt.date.today().isoformat()


# ---------------------------------------------------------------- Treasury: debt
def fetch_debt():
    """Debt to the Penny: latest totals plus the pace over the past year."""
    q = urllib.parse.urlencode({
        "sort": "-record_date",
        "page[size]": "400",
        "fields": "record_date,tot_pub_debt_out_amt,debt_held_public_amt,intragov_hold_amt",
    })
    rows = json.loads(get(f"{FISCAL}/v2/accounting/od/debt_to_penny?{q}"))["data"]
    latest = rows[0]
    d0 = dt.date.fromisoformat(latest["record_date"])
    # the row closest to one year earlier
    year_ago = min(rows, key=lambda r: abs((d0 - dt.date.fromisoformat(r["record_date"])).days - 365))
    d1 = dt.date.fromisoformat(year_ago["record_date"])
    total, prior = float(latest["tot_pub_debt_out_amt"]), float(year_ago["tot_pub_debt_out_amt"])
    days = (d0 - d1).days
    if days < 300:
        raise ValueError(f"not enough history for a yearly pace ({days} days)")
    return {
        "date": latest["record_date"],
        "total": total,
        "public": float(latest["debt_held_public_amt"]),
        "intragov": float(latest["intragov_hold_amt"]),
        "per_second": (total - prior) / (days * 86400),
        "pace_from": year_ago["record_date"],
    }


# ---------------------------------------------------------------- Treasury: budget (MTS)
def fetch_mts():
    """Monthly Treasury Statement, table 1: last full fiscal year and the current year so far."""
    q = urllib.parse.urlencode({"sort": "-record_date", "page[size]": "60"})
    rows = json.loads(get(f"{FISCAL}/v1/accounting/mts/mts_table_1?{q}"))["data"]
    latest_date = rows[0]["record_date"]
    rows = [r for r in rows if r["record_date"] == latest_date]
    groups = {}
    for r in rows:
        groups.setdefault(r["parent_id"], []).append(r)
    rec_fy = int(rows[0]["record_fiscal_year"])
    out = {"record_date": latest_date}
    summaries = []
    for g in groups.values():
        months = sorted([r for r in g if r["classification_desc"] in MONTHS], key=lambda r: int(r["print_order_nbr"]))
        ytd = [r for r in g if r["classification_desc"].strip().lower() == "year-to-date"]
        if not ytd:
            continue
        y = ytd[0]
        summaries.append((min(int(r["print_order_nbr"]) for r in g), {
            "receipts": float(y["current_month_gross_rcpt_amt"]) / 1e9,
            "outlays": float(y["current_month_gross_outly_amt"]) / 1e9,
            "deficit": float(y["current_month_dfct_sur_amt"]) / 1e9,
            "months": len(months),
            "through": months[-1]["classification_desc"] if months else None,
        }))
    summaries.sort(key=lambda t: t[0])          # prior fiscal year is printed first
    if summaries:
        cur = summaries[-1][1]
        cur["fy"] = rec_fy
        if cur["months"] == 12:
            out["last_full_fy"] = cur
        else:
            out["current_fy"] = cur
            for _, prior in reversed(summaries[:-1]):
                if prior["months"] == 12:
                    prior["fy"] = rec_fy - 1
                    out["last_full_fy"] = prior
                    break
    if "last_full_fy" not in out and "current_fy" not in out:
        raise ValueError("could not find year-to-date rows in MTS table 1")
    return out


# ---------------------------------------------------------------- Treasury: foreign holders (TIC)
def fetch_tic():
    txt = get("https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table5.txt")
    lines = [l.rstrip("\r") for l in txt.splitlines()]
    hdr = next(i for i, l in enumerate(lines) if l.startswith("Country\t"))
    month = lines[hdr].split("\t")[1].strip()
    vals = {}
    for l in lines[hdr + 1:]:
        parts = l.split("\t")
        if len(parts) < 2 or not parts[0].strip():
            if vals:
                break
            continue
        try:
            vals[parts[0].strip()] = float(parts[1])
        except ValueError:
            continue
    want = {"Japan": "Japan", "United Kingdom": "United Kingdom", "China, Mainland": "China", "Belgium": "Belgium"}
    out = {"month": month, "total": vals["Grand Total"], "countries": {}}
    for k, name in want.items():
        out["countries"][name] = vals[k]
    # China's peak for context (keeps the "about half its peak" line honest)
    return out



# ---------------------------------------------------------------- IMF (World Economic Outlook)
IMF_CODES = {"JPN": "Japan", "ITA": "Italy", "GRC": "Greece", "USA": "United States", "FRA": "France",
             "CAN": "Canada", "BEL": "Belgium", "CHN": "China", "GBR": "United Kingdom", "BRA": "Brazil",
             "DEU": "Germany"}


def fetch_imf():
    """General government gross debt, % of GDP, for the current calendar year."""
    raw = json.loads(get("https://www.imf.org/external/datamapper/api/v1/GGXWDG_NGDP/" + "/".join(IMF_CODES)))
    vals = raw["values"]["GGXWDG_NGDP"]
    yr = str(dt.date.today().year)
    out = {"year": int(yr), "countries": {}}
    for code, name in IMF_CODES.items():
        series = vals.get(code, {})
        if yr in series:
            out["countries"][name] = round(float(series[yr]))
    if len(out["countries"]) < 8:
        raise ValueError(f"only {len(out['countries'])} countries had {yr} values")
    try:
        w = json.loads(get("https://www.imf.org/external/datamapper/api/v1/GGXWDG_NGDP/WEOWORLD"))
        ws = w["values"]["GGXWDG_NGDP"].get("WEOWORLD", {})
        if yr in ws:
            out["world"] = round(float(ws[yr]))
    except Exception:  # noqa: BLE001
        pass
    return out

# ---------------------------------------------------------------- FRED
FRED_SERIES = {
    "BOGMBASE": "monetary_base",      # $ billions, monthly
    "TREAST": "fed_treasuries",       # $ millions, weekly
    "PI": "personal_income",          # $ billions, SAAR, monthly
    "A446RC1Q027SBEA": "corp_profits",  # $ billions, SAAR, quarterly
    "GDP": "gdp",                     # $ billions, SAAR, quarterly
    "MORTGAGE30US": "mortgage30",     # percent, weekly
}


def fred_series(sid):
    """Observations as [(date, value)]. Tries the official API (if a key is set), then the CSV download."""
    key = os.environ.get("FRED_API_KEY", "").strip()
    errs = []
    if key:
        try:
            q = urllib.parse.urlencode({"series_id": sid, "api_key": key, "file_type": "json",
                                        "observation_start": "1999-01-01"})
            obs = json.loads(get(f"https://api.stlouisfed.org/fred/series/observations?{q}"))["observations"]
            return [(o["date"], float(o["value"])) for o in obs if o["value"] not in (".", "")]
        except Exception as e:  # noqa: BLE001
            errs.append(f"api: {e}")
    try:
        txt = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=1999-01-01", timeout=40)
        rd = csv.reader(io.StringIO(txt))
        next(rd)
        out = []
        for row in rd:
            if len(row) >= 2 and row[1] not in (".", ""):
                out.append((row[0], float(row[1])))
        if out:
            return out
        errs.append("csv: empty")
    except Exception as e:  # noqa: BLE001
        errs.append(f"csv: {e}")
    raise RuntimeError("; ".join(errs))


def year_end(obs, scale):
    """Last observation of each calendar year, as [[year, value*scale]]."""
    by = {}
    for d, v in obs:
        by[int(d[:4])] = (d, v)
    return [[y, round(v * scale, 3)] for y, (d, v) in sorted(by.items())]


def fetch_fred():
    out, errs = {}, {}
    for sid, name in FRED_SERIES.items():
        try:
            obs = fred_series(sid)
            d, v = obs[-1]
            entry = {"date": d, "value": v}
            if sid == "BOGMBASE":   # billions of dollars
                entry["year_end_T"] = year_end([o for o in obs if o[0] >= "2000"], 1e-3)
            if sid == "TREAST":     # millions of dollars
                entry["year_end_T"] = year_end([o for o in obs if o[0] >= "2007"], 1e-6)
            out[name] = entry
        except Exception as e:  # noqa: BLE001
            errs[name] = str(e)[:300]
    return out, errs


# ---------------------------------------------------------------- main
def main():
    prev = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            prev = json.load(f)
    data = dict(prev)
    errors = {}

    for name, fn in [("debt", fetch_debt), ("mts", fetch_mts), ("tic", fetch_tic), ("imf", fetch_imf)]:
        try:
            data[name] = fn()
            data[name]["fetched"] = today()
            print(f"OK   {name}")
        except Exception as e:  # noqa: BLE001
            errors[name] = str(e)[:300]
            print(f"FAIL {name}: {e}", file=sys.stderr)

    fred, ferr = fetch_fred()
    data.setdefault("fred", {})
    for k, v in fred.items():
        v["fetched"] = today()
        data["fred"][k] = v
        print(f"OK   fred.{k} ({v['date']})")
    for k, e in ferr.items():
        errors[f"fred.{k}"] = e
        print(f"FAIL fred.{k}: {e}", file=sys.stderr)

    data["_errors"] = errors
    data["_run"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with open(OUT, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")
    # Fail the run only if *everything* failed (so GitHub flags a real outage).
    if errors and len(errors) >= 4 + len(FRED_SERIES):
        sys.exit(1)


if __name__ == "__main__":
    main()
