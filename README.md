# Competitor Intelligence Agent

An end-to-end agentic pipeline that researches competitors, analyzes them with AI, and produces a branded PDF report — fully automated from a single business profile.

Built on the **WAT framework** (Workflows · Agents · Tools): the agent reads workflow instructions, makes decisions, and delegates execution to deterministic Python scripts.

---

## What It Produces

A multi-section branded PDF report (`competitor_analysis_report.pdf`) containing:

1. Company overview (MRS Electronic)
2. Executive summary
3. Competitor growth chart (revenue + headcount)
4. Individual competitor profiles with radar charts
5. Feature comparison matrix
6. Strategic opportunities & threats
7. Source appendix

---

## Architecture

```
business_profile.md     ← Who you are (input)
brand/                  ← Logo + brand guidelines (input)
workflows/              ← SOP instructions for the agent
tools/                  ← Python scripts that do the actual work
.tmp/                   ← Intermediate files (auto-generated, safe to delete)
competitor_analysis_report.pdf  ← Final output
```

---

## The Pipeline — Step by Step

### Step 1 · `extract_brand.py`

**What:** Reads `brand/brand guidelines.png` using GPT-4.1-nano vision. Extracts all design tokens (colors, fonts, style notes).

**Input:** `brand/brand guidelines.png`, `brand/logo.jpg`

**Output:** `brand/brand_config.json`

**Why it exists:** Every downstream tool reads `brand_config.json` to apply your brand colors and fonts. Running this once means the whole report is automatically on-brand without manual configuration.

---

### Step 2 · `search_competitors.py`

**What:** Runs 7 targeted web searches via the Tavily API to discover competitor companies. Filters out social networks, job boards, and distributors. Deduplicates by domain.

**Input:** Hardcoded search queries (vehicle electronics, CAN bus, ECU manufacturers, etc.)

**Output:** `.tmp/competitors.json` — list of competitor companies with name, URL, and domain

**Why it exists:** Competitor discovery is a search problem, not a reasoning problem. Tavily returns real search results; the script filters noise so the AI only sees actual companies.

---

### Step 3 · `scrape_site.py`

**What:** For each competitor discovered in Step 2, visits their website and scrapes up to 9 pages: homepage, `/about`, `/products`, `/services`, `/solutions`, `/pricing`, `/contact`, etc. Strips navigation, footers, and scripts. Extracts clean text and social media links.

**Input:** `.tmp/competitors.json`

**Output:** `.tmp/scraped/{domain}.txt` — one file per competitor

**Why it exists:** The AI analysis in Step 6 needs actual content from competitor websites to produce meaningful intelligence. This script handles the HTTP requests, bot-blocking, SSL errors, and encoding issues so the AI receives clean, structured text.

---

### Step 4 · `search_reviews.py`

**What:** For each competitor, runs 3 Tavily searches targeting G2, Trustpilot, Capterra, Reddit, and general customer feedback. Saves raw search snippets.

**Input:** `.tmp/competitors.json`

**Output:** `.tmp/reviews/{domain}.json` — one file per competitor

**Why it exists:** Review sentiment is a key intelligence signal. B2B industrial companies rarely have formal review listings, so this searches broadly and saves whatever is available for the AI to interpret.

---

### Step 5 · `search_financials.py`

**What:** For each competitor, runs 4 Tavily searches targeting annual revenue, profit, employee counts, and financial filings (including German Bundesanzeiger). Saves raw snippets — the AI extracts actual numbers in the next step.

**Input:** `.tmp/competitors.json`

**Output:** `.tmp/financials.json`

**Why it exists:** Separating data collection (this step) from data interpretation (Step 6) keeps each script focused. The AI is better at extracting numbers from messy text than a regex script would be. Empty results are normal — most competitors are private German GmbHs.

> Steps 3, 4, and 5 are independent of each other and can be run in any order.

---

### Step 6 · `analyze_competitors.py`

**What:** The core AI step. Loads all scraped text, reviews, financials, and your `business_profile.md`. Sends everything to GPT-4.1-nano in two batches (to stay within token limits). Receives structured JSON covering:

- Per-competitor profile (positioning, products, markets, differentiators, financials, threat level)
- Feature comparison matrix
- Strategic opportunities MRS could exploit
- Threats to watch
- Executive summary

**Input:** `.tmp/competitors.json`, `.tmp/scraped/*.txt`, `.tmp/reviews/*.json`, `.tmp/financials.json`, `business_profile.md`

**Output:** `.tmp/analysis.json`

**Why it exists:** This is the reasoning step — the only place where AI judgment is applied. Everything before this step is deterministic data collection. Everything after is deterministic rendering. Isolating AI reasoning here makes the system easier to debug and rerun selectively.

---

### Step 7 · `generate_chart.py`

**What:** Reads financial data from `analysis.json`. Generates a branded matplotlib chart with two subplots: a revenue line chart and an employee count bar chart. Uses your brand colors. Dashed lines indicate low-confidence data.

**Input:** `.tmp/analysis.json`, `brand/brand_config.json`

**Output:** `.tmp/growth_chart.png`

**Why it exists:** Charts are deterministic — given numbers, produce a visualization. This is exactly the kind of task that should not go through AI. matplotlib is fast, consistent, and testable.

---

### Step 8 · `generate_competitor_charts.py`

**What:** For each competitor, generates a 6-column bar chart scoring them across: Product Range, Market Breadth, Geographic Reach, Web & SEO, Digital Presence, and Threat Level. Scores are normalized 0–10 against the full competitor set.

**Input:** `.tmp/analysis.json`, `brand/brand_config.json`

**Output:** `.tmp/charts/{slug}.png` — one chart per competitor

**See:** [chart.md](chart.md) for a full explanation of what each column means.

---

### Step 9 · `generate_pdf.py`

**What:** Assembles everything into a full HTML document and renders it to PDF using **WeasyPrint**. Embeds logo and all chart images as **base64**. Applies all brand colors, fonts, and layout. Produces the final deliverable.

**Input:** `brand/brand_config.json`, `brand/logo.jpg`, `.tmp/analysis.json`, `.tmp/growth_chart.png`, `.tmp/charts/*.png`

**Output:** `competitor_analysis_report.pdf`

**Debug:** If the PDF looks wrong, open `.tmp/report_debug.html` in a browser to inspect the layout directly.

---

## Data Flow Diagram

```
business_profile.md ──────────────────────────────────────┐
                                                           │
brand guidelines ──→ extract_brand.py ──→ brand_config.json ──→ generate_pdf.py
                                                           │          ↑
search_competitors.py ──→ competitors.json ─┬─→ scrape_site.py ──→ scraped/     │
                                            ├─→ search_reviews.py ──→ reviews/   │
                                            └─→ search_financials.py ──→ financials.json
                                                           │
                                                           ↓
                                                  analyze_competitors.py
                                                           │
                                                           ↓
                                                     analysis.json
                                                           │
                                          ┌────────────────┼────────────────┐
                                          ↓                ↓                ↓
                                  generate_chart.py  generate_competitor_charts.py
                                          │                │
                                          ↓                ↓
                                  growth_chart.png   charts/*.png
                                          │                │
                                          └────────┬───────┘
                                                   ↓
                                           generate_pdf.py
                                                   │
                                                   ↓
                                  competitor_analysis_report.pdf
```

---

## Setup

### 1. Install dependencies

```bash
pip install openai tavily-python requests beautifulsoup4 weasyprint python-dotenv matplotlib numpy
```

### 2. Windows only — install GTK for WeasyPrint

Download and run the installer from:
`https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer`

Restart your terminal after installation.

### 3. Create `.env` file

```
OPENAI_API_KEY=your_openai_key
TAVILY_API_KEY=your_tavily_key
```

### 4. Add brand assets

```
brand/logo.jpg              ← your company logo
brand/brand guidelines.png  ← your brand guidelines image
```

---

## Running the Full Pipeline

```bash
python tools/extract_brand.py
python tools/search_competitors.py
python tools/scrape_site.py
python tools/search_reviews.py
python tools/search_financials.py
python tools/analyze_competitors.py
python tools/generate_chart.py
python tools/generate_competitor_charts.py
python tools/generate_pdf.py
```

---

## Partial Reruns

| Scenario               | Steps to rerun                                          |
| ---------------------- | ------------------------------------------------------- |
| New brand assets       | `extract_brand.py` → `generate_pdf.py`                  |
| Add/remove competitors | Edit `.tmp/competitors.json` → Steps 3–9                |
| Re-scrape websites     | `scrape_site.py` → `analyze_competitors.py` → Steps 7–9 |
| Rerun AI analysis only | `analyze_competitors.py` → Steps 7–9                    |
| Regenerate PDF only    | `generate_pdf.py`                                       |

---

## Key Files Reference

| File                               | Purpose                                                              |
| ---------------------------------- | -------------------------------------------------------------------- |
| `business_profile.md`              | Describes MRS Electronic — used as context for AI analysis           |
| `brand/brand_config.json`          | Extracted brand tokens (colors, fonts) — auto-generated              |
| `.tmp/competitors.json`            | Discovered competitor list — can be edited manually                  |
| `.tmp/analysis.json`               | Full AI analysis output — the data source for all charts and the PDF |
| `.tmp/report_debug.html`           | HTML version of the report — open in browser to debug layout issues  |
| `workflows/competitor_analysis.md` | Full SOP with error handling guidance                                |
| `chart.md`                         | Explanation of what each column in the competitor charts means       |

---

## Common Errors

| Error                                      | Cause                    | Fix                                             |
| ------------------------------------------ | ------------------------ | ----------------------------------------------- |
| `TAVILY_API_KEY not found`                 | Missing env var          | Add key to `.env`                               |
| `OPENAI_API_KEY not found`                 | Missing env var          | Add key to `.env`                               |
| `brand guidelines.png not found`           | Missing file             | Place PNG in `brand/` folder                    |
| WeasyPrint `cannot load library 'gobject'` | GTK not installed        | Install GTK runtime (see Setup)                 |
| Very few competitors found                 | Queries too narrow       | Add entries manually to `.tmp/competitors.json` |
| Scraped files are very small               | Site blocked the scraper | Normal — AI analyzes what's available           |
| Growth chart is a placeholder              | No financial data found  | Normal for private German GmbHs                 |
