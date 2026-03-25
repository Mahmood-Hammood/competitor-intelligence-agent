"""
generate_pdf.py
Generates a branded PDF competitor analysis report using WeasyPrint.
Reads: brand/brand_config.json, brand/logo.jpg, .tmp/analysis.json,
       .tmp/growth_chart.png, .tmp/charts/<slug>.png
Outputs: competitor_analysis_report.pdf
"""

import json
import base64
import re
import sys
from pathlib import Path
from datetime import date
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
BRAND_DIR = BASE_DIR / "brand"
CHARTS_DIR = TMP_DIR / "charts"

ANALYSIS_PATH = TMP_DIR / "analysis.json"
BRAND_CONFIG_PATH = BRAND_DIR / "brand_config.json"
LOGO_PATH = BRAND_DIR / "logo.jpg"
CHART_PATH = TMP_DIR / "growth_chart.png"
OUTPUT_PATH = BASE_DIR / "competitor_analysis_report.pdf"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")

DEFAULT_BRAND = {
    "primary_color": "#003366",
    "secondary_colors": ["#0055A4"],
    "accent_color": "#FF6600",
    "background_color": "#FFFFFF",
    "text_color": "#1A1A1A",
    "heading_font": "Arial",
    "body_font": "Arial",
}


def load_brand() -> dict:
    if BRAND_CONFIG_PATH.exists():
        config = json.loads(BRAND_CONFIG_PATH.read_text(encoding="utf-8"))
        return {**DEFAULT_BRAND, **{k: v for k, v in config.items() if v}}
    print("WARNING brand_config.json not found. Using default brand colors.")
    return DEFAULT_BRAND


def encode_image(path: Path) -> str | None:
    if not path.exists():
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def font_url(font_name: str) -> str:
    """Convert font name to Google Fonts URL parameter."""
    return font_name.replace(" ", "+")


def threat_color(level: str) -> str:
    level = (level or "").split()[0].lower()
    return {"high": "#dc2626", "medium": "#d97706", "low": "#16a34a"}.get(level, "#6b7280")


def confidence_color(level: str) -> str:
    level = (level or "").lower()
    return {"high": "#16a34a", "medium": "#d97706", "low": "#dc2626", "none": "#6b7280"}.get(level, "#6b7280")


def checkmark(value) -> str:
    if value is True:
        return '<span class="check">OK</span>'
    elif value is False:
        return '<span class="cross">X</span>'
    return '<span class="unknown">–</span>'


def format_list(items: list) -> str:
    if not items:
        return "<em>None identified</em>"
    return "<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"


def format_financial_value(value, currency: str = "") -> str:
    if value is None:
        return "–"
    symbol = "€" if "EUR" in (currency or "").upper() else "$"
    try:
        v = float(value)
        if v >= 1_000_000:
            return f"{symbol}{v/1_000_000:.1f}M"
        elif v >= 1_000:
            return f"{symbol}{v/1_000:.0f}K"
        return f"{symbol}{v:.0f}"
    except (TypeError, ValueError):
        return str(value)


def build_html(analysis: dict, brand: dict, logo_b64: str | None, chart_b64: str | None) -> str:
    competitors = analysis.get("competitors", [])
    feature_matrix = analysis.get("feature_matrix", {})
    features = feature_matrix.get("features", [])
    gaps = analysis.get("gaps_mrs_could_exploit", [])
    threats = analysis.get("threats_to_watch", [])
    summary = analysis.get("executive_summary", "")
    analysis_date = analysis.get("analysis_date", date.today().isoformat())

    primary = brand["primary_color"]
    accent = brand.get("accent_color") or "#FF6600"
    bg = brand["background_color"]
    text = brand["text_color"]
    secondary = (brand.get("secondary_colors") or ["#0055A4"])[0]
    heading_font = brand.get("heading_font", "Arial")
    body_font = brand.get("body_font", "Arial")

    logo_html = (
        f'<img src="data:image/jpeg;base64,{logo_b64}" class="logo" alt="Company Logo">'
        if logo_b64 else '<div class="logo-placeholder">MRS Electronic</div>'
    )

    chart_html = (
        f'<img src="data:image/png;base64,{chart_b64}" class="chart-image" alt="Competitor Growth Chart">'
        if chart_b64 else '<p class="no-data"><em>Growth chart not available. Run generate_chart.py first.</em></p>'
    )

    # Build Table of Contents
    toc_items = [
        ("1", "MRS Electronic — Company Overview"),
        ("2", "Executive Summary"),
        ("3", "Competitor Growth Analysis"),
        ("4", "Competitor Profiles"),
        ("5", "Feature Comparison Matrix"),
        ("6", "Strategic Intelligence"),
        ("7", "Appendix — Sources"),
    ]
    toc_html = "\n".join(
        f'<div class="toc-item"><span class="toc-num">{num}.</span><span class="toc-title">{title}</span></div>'
        for num, title in toc_items
    )

    # Build competitor profile cards
    profile_cards = []
    for comp in competitors:
        name = comp.get("name", "Unknown")
        domain = comp.get("domain", "")
        positioning = comp.get("positioning", "")
        products = comp.get("products_services", [])
        pricing = comp.get("pricing_signals", "Not publicly disclosed")
        markets = comp.get("target_markets", [])
        geo = comp.get("geographic_reach", [])
        differentiators = comp.get("differentiators", [])
        web_seo = comp.get("web_seo_quality", "")
        social = comp.get("social_presence", {})
        reviews = comp.get("review_sentiment", "No data")
        threat = comp.get("threat_level_to_mrs", "Unknown")
        fin = comp.get("financials", {})
        threat_lvl = threat.split()[0] if threat else "Unknown"

        # Social links
        social_links_html = ""
        for platform in ["linkedin", "twitter", "facebook", "youtube"]:
            url = social.get(platform)
            if url:
                social_links_html += f'<a href="{url}" class="social-link">{platform.capitalize()}</a> '

        # Financial snapshot
        fin = fin or {}
        rev = fin.get("revenue_by_year") or {}
        emp = fin.get("employees_by_year") or {}
        currency = fin.get("currency", "EUR")
        conf = fin.get("data_confidence", "None")
        latest_rev = next((format_financial_value(rev[y], currency) for y in ["2024", "2023", "2022", "2021"] if rev.get(y)), "N/A")
        latest_emp = next((str(emp[y]) for y in ["2024", "2023", "2022", "2021"] if emp.get(y)), "N/A")

        # Load per-competitor radar chart
        slug = slugify(name)
        radar_path = CHARTS_DIR / f"{slug}.png"
        radar_b64 = encode_image(radar_path)
        radar_html = (
            f'<img src="data:image/png;base64,{radar_b64}" class="radar-chart" alt="Competitive profile radar for {name}">'
            if radar_b64 else '<p class="no-data"><em>Radar chart not available. Run generate_competitor_charts.py first.</em></p>'
        )

        card = f"""
        <div class="competitor-card">
            <!-- ══ PAGE 1 of 2 ══ -->
            <div class="card-header">
                <div class="card-title-row">
                    <h3 class="comp-name">{name}</h3>
                    <span class="threat-badge" style="background:{threat_color(threat_lvl)};">
                        {threat_lvl.upper()} THREAT
                    </span>
                </div>
                <div class="comp-domain"><a href="https://{domain}" style="color:rgba(255,255,255,0.7);">{domain}</a></div>
            </div>

            <div class="card-body">
                <!-- Positioning callout -->
                <div class="card-section positioning-block">
                    <h4 style="border-bottom:none; margin-bottom:8px;">Market Positioning</h4>
                    <p style="font-size:11.5pt; line-height:1.75;">{positioning}</p>
                </div>

                <!-- Radar chart + financial side by side -->
                <div class="radar-fin-row">
                    <div class="radar-col">
                        <h4>Competitive Profile</h4>
                        {radar_html}
                    </div>
                    <div class="fin-col">
                        <div class="financial-snapshot" style="margin-top:0;">
                            <h4>Financial Snapshot
                                <span class="confidence-badge" style="background:{confidence_color(conf)};">
                                    {conf} confidence
                                </span>
                            </h4>
                            <div class="fin-rows">
                                <div class="fin-row"><span>Latest Revenue</span><strong>{latest_rev}</strong></div>
                                <div class="fin-row"><span>Latest Headcount</span><strong>{latest_emp}</strong></div>
                                <div class="fin-row"><span>Reporting Currency</span><strong>{currency or 'Unknown'}</strong></div>
                            </div>
                        </div>

                        <div class="card-section" style="margin-top:18px;">
                            <h4>Social Media Presence</h4>
                            <p style="line-height:2.0;">{social_links_html if social_links_html else '<em>None found</em>'}</p>
                        </div>

                        <div class="card-section">
                            <h4>Web &amp; SEO Quality</h4>
                            <p style="font-size:10.5pt; line-height:1.6;">{web_seo}</p>
                        </div>
                    </div>
                </div>

                <!-- ══ PAGE 2 of 2 ══ -->
                <div class="page-break"></div>

                <div class="card-grid-2">
                    <div class="card-section">
                        <h4>Products &amp; Services</h4>
                        {format_list(products)}
                    </div>
                    <div class="card-section">
                        <h4>Key Differentiators</h4>
                        {format_list(differentiators)}
                    </div>
                </div>

                <div class="card-grid-2">
                    <div class="card-section">
                        <h4>Target Markets</h4>
                        {format_list(markets)}
                    </div>
                    <div class="card-section">
                        <h4>Geographic Reach</h4>
                        {format_list(geo)}
                    </div>
                </div>

                <div class="card-grid-2">
                    <div class="card-section">
                        <h4>Pricing Signals</h4>
                        <p style="font-size:10.5pt; line-height:1.65;">{pricing}</p>
                    </div>
                    <div class="card-section">
                        <h4>Customer Reviews &amp; Sentiment</h4>
                        <p style="font-size:10.5pt; line-height:1.65;">{reviews}</p>
                    </div>
                </div>
            </div>
        </div>
        """
        profile_cards.append(card)

    # Build feature matrix table
    if features and competitors:
        comp_headers = "".join(
            f'<th class="matrix-comp">{c["name"]}</th>' for c in competitors
        )
        matrix_rows = []
        for feat in features:
            feature_name = feat.get("feature", "")
            mrs_val = checkmark(feat.get("mrs_electronic"))
            comp_vals = "".join(
                checkmark(feat.get(c["name"].lower().replace(" ", "_")) or feat.get(c["name"]))
                for c in competitors
            )
            notes = feat.get("notes", "")
            matrix_rows.append(
                f'<tr><td class="feat-name">{feature_name}</td>'
                f'<td class="matrix-mrs">{mrs_val}</td>'
                f'{comp_vals}'
                f'<td class="feat-notes">{notes}</td></tr>'
            )

        matrix_comp_headers = "".join(
            f'<th class="matrix-comp">{c["name"]}</th>' for c in competitors
        )
        matrix_html = f"""
        <table class="matrix-table">
            <thead>
                <tr>
                    <th class="feat-col">Feature / Capability</th>
                    <th class="matrix-mrs">MRS Electronic</th>
                    {matrix_comp_headers}
                    <th class="notes-col">Notes</th>
                </tr>
            </thead>
            <tbody>{"".join(matrix_rows)}</tbody>
        </table>
        """
    else:
        matrix_html = "<p><em>Feature matrix data not available.</em></p>"

    # Source appendix
    sources = []
    for comp in competitors:
        url = f"https://{comp.get('domain', '')}"
        sources.append(f'<li><strong>{comp.get("name")}</strong>: <a href="{url}">{url}</a></li>')
        fin_sources = comp.get("financials", {}).get("sources", [])
        for s in fin_sources:
            sources.append(f'<li style="margin-left:20px;font-size:0.9em;">{s}</li>')
    sources_html = "<ul>" + "".join(sources) + "</ul>" if sources else "<p>No sources recorded.</p>"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
@import url('https://fonts.googleapis.com/css2?family={font_url(heading_font)}:wght@400;600;700&family={font_url(body_font)}:wght@400;500&display=swap');

:root {{
    --primary: {primary};
    --secondary: {secondary};
    --accent: {accent};
    --bg: {bg};
    --text: {text};
    --border: #E0E0E0;
    --light-bg: #F8F9FA;
    --heading-font: '{heading_font}', Arial, sans-serif;
    --body-font: '{body_font}', Arial, sans-serif;
}}

@page {{
    size: A4;
    margin: 2cm 1.8cm;
}}

@page cover {{
    margin: 0;
}}

* {{ box-sizing: border-box; margin: 0; padding: 0; }}

body {{
    font-family: var(--body-font);
    color: var(--text);
    background: var(--bg);
    font-size: 11pt;
    line-height: 1.6;
}}

h1, h2, h3, h4 {{ font-family: var(--heading-font); color: var(--primary); }}

a {{ color: var(--primary); text-decoration: none; }}

/* ── COVER PAGE ── */
.cover {{
    page: cover;
    background: var(--primary);
    min-height: 29.7cm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 3cm 2.5cm;
    page-break-after: always;
}}

.cover-top {{ display: flex; justify-content: space-between; align-items: flex-start; }}

.logo {{ max-height: 60px; max-width: 200px; object-fit: contain; }}
.logo-placeholder {{ color: white; font-size: 22pt; font-family: var(--heading-font); font-weight: 700; }}

.cover-badge {{
    background: var(--accent);
    color: white;
    padding: 6px 16px;
    border-radius: 20px;
    font-size: 9pt;
    font-family: var(--heading-font);
    font-weight: 600;
    letter-spacing: 0.05em;
}}

.cover-main {{ flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 2cm 0; }}

.cover-title {{
    color: white;
    font-size: 32pt;
    font-family: var(--heading-font);
    font-weight: 700;
    line-height: 1.2;
    margin-bottom: 16px;
}}

.cover-subtitle {{
    color: rgba(255,255,255,0.75);
    font-size: 14pt;
    font-family: var(--body-font);
}}

.cover-bottom {{
    color: rgba(255,255,255,0.6);
    font-size: 9pt;
    border-top: 1px solid rgba(255,255,255,0.2);
    padding-top: 20px;
}}

/* ── TABLE OF CONTENTS ── */
.toc-page {{ page-break-after: always; padding: 1cm 0; }}
.toc-page h2 {{ font-size: 20pt; margin-bottom: 1cm; color: var(--primary); }}

.toc-item {{
    display: flex;
    align-items: baseline;
    padding: 10px 0;
    border-bottom: 1px dotted var(--border);
    font-size: 12pt;
}}
.toc-num {{ color: var(--accent); font-weight: 700; margin-right: 12px; min-width: 24px; }}
.toc-title {{ color: var(--text); }}

/* ── SECTION HEADERS ── */
.section-header {{
    background: var(--primary);
    color: white;
    padding: 12px 20px;
    margin: 0 -0.5cm 1cm -0.5cm;
    font-family: var(--heading-font);
    font-size: 14pt;
    font-weight: 700;
    page-break-after: avoid;
}}

.section-number {{
    display: inline-block;
    background: var(--accent);
    color: white;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 10pt;
    margin-right: 10px;
}}

/* ── EXECUTIVE SUMMARY ── */
.exec-summary {{
    background: var(--light-bg);
    border-left: 4px solid var(--primary);
    padding: 20px 24px;
    margin-bottom: 1cm;
    border-radius: 0 6px 6px 0;
    font-size: 11pt;
    line-height: 1.6;
}}

/* ── GROWTH CHART ── */
.chart-section {{ page-break-after: always; }}
.chart-image {{ width: 100%; max-width: 100%; border: 1px solid var(--border); border-radius: 6px; }}
.chart-caption {{
    text-align: center;
    font-size: 9pt;
    color: #777;
    margin-top: 8px;
    font-style: italic;
}}

/* ── COMPETITOR CARDS ── */
.competitor-card {{
    border: 1px solid var(--border);
    border-radius: 8px;
    margin-bottom: 2cm;
    overflow: hidden;
    page-break-before: always;
}}

.competitor-card:first-of-type {{
    page-break-before: avoid;
}}

.card-header {{
    background: var(--primary);
    padding: 22px 26px;
}}

.card-title-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}}

.comp-name {{ font-size: 18pt; color: white; font-weight: 700; }}
.comp-domain {{ font-size: 10pt; color: rgba(255,255,255,0.7); }}

.threat-badge {{
    color: white;
    padding: 5px 14px;
    border-radius: 14px;
    font-size: 9pt;
    font-weight: 700;
    font-family: var(--heading-font);
    letter-spacing: 0.05em;
}}

.card-body {{ padding: 22px 26px; }}

.card-section {{ margin-bottom: 20px; }}
.card-section h4 {{
    font-size: 10pt;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--primary);
    margin-bottom: 8px;
    padding-bottom: 5px;
    border-bottom: 2px solid var(--border);
}}

.card-grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }}
.card-grid-3 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }}

ul {{ padding-left: 18px; }}
ul li {{ margin-bottom: 5px; font-size: 10.5pt; line-height: 1.5; }}

.positioning-block {{
    background: var(--light-bg);
    border-left: 4px solid var(--accent);
    padding: 16px 20px;
    border-radius: 0 6px 6px 0;
    margin-bottom: 24px;
}}

.radar-fin-row {{
    display: grid;
    grid-template-columns: 1.6fr 1fr;
    gap: 24px;
    margin-bottom: 24px;
    align-items: start;
}}

.radar-chart {{
    width: 100%;
    border: 1px solid var(--border);
    border-radius: 6px;
}}

.financial-snapshot {{
    background: #F0F4FF;
    border: 1px solid #C5D3F0;
    border-radius: 6px;
    padding: 16px 20px;
    margin-top: 12px;
}}

.financial-snapshot h4 {{ border-bottom: 1px solid #C5D3F0; margin-bottom: 12px; }}

.confidence-badge {{
    color: white;
    padding: 2px 8px;
    border-radius: 10px;
    font-size: 8pt;
    font-weight: 600;
    margin-left: 8px;
    vertical-align: middle;
}}

.fin-grid {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; font-size: 10pt; }}

.fin-rows {{ display: flex; flex-direction: column; gap: 8px; font-size: 10pt; }}
.fin-row {{ display: flex; justify-content: space-between; border-bottom: 1px solid #D8E4F8; padding-bottom: 5px; }}
.fin-row span {{ color: #555; }}
.fin-row strong {{ color: var(--primary); }}

.social-link {{
    display: inline-block;
    background: var(--primary);
    color: white !important;
    padding: 3px 10px;
    border-radius: 10px;
    font-size: 9pt;
    margin-right: 6px;
    margin-bottom: 4px;
}}

/* ── FEATURE MATRIX ── */
.matrix-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.5pt;
    margin-bottom: 1cm;
    page-break-inside: auto;
}}

.matrix-table th {{
    background: var(--primary);
    color: white;
    padding: 8px 10px;
    text-align: center;
    font-size: 8pt;
    font-weight: 600;
}}

.feat-col {{ text-align: left !important; min-width: 140px; }}
.matrix-mrs {{ background: #1a4d2e !important; min-width: 80px; }}
.notes-col {{ text-align: left !important; min-width: 100px; }}
.matrix-comp {{ min-width: 80px; }}

.matrix-table tbody tr:nth-child(even) {{ background: var(--light-bg); }}
.matrix-table tbody tr:hover {{ background: #EEF2FF; }}

.matrix-table td {{
    padding: 7px 10px;
    text-align: center;
    border-bottom: 1px solid var(--border);
}}

.feat-name {{ text-align: left !important; font-weight: 500; }}
.feat-notes {{ text-align: left !important; font-size: 8pt; color: #666; }}

.check {{ color: #16a34a; font-weight: 700; font-size: 12pt; }}
.cross {{ color: #dc2626; font-weight: 700; font-size: 12pt; }}
.unknown {{ color: #9ca3af; }}

/* ── MRS OVERVIEW ── */
.mrs-overview {{
    padding: 4px 0 0 0;
}}

.mrs-top-row {{
    display: grid;
    grid-template-columns: 1fr 1.6fr;
    gap: 24px;
    margin-bottom: 24px;
    align-items: start;
}}

.mrs-identity {{
    background: var(--primary);
    border-radius: 8px;
    padding: 20px 22px;
    color: white;
}}

.mrs-logo-block {{
    margin-bottom: 18px;
    border-bottom: 1px solid rgba(255,255,255,0.2);
    padding-bottom: 16px;
}}

.mrs-logo-block .logo {{
    max-height: 50px;
    max-width: 160px;
}}

.mrs-logo-block .logo-placeholder {{
    color: white;
    font-size: 16pt;
    font-weight: 700;
}}

.mrs-meta {{ display: flex; flex-direction: column; gap: 7px; }}
.mrs-meta-item {{
    display: flex;
    justify-content: space-between;
    font-size: 9.5pt;
    border-bottom: 1px solid rgba(255,255,255,0.1);
    padding-bottom: 5px;
}}
.mrs-meta-item span {{ color: rgba(255,255,255,0.6); }}
.mrs-meta-item strong {{ color: white; }}

.mrs-positioning-block {{
    background: var(--light-bg);
    border-left: 4px solid var(--accent);
    padding: 18px 22px;
    border-radius: 0 8px 8px 0;
    font-size: 11pt;
    line-height: 1.7;
}}

.mrs-positioning-block h4 {{
    font-size: 10pt;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--primary);
    margin-bottom: 10px;
    padding-bottom: 5px;
    border-bottom: 2px solid var(--border);
}}

.mrs-grid-3 {{
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 20px;
}}

.mrs-section h4 {{
    font-size: 10pt;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--primary);
    margin-bottom: 10px;
    padding-bottom: 5px;
    border-bottom: 2px solid var(--border);
}}

.mrs-section ul {{ padding-left: 16px; }}
.mrs-section ul li {{ margin-bottom: 6px; font-size: 10pt; line-height: 1.5; }}

/* ── STRATEGIC SECTION ── */
.strategy-box {{
    border-radius: 8px;
    padding: 20px 24px;
    margin-bottom: 20px;
}}

.gaps-box {{
    background: #F0FDF4;
    border: 1px solid #86EFAC;
}}

.threats-box {{
    background: #FFF7ED;
    border: 1px solid #FED7AA;
}}

.strategy-box h3 {{
    margin-bottom: 12px;
    font-size: 13pt;
}}

.gaps-box h3 {{ color: #15803D; }}
.threats-box h3 {{ color: #9A3412; }}

.strategy-box ul li {{ font-size: 10pt; margin-bottom: 6px; line-height: 1.5; }}

/* ── APPENDIX ── */
.appendix {{ font-size: 9pt; }}
.appendix ul li {{ margin-bottom: 5px; }}

.no-data {{ color: #888; font-style: italic; }}

/* ── PAGE BREAKS ── */
.page-break {{ page-break-after: always; }}
</style>
</head>
<body>

<!-- COVER PAGE -->
<div class="cover">
    <div class="cover-top">
        {logo_html}
        <span class="cover-badge">CONFIDENTIAL</span>
    </div>
    <div class="cover-main">
        <div class="cover-title">Competitor Intelligence<br>Report</div>
        <div class="cover-subtitle">Market Analysis for MRS Electronic GmbH &amp; Co. KG<br>
        Vehicle Electronics &amp; Embedded Systems Sector</div>
    </div>
    <div class="cover-bottom">
        <strong>MRS Electronic GmbH &amp; Co. KG</strong> &nbsp;|&nbsp;
        Rottweil, Germany &nbsp;|&nbsp;
        Generated: {analysis_date} &nbsp;|&nbsp;
        {len(competitors)} Competitors Analyzed
    </div>
</div>

<!-- TABLE OF CONTENTS -->
<div class="toc-page">
    <h2>Table of Contents</h2>
    {toc_html}
</div>

<!-- SECTION 1: MRS ELECTRONIC OVERVIEW -->
<div class="section-header">
    <span class="section-number">1</span>MRS Electronic — Company Overview
</div>

<div class="mrs-overview">
    <div class="mrs-top-row">
        <div class="mrs-identity">
            <div class="mrs-logo-block">
                {logo_html}
            </div>
            <div class="mrs-meta">
                <div class="mrs-meta-item"><span>Founded</span><strong>~1996 (25+ years)</strong></div>
                <div class="mrs-meta-item"><span>Type</span><strong>Private — GmbH &amp; Co. KG</strong></div>
                <div class="mrs-meta-item"><span>HQ</span><strong>Rottweil, Germany</strong></div>
                <div class="mrs-meta-item"><span>Website</span><strong>mrs-electronic.com</strong></div>
                <div class="mrs-meta-item"><span>Offices</span><strong>DE &nbsp;|&nbsp; USA &nbsp;|&nbsp; HR &nbsp;|&nbsp; DK &nbsp;|&nbsp; PL &nbsp;|&nbsp; TR</strong></div>
            </div>
        </div>

        <div class="mrs-positioning-block">
            <h4>What We Do</h4>
            <p>MRS Electronic develops and manufactures smart vehicle electronics and custom engineering solutions.
            We specialize in rugged, industry-grade control hardware and embedded software for specialty and
            off-highway vehicles — focusing on small-series and custom projects rather than mass-market supply.</p>
        </div>
    </div>

    <div class="mrs-grid-3">
        <div class="mrs-section">
            <h4>Core Product Lines</h4>
            <ul>
                <li><strong>Control Units &amp; ECUs</strong> — programmable controllers for vehicle automation</li>
                <li><strong>CAN Gateways</strong> — protocol translation &amp; CAN bus modules</li>
                <li><strong>Smart Relays</strong> — semiconductor, impulse, time, stepper, voltage &amp; frequency monitors</li>
                <li><strong>HMI Systems</strong> — rugged displays &amp; panels for vehicles</li>
                <li><strong>CAN Control Modules</strong> — CAN-based I/O &amp; control devices</li>
                <li><strong>E-Mobility Charging</strong> — EV charging modules &amp; controllers</li>
                <li><strong>Custom Engineering</strong> — hardware, embedded software, test systems</li>
            </ul>
        </div>

        <div class="mrs-section">
            <h4>Target Verticals</h4>
            <ul>
                <li>Agricultural machinery (tractors, harvesters)</li>
                <li>Construction vehicles &amp; equipment</li>
                <li>Commercial vehicles (trucks, buses)</li>
                <li>Automotive OEM — specialty &amp; niche</li>
                <li>Marine vessels</li>
                <li>Special-purpose vehicles (ambulances, fire trucks, military)</li>
            </ul>
        </div>

        <div class="mrs-section">
            <h4>Key Differentiators</h4>
            <ul>
                <li>25+ years of niche market expertise</li>
                <li>Small-series &amp; custom control systems — not mass-market</li>
                <li>Full-stack capability: hardware + embedded SW + test systems</li>
                <li>Cybersecurity expertise for automotive embedded systems</li>
                <li>Short development cycles &amp; direct customer collaboration</li>
                <li>Global distribution network</li>
            </ul>
        </div>
    </div>
</div>
<div class="page-break"></div>

<!-- SECTION 2: EXECUTIVE SUMMARY -->
<div class="section-header">
    <span class="section-number">2</span>Executive Summary
</div>
<div class="exec-summary">
    {summary or '<em>Executive summary not available.</em>'}
</div>

<!-- SECTION 3: GROWTH CHART -->
<div class="chart-section">
<div class="section-header">
    <span class="section-number">3</span>Competitor Growth Analysis
</div>
{chart_html}
<div class="chart-caption">
    Figure 1: Competitor revenue and headcount trends over time. Dashed lines indicate low-confidence data.
    Most competitors in this sector are privately held — data availability varies.
</div>
</div>

<!-- SECTION 4: COMPETITOR PROFILES -->
<div class="section-header">
    <span class="section-number">4</span>Competitor Profiles
</div>
{"".join(profile_cards)}

<!-- SECTION 5: FEATURE MATRIX -->
<div class="section-header">
    <span class="section-number">5</span>Feature Comparison Matrix
</div>
{matrix_html}
<div class="page-break"></div>

<!-- SECTION 6: STRATEGIC INTELLIGENCE -->
<div class="section-header">
    <span class="section-number">6</span>Strategic Intelligence
</div>

<div class="strategy-box gaps-box">
    <h3>Opportunities — Gaps MRS Could Exploit</h3>
    {format_list(gaps)}
</div>

<div class="strategy-box threats-box">
    <h3>Threats to Watch</h3>
    {format_list(threats)}
</div>

<div class="page-break"></div>

<!-- SECTION 7: APPENDIX -->
<div class="section-header">
    <span class="section-number">7</span>Appendix — Sources
</div>
<div class="appendix">
    <h4 style="margin-bottom:10px;">Competitor Website Sources</h4>
    {sources_html}
</div>

</body>
</html>"""

    return html


def main():
    try:
        from weasyprint import HTML
    except ImportError:
        print("ERROR: WeasyPrint is not installed.")
        print("Install it with: pip install weasyprint")
        print("On Windows, also install GTK runtime from:")
        print("  https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer")
        sys.exit(1)

    if not ANALYSIS_PATH.exists():
        raise FileNotFoundError(
            f"Analysis file not found at {ANALYSIS_PATH}. "
            "Run analyze_competitors.py first."
        )

    print("Loading analysis data...")
    analysis = json.loads(ANALYSIS_PATH.read_text(encoding="utf-8"))
    brand = load_brand()

    print("Loading brand assets...")
    logo_b64 = encode_image(LOGO_PATH)
    chart_b64 = encode_image(CHART_PATH)

    if not logo_b64:
        print("WARNING Logo not found at brand/logo.png — report will render without logo.")
    if not chart_b64:
        print("WARNING Growth chart not found — run generate_chart.py first.")

    print("Building HTML report...")
    html = build_html(analysis, brand, logo_b64, chart_b64)

    # Save HTML for debugging
    html_debug_path = TMP_DIR / "report_debug.html"
    html_debug_path.write_text(html, encoding="utf-8")
    print(f"  Debug HTML saved to {html_debug_path}")

    print("Rendering PDF with WeasyPrint...")
    try:
        HTML(string=html, base_url=str(BASE_DIR)).write_pdf(str(OUTPUT_PATH))
    except Exception as e:
        print(f"ERROR: WeasyPrint failed: {e}")
        print(f"The debug HTML is available at {html_debug_path}")
        print("Try opening it in a browser to check the layout.")
        sys.exit(1)

    size_kb = OUTPUT_PATH.stat().st_size // 1024
    print(f"\nOK PDF report generated: {OUTPUT_PATH} ({size_kb} KB)")
    print(f"  Competitors covered: {len(analysis.get('competitors', []))}")
    print(f"  Open the PDF to review the report.")


if __name__ == "__main__":
    main()
