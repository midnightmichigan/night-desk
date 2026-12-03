# SourceLine

A verifiable data-story workbench for data journalism. Free and open source
(MIT). Launched December 2026 by Dakota McCall / The Night Desk.

SourceLine turns a public dataset into a verified data story: it ingests a
dated series, computes change, trend, largest moves and outliers, draws a
chart, and publishes a standalone report where **every number traces to a
source row** — with missing data disclosed and never imputed, and preliminary
figures flagged as preliminary.

- **Tool:** [`sourceline.py`](sourceline.py) — stdlib-only Python, no
  dependencies, no accounts, no paid software.
- **Demo reports (real data):**
  - [Michigan unemployment rate, Jan 2024 – Oct 2026](demo/mi-unemployment.html)
    ([findings JSON](demo/mi-unemployment.findings.json),
    [source CSV](demo/mi-unemployment.csv))
  - [U.S. national unemployment rate (U-3), Jan 2024 – Oct 2026](demo/us-unemployment.html)
    ([findings JSON](demo/us-unemployment.findings.json),
    [source CSV](demo/us-unemployment.csv))
- **Live site:** https://midnightmichigan.github.io/night-desk/sourceline/

## How it works

```
python3 sourceline.py --csv demo/mi-unemployment.csv \
    --title "Michigan unemployment rate" \
    --source "U.S. Bureau of Labor Statistics, Local Area Unemployment Statistics (LAUS), series LASST260000000000003" \
    --source-url "https://api.bls.gov/publicAPI/v1/timeseries/data/LASST260000000000003" \
    --out demo/mi-unemployment
```

Input: a CSV of dated observations (`date,value,preliminary`).
Output: a findings dict, a dependency-free inline-SVG chart, a standalone
HTML report (findings + chart + methodology + source citations), and a
machine-readable findings JSON.

## Method

- Change, trend (least-squares fit), largest month-to-month moves, and
  outliers (> 2σ from the mean) are computed from the source rows.
- Months missing in the source are listed as data gaps — omitted, never
  estimated. Preliminary values are labelled preliminary.
- No values are edited, imputed, or estimated at any step.

## Data sources (demos)

Both demo CSVs were pulled live from the U.S. Bureau of Labor Statistics
public API (v1, no key required) on 2026-12-02 and stored unedited.

- Michigan unemployment rate, seasonally adjusted, monthly, Jan 2024 –
  Oct 2026: BLS Local Area Unemployment Statistics (LAUS), series
  LASST260000000000003. Oct 2025 is missing at BLS (federal shutdown);
  Oct 2026 is preliminary.
- U.S. national unemployment rate (U-3), monthly, same window: BLS Current
  Population Survey, series LNS14000000.

## AI disclosure

SourceLine was built with AI assistance (code, tests, and report text were
produced by an AI assistant working from the author's brief). Every figure in
its reports is computed deterministically from the cited public source rows,
so the work can be checked without trusting the author or the AI: the source
CSV, the findings JSON, and the method are all published alongside each
report.

## License

MIT — see [LICENSE](LICENSE).
