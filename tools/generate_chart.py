"""
generate_chart.py
Generates a branded competitor growth chart from analysis.json.
Creates two subplots: Revenue/Profit line chart + Employee count bar chart.
Outputs .tmp/growth_chart.png for embedding in the PDF report.
"""

import json
from pathlib import Path
from dotenv import load_dotenv
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for server/script use
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter
import numpy as np

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
BRAND_DIR = BASE_DIR / "brand"
TMP_DIR.mkdir(exist_ok=True)

ANALYSIS_PATH = TMP_DIR / "analysis.json"
BRAND_CONFIG_PATH = BRAND_DIR / "brand_config.json"
OUTPUT_PATH = TMP_DIR / "growth_chart.png"

YEARS = ["2021", "2022", "2023", "2024"]

DEFAULT_BRAND = {
    "primary_color": "#003366",
    "secondary_colors": ["#0055A4", "#004080"],
    "accent_color": "#FF6600",
    "background_color": "#FFFFFF",
    "text_color": "#1A1A1A",
    "heading_font": "DejaVu Sans",
    "body_font": "DejaVu Sans",
}


def load_brand() -> dict:
    if BRAND_CONFIG_PATH.exists():
        config = json.loads(BRAND_CONFIG_PATH.read_text(encoding="utf-8"))
        return {**DEFAULT_BRAND, **{k: v for k, v in config.items() if v}}
    return DEFAULT_BRAND


def build_color_cycle(brand: dict) -> list:
    colors = [brand["primary_color"]]
    if brand.get("secondary_colors"):
        colors.extend(brand["secondary_colors"])
    if brand.get("accent_color"):
        colors.append(brand["accent_color"])
    # Add more distinct colors if needed
    extra = ["#2E86AB", "#A23B72", "#F18F01", "#C73E1D", "#3B1F2B", "#44BBA4"]
    colors.extend(extra)
    return colors


def extract_series(financials: dict, metric: str) -> dict:
    """Extract year->value mapping, filtering out nulls."""
    if not financials:
        return {}
    raw = financials.get(metric) or {}
    return {y: raw[y] for y in YEARS if raw.get(y) is not None}


def format_currency(value: float, currency: str) -> str:
    symbol = "€" if currency and "EUR" in currency.upper() else "$"
    if abs(value) >= 1_000_000:
        return f"{symbol}{value/1_000_000:.1f}M"
    elif abs(value) >= 1_000:
        return f"{symbol}{value/1_000:.0f}K"
    return f"{symbol}{value:.0f}"


def make_placeholder_image(message: str):
    fig, ax = plt.subplots(figsize=(14, 4))
    ax.set_facecolor("#F5F5F5")
    fig.patch.set_facecolor("#F5F5F5")
    ax.text(0.5, 0.5, message, transform=ax.transAxes,
            ha="center", va="center", fontsize=14, color="#666666",
            style="italic", wrap=True)
    ax.axis("off")
    fig.savefig(OUTPUT_PATH, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Placeholder chart saved to {OUTPUT_PATH}")


def main():
    if not ANALYSIS_PATH.exists():
        raise FileNotFoundError(
            f"Analysis file not found at {ANALYSIS_PATH}. "
            "Run analyze_competitors.py first."
        )

    analysis = json.loads(ANALYSIS_PATH.read_text(encoding="utf-8"))
    competitors = analysis.get("competitors", [])
    brand = load_brand()
    colors = build_color_cycle(brand)

    # Gather revenue and employee data
    revenue_data = {}  # name -> {year: value}
    employee_data = {}  # name -> {year: value}
    low_confidence = set()

    for comp in competitors:
        fin = comp.get("financials", {})
        name = comp["name"]
        confidence = fin.get("data_confidence", "None")

        rev = extract_series(fin, "revenue_by_year")
        if rev:
            revenue_data[name] = {"values": rev, "currency": fin.get("currency", "EUR")}
            if confidence in ("Low", "None"):
                low_confidence.add(name)

        emp = extract_series(fin, "employees_by_year")
        if emp:
            employee_data[name] = {"values": emp}

    has_revenue = len(revenue_data) >= 1
    has_employees = len(employee_data) >= 1

    if not has_revenue and not has_employees:
        print("WARNING Insufficient financial data for chart. Creating placeholder.")
        make_placeholder_image(
            "Insufficient public financial data available.\n"
            "Most competitors in this sector are privately held and do not publish financial figures."
        )
        return

    # Determine subplot layout
    n_subplots = int(has_revenue) + int(has_employees)
    fig_height = 6 if n_subplots == 2 else 4
    fig, axes = plt.subplots(1, n_subplots, figsize=(14, fig_height))
    if n_subplots == 1:
        axes = [axes]

    fig.patch.set_facecolor(brand["background_color"])

    subplot_idx = 0

    # --- Revenue/Profit Line Chart ---
    if has_revenue:
        ax = axes[subplot_idx]
        ax.set_facecolor(brand["background_color"])

        footnote_items = []
        for j, (name, data) in enumerate(revenue_data.items()):
            color = colors[j % len(colors)]
            values = data["values"]
            x = [int(y) for y in values.keys()]
            y = list(values.values())

            is_low_conf = name in low_confidence
            linestyle = "--" if is_low_conf else "-"
            marker = "o"
            label = f"{name}{'*' if is_low_conf else ''}"

            ax.plot(x, y, linestyle=linestyle, marker=marker, color=color,
                    linewidth=2, markersize=6, label=label)

            if is_low_conf:
                footnote_items.append(f"* {name}: data confidence low")

        # Formatting
        currency = list(revenue_data.values())[0]["currency"]
        symbol = "€" if "EUR" in (currency or "").upper() else "$"

        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda val, _: f"{symbol}{val/1e6:.1f}M" if val >= 1e6
                          else f"{symbol}{val/1e3:.0f}K" if val >= 1e3 else f"{symbol}{val:.0f}")
        )
        ax.set_xlabel("Year", color=brand["text_color"], fontsize=11)
        ax.set_ylabel(f"Revenue ({symbol})", color=brand["text_color"], fontsize=11)
        ax.set_title("Competitor Revenue Over Time", color=brand["text_color"],
                     fontsize=13, fontweight="bold", pad=12)
        ax.tick_params(colors=brand["text_color"])
        ax.spines[:].set_color("#CCCCCC")
        ax.grid(True, linestyle=":", alpha=0.4, color="#AAAAAA")
        ax.set_xticks([int(y) for y in YEARS])

        legend = ax.legend(fontsize=9, framealpha=0.7, facecolor=brand["background_color"],
                           labelcolor=brand["text_color"])

        if footnote_items:
            ax.annotate("\n".join(footnote_items), xy=(0.01, -0.18),
                        xycoords="axes fraction", fontsize=8,
                        color="#888888", style="italic")

        subplot_idx += 1

    # --- Employee Count Bar Chart ---
    if has_employees:
        ax = axes[subplot_idx]
        ax.set_facecolor(brand["background_color"])

        comp_names = list(employee_data.keys())
        n_companies = len(comp_names)

        # Find all years with at least one data point
        all_years = sorted(set(
            y for d in employee_data.values() for y in d["values"].keys()
        ))

        if not all_years:
            ax.text(0.5, 0.5, "No employee data available",
                    transform=ax.transAxes, ha="center", va="center",
                    fontsize=12, color="#888888", style="italic")
        else:
            x = np.arange(len(all_years))
            bar_width = 0.8 / max(n_companies, 1)

            for j, name in enumerate(comp_names):
                color = colors[j % len(colors)]
                values_map = employee_data[name]["values"]
                values = [values_map.get(y) for y in all_years]
                # Replace None with 0 for plotting but track which are missing
                plot_values = [v if v is not None else 0 for v in values]
                offsets = x - 0.4 + (j + 0.5) * bar_width
                bars = ax.bar(offsets, plot_values, width=bar_width * 0.9,
                              color=color, label=name, alpha=0.85)

            ax.set_xlabel("Year", color=brand["text_color"], fontsize=11)
            ax.set_ylabel("Employees", color=brand["text_color"], fontsize=11)
            ax.set_title("Competitor Headcount Over Time", color=brand["text_color"],
                         fontsize=13, fontweight="bold", pad=12)
            ax.set_xticks(x)
            ax.set_xticklabels(all_years)
            ax.tick_params(colors=brand["text_color"])
            ax.spines[:].set_color("#CCCCCC")
            ax.grid(True, axis="y", linestyle=":", alpha=0.4, color="#AAAAAA")
            ax.legend(fontsize=9, framealpha=0.7, facecolor=brand["background_color"],
                      labelcolor=brand["text_color"])

        subplot_idx += 1

    # Main figure title
    fig.suptitle("Competitor Growth Analysis", fontsize=16, fontweight="bold",
                 color=brand["text_color"], y=1.02)

    plt.tight_layout(pad=2.0)
    fig.savefig(OUTPUT_PATH, dpi=150, bbox_inches="tight",
                facecolor=brand["background_color"])
    plt.close(fig)

    print(f"OK Growth chart saved to {OUTPUT_PATH}")
    if revenue_data:
        print(f"  Revenue data: {len(revenue_data)} competitors")
    if employee_data:
        print(f"  Employee data: {len(employee_data)} competitors")
    if low_confidence:
        print(f"  Low-confidence data (shown as dashed lines): {', '.join(low_confidence)}")


if __name__ == "__main__":
    main()
