# Competitor Analysis Workflow

## Objective
Produce a branded, AI-generated PDF competitor intelligence report for MRS Electronic GmbH & Co. KG. The report covers competitor discovery, deep website research, financial data, reviews, and strategic analysis — all formatted with MRS Electronic's brand colors, typography, and logo.

---

## Prerequisites Checklist

Before running any step, verify all of these are in place:

- [ ] **`ANTHROPIC_API_KEY`** set in `.env`
- [ ] **`TAVILY_API_KEY`** set in `.env`
- [ ] **`brand/logo.png`** — your company logo (PNG format)
- [ ] **`brand/brand_guidelines.png`** — your brand guidelines image (PNG format)
- [ ] **Python dependencies installed** (see Step 0)
- [ ] **WeasyPrint GTK installed** (Windows only — see Step 0)

---

## Step 0 — One-Time Setup

Install Python dependencies:
```bash
pip install anthropic tavily-python requests beautifulsoup4 weasyprint python-dotenv Pillow matplotlib
```

**Windows only — install GTK runtime for WeasyPrint:**
Download and run the installer from:
https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer

Then restart your terminal before running the workflow.

---

## Execution Order

### Step 1 — Extract Brand Configuration
```bash
python tools/extract_brand.py
```
**What it does:** Reads `brand/brand_guidelines.png` using Claude vision. Extracts primary colors, secondary colors, accent color, fonts, and style notes. Writes `brand/brand_config.json`.

**Verify:** `brand/brand_config.json` exists and contains a valid `primary_color` hex string.

**If it fails:**
- If `brand_guidelines.png` is missing → place it in the `brand/` folder and rerun
- If Claude returns invalid JSON → it will retry automatically; raw response saved to `.tmp/brand_extraction_raw.txt` if both attempts fail
- If file is missing entirely → default MRS Electronic config (navy blue `#003366`) is used

---

### Step 2 — Discover Competitors
```bash
python tools/search_competitors.py
```
**What it does:** Runs 7 targeted Tavily searches (vehicle electronics, CAN bus, ECU manufacturers, etc.). Deduplicates by domain, filters out non-company pages. Saves list of competitor companies with names and URLs.

**Verify:** `.tmp/competitors.json` exists with 8+ entries, each having `name`, `url`, `domain`.

**If it fails:**
- `TAVILY_API_KEY not found` → add key to `.env` file
- Fewer than expected competitors → the 7 queries may not have matched much; you can add a competitor manually by editing `.tmp/competitors.json` and adding an entry: `{"name": "Company", "url": "https://...", "domain": "...", "snippet": ""}`

---

### Step 3, 4, 5 — Data Collection (run in any order, independent of each other)

#### Step 3 — Scrape Competitor Websites
```bash
python tools/scrape_site.py
```
**What it does:** For each competitor, scrapes homepage + `/about`, `/products`, `/services`, `/solutions`, `/pricing`, `/contact`. Extracts headings, descriptions, social links. Respects a 1.5s polite delay between requests.

**Verify:** `.tmp/scraped/` folder contains one `.txt` file per competitor, each with content (>500 bytes typically).

**If it fails:**
- Some `.txt` files are very small (stub files) → that competitor's site was blocked. Analysis will still work but with less data.
- Total failure on a site → stub file is written automatically so the pipeline continues.

#### Step 4 — Search for Reviews
```bash
python tools/search_reviews.py
```
**What it does:** For each competitor, runs 3 Tavily queries targeting G2, Trustpilot, Capterra, Reddit, and general customer feedback.

**Verify:** `.tmp/reviews/` folder contains one `.json` file per competitor. Empty `review_results` arrays are normal for B2B industrial companies with low review presence.

#### Step 5 — Search for Financial Data
```bash
python tools/search_financials.py
```
**What it does:** For each competitor, runs 4 Tavily queries seeking revenue, profit, employee count, and financial reports (including German Bundesanzeiger filings). Raw snippets saved — Claude parses the numbers in the next step.

**Verify:** `.tmp/financials.json` exists. Empty results are normal — most competitors are private German GmbHs that don't publish detailed financials.

---

### Step 6 — AI Analysis
```bash
python tools/analyze_competitors.py
```
**What it does:** Loads all scraped text, reviews, and financial snippets. Sends everything to Claude (`claude-sonnet-4-6`) with MRS Electronic's business profile as context. Receives structured JSON covering per-competitor intelligence, feature matrix, opportunities, threats, and executive summary.

**Verify:** `.tmp/analysis.json` exists. Quick check:
```bash
python -c "import json; d=json.load(open('.tmp/analysis.json')); print(len(d['competitors']), 'competitors')"
```

**If it fails:**
- Invalid JSON response → script retries automatically with stricter prompt. If both fail, raw response is saved to `.tmp/analysis_raw.txt`. Open it, extract the JSON manually, and save as `.tmp/analysis.json`.
- Context too large → script truncates proportionally and logs how much was cut. If critical data is missing, reduce the competitor list by editing `.tmp/competitors.json` and rerunning.

---

### Step 7 — Generate Growth Chart
```bash
python tools/generate_chart.py
```
**What it does:** Reads financial data from `analysis.json`. Generates a branded matplotlib chart (revenue line chart + employee count bar chart) using your brand colors. Outputs a high-resolution PNG.

**Verify:** `.tmp/growth_chart.png` exists and opens correctly. If fewer than 2 competitors have financial data, a placeholder PNG is generated (this is expected for private companies).

---

### Step 8 — Generate Branded PDF
```bash
python tools/generate_pdf.py
```
**What it does:** Assembles the full HTML report using your brand config, logo, and analysis data. Renders to PDF via WeasyPrint.

**Verify:** `competitor_analysis_report.pdf` exists in the project root. Open it and check:
- Cover page shows your logo and brand colors
- Growth chart appears on page 4
- Each competitor has a profile section
- Feature matrix table is present
- Strategic opportunities and threats sections are present

**If WeasyPrint fails on Windows:**
- Ensure GTK runtime is installed (see Step 0)
- If GTK is installed but still fails, restart your terminal and try again
- Debug: open `.tmp/report_debug.html` in a browser to check the HTML layout

---

## How to Rerun

| Scenario | Steps to rerun |
|---|---|
| New brand assets | Steps 1, 8 |
| Add/remove competitors manually | Edit `.tmp/competitors.json`, then Steps 3-8 |
| Re-scrape (sites updated) | Steps 3, 6, 7, 8 |
| Rerun full analysis only | Steps 6, 7, 8 |
| Regenerate PDF only | Step 8 |

---

## Common Errors and Fixes

| Error | Cause | Fix |
|---|---|---|
| `TAVILY_API_KEY not found` | Missing env var | Add `TAVILY_API_KEY=your_key` to `.env` |
| `ANTHROPIC_API_KEY not found` | Missing env var | Add `ANTHROPIC_API_KEY=your_key` to `.env` |
| `brand_guidelines.png not found` | Missing file | Place PNG in `brand/` folder |
| WeasyPrint `OSError: cannot load library 'gobject-2.0-0'` | GTK not installed | Install GTK runtime (Step 0) |
| Analysis JSON parse fails | Claude returned non-JSON | Check `.tmp/analysis_raw.txt`, fix JSON manually |
| Very few competitors found | Queries too narrow | Add competitors manually to `.tmp/competitors.json` |
| Scraped files very small | Sites blocked scraper | Acceptable — Claude analyzes available data |
| PDF has no logo | `brand/logo.png` missing | Place logo PNG in `brand/` folder and rerun Step 8 |

---

## Output

**Final deliverable:** `competitor_analysis_report.pdf` in the project root.

**Intermediate files** (all in `.tmp/`, safe to delete and regenerate):
- `.tmp/competitors.json`
- `.tmp/scraped/*.txt`
- `.tmp/reviews/*.json`
- `.tmp/financials.json`
- `.tmp/analysis.json`
- `.tmp/growth_chart.png`
- `.tmp/report_debug.html`

---

## Notes on Financial Data Availability

Most direct competitors to MRS Electronic are privately held German GmbH or GmbH & Co. KG companies. German law requires annual financial filings (Bundesanzeiger), but:
- Detailed P&L statements are often minimal or unavailable in machine-readable form
- Revenue estimates sometimes appear in trade press, Crunchbase, or LinkedIn
- Employee counts are more commonly available via LinkedIn company pages

**Expectation:** The growth chart will typically show data for 1-3 competitors at most. Competitors with no data appear as empty entries in the chart with a "no data" note. This is not a bug — it reflects the reality of this market segment.
