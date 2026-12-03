#!/usr/bin/env python3
"""Open a GitHub issue when an annual report behind the site is due for review."""
import datetime as dt
import os
import subprocess

TIP = "\n\nTip: paste this issue's link to Claude and ask it to make the update. The numbers live in `data/manual.json`."

REMINDERS = {
    2: ("CBO's new 10-year budget outlook", """CBO usually publishes *The Budget and Economic Outlook* in January or February.

- [ ] `cbo`: outlays now and in the final year, revenue and outlays as % of GDP in the final year, debt % of GDP (mid-decade, final year, 30-year), real growth, inflation, end year
- [ ] `history.cbo_projection`: the dashed projection line in "Debt over time"
- [ ] Check the growth panel and "Balance the budget" calculator text still read correctly"""),
    5: ("IRS income-tax data and IMF outlook text", """The Tax Foundation usually publishes "Who pays federal income taxes" (new IRS data) in the spring, and the IMF's April *Fiscal Monitor* is out.

- [ ] `irs`: tax year, income-group shares, thresholds, average rates, top 1% figures, top 0.001% rate
- [ ] "Around the world" takeaway: the IMF's U.S. deficit and debt projections (the chart itself updates automatically)"""),
    7: ("Social Security and Medicare Trustees reports", """The Trustees reports usually come out between March and June.

- [ ] `trustees`: 75-year unfunded obligations for Social Security and Medicare, trust fund reserves, depletion dates, share of benefits payable after depletion
- [ ] Treasury's *Financial Report* social insurance total (`treasury_sosi_T`), if a new one is out
- [ ] Re-read the iceberg pop-up text"""),
    11: ("Final results for the fiscal year that just ended", """Treasury's year-end *Monthly Treasury Statement* (mid-October) and CBO's *Monthly Budget Review: Summary* (early November) have the final numbers for the fiscal year that ended Sept 30.

- [ ] `budget`: fiscal year, revenue by source, outlays by category, deficit, % of GDP, interest note
- [ ] `else_breakdown`: the five largest "Everything else" programs (Treasury MTS table 5)
- [ ] `history`: add the new year to `pct_gdp`, `gross_T` and `public_T`
- [ ] "Around the world" takeaway: the IMF's October projections"""),
}


def main():
    month = int(os.environ.get("FORCE_MONTH") or dt.date.today().month)
    if month not in REMINDERS:
        print(f"No reminders due in month {month}.")
        return
    name, body = REMINDERS[month]
    title = f"Reminder: update {name} ({dt.date.today().year})"
    found = subprocess.run(["gh", "issue", "list", "--state", "all", "--search", f'in:title "{title}"',
                            "--json", "number", "--jq", ".[0].number"], capture_output=True, text=True).stdout.strip()
    if found:
        print(f"Already opened: #{found}")
        return
    subprocess.run(["gh", "issue", "create", "--title", title, "--body", body + TIP], check=True)
    print("Opened:", title)


if __name__ == "__main__":
    main()
