# Understanding the National Debt

An interactive, nonpartisan primer on the U.S. federal budget, deficit and national debt, built for a neighborhood community-involvement group.

**Live site:** https://wrigh1ca-code.github.io/national-debt/

## How it stays current

| What | Where it comes from | How it updates |
|---|---|---|
| National debt, debt clock, debt owed to trust funds | Treasury *Debt to the Penny* | Automatically, daily |
| Fed's monetary base and Treasury holdings, personal income, corporate profits, GDP, mortgage rate | Federal Reserve (FRED) | Automatically, daily |
| Foreign holders (Japan, U.K., China…) | Treasury TIC | Automatically (monthly data) |
| Country debt comparisons | IMF World Economic Outlook | Automatically (twice-yearly data) |
| Year-end budget, CBO projections, IRS income groups, Trustees reports | Annual reports | By hand, prompted by reminder issues |

- `scripts/update_data.py` fetches the automatic numbers into `data/auto.json`. If a source fails, the last good values are kept.
- `data/manual.json` holds the report-based numbers.
- `scripts/build.py` combines both with `src/template.html` and writes `index.html`, a single self-contained file that also works offline.
- `.github/workflows/update-data.yml` runs daily; if something needs a person (say, a new fiscal year's results are out), it opens an issue.
- `.github/workflows/reminders.yml` opens a checklist issue when an annual report is due.

Optional: add a free FRED API key as the repository secret `FRED_API_KEY` for a backup route to FRED data.

Don't edit `index.html` directly. Edit `src/template.html` or the data files, then run `python3 scripts/build.py`.
