"""
generate_competitor_charts.py
Creates a clean branded column (vertical bar) chart for each competitor using
qualitative data from analysis.json. No scraping, no API calls.
Outputs: .tmp/charts/<slug>.png  (one per competitor)
"""

import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
CHARTS_DIR = TMP_DIR / "charts"
BRAND_DIR = BASE_DIR / "brand"

ANALYSIS_PATH = TMP_DIR / "analysis.json"
BRAND_CONFIG_PATH = BRAND_DIR / "brand_config.json"

CHARTS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_BRAND = {
    "primary_color": "#003366",
    "secondary_colors": ["#0055A4"],
    "accent_color": "#FF6600",
    "background_color": "#FFFFFF",
    "text_color": "#1A1A1A",
}

THREAT_SCORE = {"high": 10, "medium": 6, "low": 3, "unknown": 5}

WEB_SEO_KEYWORDS = {
    "excellent": 10, "strong": 8, "good": 7, "modern": 7,
    "professional": 6, "decent": 5, "average": 5,
    "basic": 3, "poor": 2, "minimal": 2, "limited": 2,
}

SOCIAL_PLATFORMS = ["linkedin", "twitter", "facebook", "youtube", "instagram", "xing"]


def load_brand() -> dict:
    if BRAND_CONFIG_PATH.exists():
        config = json.loads(BRAND_CONFIG_PATH.read_text(encoding="utf-8"))
        return {**DEFAULT_BRAND, **{k: v for k, v in config.items() if v}}
    return DEFAULT_BRAND


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def score_web_seo(text: str) -> float:
    text = (text or "").lower()
    for kw, score in WEB_SEO_KEYWORDS.items():
        if kw in text:
            return score
    return 5.0


def score_social(social: dict) -> float:
    count = sum(1 for p in SOCIAL_PLATFORMS if social.get(p))
    return min(count / 4.0 * 10, 10)


def score_threat(threat: str) -> float:
    level = (threat or "").split()[0].lower()
    return THREAT_SCORE.get(level, 5)


def bar_color(value: float, primary: str, accent: str) -> str:
    """Return primary color for high scores, accent for medium, muted for low."""
    if value >= 7:
        return primary
    elif value >= 4:
        return accent
    return "#CC4444"


def make_column_chart(name: str, scores: dict, brand: dict, output_path: Path,
                      financial_note: str = ""):
    """Draw a clean vertical column chart for one competitor."""
    categories = list(scores.keys())
    values = list(scores.values())
    n = len(categories)

    primary = brand["primary_color"]
    accent = brand.get("accent_color", "#FF6600")
    bg = brand.get("background_color", "#FFFFFF")
    text_color = brand.get("text_color", "#1A1A1A")
    secondary = (brand.get("secondary_colors") or ["#0055A4"])[0]

    fig, ax = plt.subplots(figsize=(9, 4.2), facecolor=bg)
    ax.set_facecolor(bg)
    fig.patch.set_facecolor(bg)

    x = np.arange(n)
    bar_w = 0.55

    # Draw bars with per-value coloring
    colors = [bar_color(v, primary, accent) for v in values]
    bars = ax.bar(x, values, width=bar_w, color=colors,
                  edgecolor="white", linewidth=1.2, zorder=3)

    # Value labels on top of each bar
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.18,
            f"{val:.0f}",
            ha="center", va="bottom",
            fontsize=11, fontweight="bold", color=text_color
        )

    # Reference line at 5 (mid-point)
    ax.axhline(5, color="#CCCCCC", linestyle="--", linewidth=1, zorder=2)
    ax.text(n - 0.42, 5.15, "mid", fontsize=7.5, color="#AAAAAA", va="bottom")

    # Axes styling
    ax.set_ylim(0, 11.5)
    ax.set_xlim(-0.5, n - 0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=10, color=text_color, fontweight="bold")
    ax.set_yticks([0, 2, 4, 6, 8, 10])
    ax.set_yticklabels(["0", "2", "4", "6", "8", "10"], fontsize=9, color="#888888")
    ax.set_ylabel("Score (out of 10)", fontsize=9, color="#888888")
    ax.yaxis.set_tick_params(color="#DDDDDD")

    # Remove top and right spines
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#DDDDDD")
    ax.spines["bottom"].set_color("#DDDDDD")

    ax.grid(axis="y", color="#EEEEEE", linestyle="-", linewidth=0.8, zorder=1)
    ax.set_axisbelow(True)

    # Title
    ax.set_title("Competitive Profile — " + name,
                 fontsize=12, fontweight="bold", color=primary,
                 pad=12, loc="left")

    # Financial note as subtitle
    if financial_note:
        fig.text(0.125, 0.01, financial_note,
                 fontsize=8, color="#999999", style="italic", ha="left")

    plt.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor=bg)
    plt.close(fig)


def main():
    if not ANALYSIS_PATH.exists():
        raise FileNotFoundError(f"Missing {ANALYSIS_PATH}. Run analyze_competitors.py first.")

    analysis = json.loads(ANALYSIS_PATH.read_text(encoding="utf-8"))
    competitors = analysis.get("competitors", [])
    brand = load_brand()

    # Global maxes for normalisation
    all_products = [len(c.get("products_services", [])) for c in competitors]
    all_markets  = [len(c.get("target_markets", [])) for c in competitors]
    all_geo      = [len(c.get("geographic_reach", [])) for c in competitors]
    max_products = max(all_products) or 1
    max_markets  = max(all_markets)  or 1
    max_geo      = max(all_geo)      or 1

    generated = []
    for comp in competitors:
        name = comp.get("name", "Unknown")
        slug = slugify(name)
        output_path = CHARTS_DIR / f"{slug}.png"

        fin = comp.get("financials", {}) or {}
        rev = fin.get("revenue_by_year", {}) or {}
        emp = fin.get("employees_by_year", {}) or {}

        latest_rev = next((rev[y] for y in ["2024", "2023", "2022", "2021"]
                           if rev.get(y) is not None), None)
        latest_emp = next((emp[y] for y in ["2024", "2023", "2022", "2021"]
                           if emp.get(y) is not None), None)
        fin_parts = []
        if latest_rev:
            fin_parts.append(f"Revenue: {latest_rev}")
        if latest_emp:
            fin_parts.append(f"Employees: {latest_emp}")
        financial_note = "  |  ".join(fin_parts) if fin_parts else \
            "Financial data not publicly available (privately held)"

        n_products = len(comp.get("products_services", []))
        n_markets  = len(comp.get("target_markets", []))
        n_geo      = len(comp.get("geographic_reach", []))
        web_score    = score_web_seo(comp.get("web_seo_quality", ""))
        social_score = score_social(comp.get("social_presence", {}))
        threat_score = score_threat(comp.get("threat_level_to_mrs", ""))

        scores = {
            "Product\nRange":    round(n_products / max_products * 10, 0),
            "Market\nBreadth":   round(n_markets  / max_markets  * 10, 0),
            "Geographic\nReach": round(n_geo      / max_geo      * 10, 0),
            "Web &\nSEO":        round(web_score,  0),
            "Digital\nPresence": round(social_score, 0),
            "Threat\nLevel":     round(threat_score, 0),
        }

        make_column_chart(name, scores, brand, output_path, financial_note)
        print(f"  OK  {name}  ->  {output_path.name}")
        generated.append(name)

    print(f"\nOK {len(generated)} competitor charts saved to {CHARTS_DIR}")


if __name__ == "__main__":
    main()
