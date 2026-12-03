"""SourceLine — a verifiable data-story workbench for data journalism.

Takes a dated numeric series (CSV: date,value,preliminary) plus a named public
source, and produces:
  * a findings dict (levels, change, trend, largest moves, outliers),
  * an inline-SVG line chart (no dependencies, no JavaScript),
  * a standalone HTML report with findings, chart, methodology note and
    source citations — every number traceable to a source row,
  * a machine-readable findings JSON.

Stdlib only. Built for the NORC Fact Forward Awards 2027, Breakthrough Award:
a tool that helps journalists report on/with public data and shows its work.

Usage:
    python3 -m src.sourceline --csv demo/mi_unemployment.csv \\
        --title "Michigan unemployment rate" \\
        --source "U.S. Bureau of Labor Statistics, Local Area Unemployment Statistics (LAUS), series LASST260000000000003" \\
        --source-url "https://api.bls.gov/publicAPI/v1/timeseries/data/LASST260000000000003" \\
        --out out/mi_unemployment
"""

import argparse
import csv
import html
import json
import math
import os
import sys


def load_series_with_skips(csv_path):
    """Load a dated series. Returns (rows, skipped).

    Rows: [{'date': 'YYYY-MM', 'value': float, 'preliminary': bool}] sorted
    by date. Skipped: [{'date': str, 'reason': str}] for source rows whose
    value is missing (BLS uses '-' for unpublished months, e.g. Oct 2025
    during the federal shutdown). Skipped rows are omitted, never imputed.
    Raises ValueError on empty files, missing columns, or non-numeric,
    non-missing values.
    """
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or "date" not in reader.fieldnames \
                or "value" not in reader.fieldnames:
            raise ValueError(f"{csv_path}: expected columns 'date' and 'value'")
        rows, skipped = [], []
        for i, raw in enumerate(reader, start=2):
            date = (raw.get("date") or "").strip()
            val = (raw.get("value") or "").strip()
            if not date:
                raise ValueError(f"{csv_path} line {i}: missing date")
            if val in ("", "-"):
                skipped.append({"date": date,
                                "reason": "missing in source (BLS '-' placeholder)"})
                continue
            try:
                value = float(val)
            except (TypeError, ValueError):
                raise ValueError(f"{csv_path} line {i}: non-numeric value {val!r}")
            if math.isnan(value) or math.isinf(value):
                raise ValueError(f"{csv_path} line {i}: non-finite value {val!r}")
            prelim = (raw.get("preliminary") or "").strip().lower() in ("yes", "true", "1", "p")
            rows.append({"date": date, "value": value, "preliminary": prelim})
    if not rows:
        raise ValueError(f"{csv_path}: no data rows")
    rows.sort(key=lambda r: r["date"])
    return rows, skipped


def load_series(csv_path):
    """Load a dated series. Returns a list of dicts sorted by date.

    Each row: {'date': 'YYYY-MM', 'value': float, 'preliminary': bool}.
    Source rows with a missing value are skipped (see load_series_with_skips).
    Raises ValueError on empty files, missing columns, or non-numeric values.
    """
    rows, _ = load_series_with_skips(csv_path)
    return rows


def _linregress(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    slope = num / den if den else 0.0
    intercept = my - slope * mx
    return slope, intercept


def analyze(rows, skipped=None):
    """Compute findings for a loaded series. All figures derive from `rows`."""
    values = [r["value"] for r in rows]
    n = len(values)
    first, last = rows[0], rows[-1]
    change_pp = last["value"] - first["value"]
    change_pct = (change_pp / first["value"] * 100.0) if first["value"] else 0.0
    slope, _ = _linregress(list(range(n)), values)
    mean = sum(values) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / n) if n > 1 else 0.0
    # Largest month-to-month moves (signed, in points).
    moves = []
    for a, b in zip(rows, rows[1:]):
        moves.append({"from": a["date"], "to": b["date"],
                      "delta": round(b["value"] - a["value"], 4)})
    moves_sorted = sorted(moves, key=lambda m: abs(m["delta"]), reverse=True)
    outliers = [r for r in rows if sd and abs(r["value"] - mean) > 2 * sd]
    return {
        "n": n,
        "first_date": first["date"],
        "last_date": last["date"],
        "first_value": first["value"],
        "last_value": last["value"],
        "last_preliminary": last["preliminary"],
        "min_value": min(values),
        "max_value": max(values),
        "mean": round(mean, 4),
        "change_pp": round(change_pp, 4),
        "change_pct": round(change_pct, 2),
        "trend_per_month": round(slope, 4),
        "trend_direction": "rising" if slope > 0.005 else ("falling" if slope < -0.005 else "flat"),
        "largest_moves": moves_sorted[:3],
        "outliers": [{"date": r["date"], "value": r["value"]} for r in outliers],
        "skipped": list(skipped or []),
        "n_skipped": len(skipped or []),
    }


def svg_chart(rows, title, width=720, height=300):
    """Inline SVG line chart. Returns an SVG string; no JS, no external assets."""
    values = [r["value"] for r in rows]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.1 or 0.5
    lo -= pad
    hi += pad
    left, right, top, bottom = 52, 12, 24, 30
    n = len(rows)
    xs = [left + (width - left - right) * i / (n - 1) for i in range(n)] if n > 1 else [left]
    ys = [top + (height - top - bottom) * (1 - (v - lo) / (hi - lo)) for v in values]
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    ticks = [lo, (lo + hi) / 2, hi]
    grid = ""
    for t in ticks:
        y = top + (height - top - bottom) * (1 - (t - lo) / (hi - lo))
        grid += (f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" '
                 f'stroke="#ddd" stroke-width="1"/>'
                 f'<text x="{left - 6}" y="{y + 4:.1f}" font-size="11" '
                 f'text-anchor="end" fill="#555">{t:.1f}</text>')
    labels = (f'<text x="{xs[0]:.1f}" y="{height - 8}" font-size="11" fill="#555">'
              f'{html.escape(rows[0]["date"])}</text>'
              f'<text x="{xs[-1]:.1f}" y="{height - 8}" font-size="11" fill="#555" '
              f'text-anchor="end">{html.escape(rows[-1]["date"])}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{html.escape(title)} line chart">'
            f'<text x="{width // 2}" y="14" font-size="13" text-anchor="middle" '
            f'fill="#222">{html.escape(title)}</text>'
            f"{grid}<polyline points=\"{points}\" fill=\"none\" stroke=\"#1a5fb4\" "
            f'stroke-width="2"/>'
            f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="4" fill="#1a5fb4"/>'
            f"{labels}</svg>")


def render_report(title, source, source_url, retrieved, rows, findings):
    """Standalone HTML report: findings + chart + methodology + citations."""
    chart = svg_chart(rows, title)
    f = findings
    prelim = " (preliminary)" if f["last_preliminary"] else ""
    gap_note = ""
    if f.get("n_skipped"):
        gap_dates = ", ".join(s["date"] for s in f["skipped"])
        gap_note = (f"<li>Data gaps: {f['n_skipped']} month(s) missing in the source "
                    f"({html.escape(gap_dates)}) — omitted, not estimated.</li>")
    moves = "".join(
        f"<li>{m['from']} → {m['to']}: {m['delta']:+.2f} points</li>"
        for m in f["largest_moves"])
    outliers = "".join(
        f"<li>{o['date']}: {o['value']}</li>" for o in f["outliers"]) or "<li>None</li>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)} — SourceLine report</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:2em auto;
padding:0 1em;color:#222}} h1{{font-size:1.4em}} .num{{font-variant-numeric:tabular-nums}}
table{{border-collapse:collapse}} td,th{{border:1px solid #ccc;padding:.3em .6em;text-align:left}}
.mono{{font-family:ui-monospace,monospace;font-size:.9em}}</style></head>
<body>
<h1>{html.escape(title)}</h1>
<p>Generated by <strong>SourceLine</strong>, a verifiable data-story workbench.
Every figure below is computed from the source rows listed in the methodology.</p>
<h2>Findings</h2>
<ul class="num">
<li>Latest value: <strong>{f['last_value']}</strong> ({html.escape(f['last_date'])}{prelim})</li>
<li>Change over the period ({html.escape(f['first_date'])} → {html.escape(f['last_date'])}):
<strong>{f['change_pp']:+.2f} points ({f['change_pct']:+.2f}%)</strong></li>
<li>Trend: <strong>{f['trend_direction']}</strong>, {f['trend_per_month']:+.4f} points per month (least-squares fit)</li>
<li>Range: {f['min_value']} – {f['max_value']}; mean {f['mean']} across {f['n']} monthly observations</li>
{gap_note}
</ul>
<h3>Largest month-to-month moves</h3>
<ul class="num">{moves}</ul>
<h3>Outliers (&gt; 2σ from the mean)</h3>
<ul class="num">{outliers}</ul>
<h2>Chart</h2>
{chart}
<h2>Methodology</h2>
<p>Source data were retrieved {html.escape(retrieved)} from the public source below
and stored as dated monthly observations. No values were edited, imputed, or
estimated; months missing in the source are listed as data gaps above and
omitted from all calculations. The trend is an ordinary least-squares fit of value against month
index. Outliers are observations more than two standard deviations from the
series mean. The most recent observation is flagged preliminary when the source
marks it so. AI assistance was used to write the analysis code; every number in
this report is computed from the source rows, and the code is open for inspection.</p>
<h2>Source</h2>
<p class="mono">{html.escape(source)}<br>
<a href="{html.escape(source_url)}">{html.escape(source_url)}</a><br>
Retrieved {html.escape(retrieved)} · {f['n']} rows · {html.escape(f['first_date'])} – {html.escape(f['last_date'])}</p>
</body></html>
"""


def build(csv_path, title, source, source_url, retrieved, out_prefix):
    rows, skipped = load_series_with_skips(csv_path)
    findings = analyze(rows, skipped)
    report = render_report(title, source, source_url, retrieved, rows, findings)
    os.makedirs(os.path.dirname(out_prefix) or ".", exist_ok=True)
    html_path = out_prefix + ".html"
    json_path = out_prefix + ".findings.json"
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(report)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump({"title": title, "source": source, "source_url": source_url,
                   "retrieved": retrieved, "findings": findings}, fh, indent=2)
    return html_path, json_path, findings


def main(argv=None):
    p = argparse.ArgumentParser(description="SourceLine: verifiable data-story workbench")
    p.add_argument("--csv", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--source-url", required=True)
    p.add_argument("--retrieved", default="2026-12-02")
    p.add_argument("--out", required=True, help="output prefix, e.g. out/mi_unemployment")
    args = p.parse_args(argv)
    html_path, json_path, f = build(args.csv, args.title, args.source,
                                   args.source_url, args.retrieved, args.out)
    print(f"report: {html_path}")
    print(f"findings: {json_path}")
    print(f"latest {f['last_value']} ({f['last_date']}), change "
          f"{f['change_pp']:+.2f} points, trend {f['trend_direction']} "
          f"({f['trend_per_month']:+.4f}/mo), n={f['n']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
