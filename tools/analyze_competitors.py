"""
analyze_competitors.py
Sends all scraped data + reviews + financials to OpenAI for structured analysis.
Outputs .tmp/analysis.json with per-competitor intelligence and strategic insights.
"""

import os
import json
import re
import time
from pathlib import Path
from datetime import date
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
SCRAPED_DIR = TMP_DIR / "scraped"
REVIEWS_DIR = TMP_DIR / "reviews"
TMP_DIR.mkdir(exist_ok=True)

COMPETITORS_PATH = TMP_DIR / "competitors.json"
FINANCIALS_PATH = TMP_DIR / "financials.json"
PROFILE_PATH = BASE_DIR / "business_profile.md"
OUTPUT_PATH = TMP_DIR / "analysis.json"

MAX_CONTEXT_CHARS = 120_000  # gpt-4.1-nano supports 1M context

ANALYSIS_SCHEMA = """
{
  "competitors": [
    {
      "name": "string",
      "domain": "string",
      "positioning": "1-2 sentence summary of how they position themselves",
      "products_services": ["list of main products or services"],
      "pricing_signals": "any pricing info found, or 'Not publicly disclosed'",
      "target_markets": ["list: agriculture, automotive, construction, commercial vehicles, etc."],
      "geographic_reach": ["list of countries or regions"],
      "differentiators": ["list of stated or inferred USPs"],
      "web_seo_quality": "High / Medium / Low — brief rationale",
      "social_presence": {
        "linkedin": "url or null",
        "twitter": "url or null",
        "facebook": "url or null",
        "youtube": "url or null",
        "other": []
      },
      "review_sentiment": "Positive / Mixed / Negative / No data — brief summary",
      "threat_level_to_mrs": "High / Medium / Low — brief rationale",
      "financials": {
        "revenue_by_year": {"2021": null, "2022": null, "2023": null, "2024": null},
        "profit_by_year": {"2021": null, "2022": null, "2023": null, "2024": null},
        "employees_by_year": {"2021": null, "2022": null, "2023": null, "2024": null},
        "currency": "EUR or USD or unknown",
        "data_confidence": "High / Medium / Low / None",
        "sources": ["list of source URLs where financial data was found"]
      }
    }
  ],
  "feature_matrix": {
    "description": "Comparison of key capabilities across competitors",
    "features": [
      {
        "feature": "feature name",
        "mrs_electronic": true,
        "notes": "optional context"
      }
    ]
  },
  "gaps_mrs_could_exploit": [
    "string — specific opportunity with brief explanation"
  ],
  "threats_to_watch": [
    "string — specific threat with brief explanation"
  ],
  "executive_summary": "3-5 sentence overview of the competitive landscape and MRS Electronic's position",
  "analysis_date": "YYYY-MM-DD"
}
"""

SYSTEM_PROMPT = """You are a senior competitive intelligence analyst specializing in the industrial electronics and automotive embedded systems sector. Your task is to analyze competitor data for MRS Electronic GmbH & Co. KG and produce a structured, actionable intelligence report.

Be precise, factual, and base your analysis strictly on the provided data. When data is missing or unclear, say so explicitly rather than fabricating information. For financial data, only extract figures that are clearly stated — do not estimate or interpolate.

Return ONLY valid JSON matching the provided schema. No markdown fences, no explanation text, no preamble."""


def load_all_data() -> tuple[str, str]:
    """Load and concatenate all scraped + review + financial data. Returns (data_str, profile_str)."""
    profile = PROFILE_PATH.read_text(encoding="utf-8") if PROFILE_PATH.exists() else ""
    competitors = json.loads(COMPETITORS_PATH.read_text(encoding="utf-8"))

    # Load financials indexed by domain
    financials_by_domain = {}
    if FINANCIALS_PATH.exists():
        for entry in json.loads(FINANCIALS_PATH.read_text(encoding="utf-8")):
            financials_by_domain[entry["domain"]] = entry.get("raw_results", [])

    # Load reviews indexed by domain
    reviews_by_domain = {}
    if REVIEWS_DIR.exists():
        for f in REVIEWS_DIR.glob("*.json"):
            data = json.loads(f.read_text(encoding="utf-8"))
            reviews_by_domain[data.get("domain", "")] = data.get("review_results", [])

    # Build competitor data blocks
    blocks = []
    for comp in competitors:
        domain = comp["domain"]
        name = comp["name"]
        block_parts = [f"\n### COMPETITOR: {name} ({domain}) ###"]

        # Scraped content
        scraped_file = SCRAPED_DIR / f"{domain.replace('.', '_')}.txt"
        if scraped_file.exists():
            scraped_text = scraped_file.read_text(encoding="utf-8")
            block_parts.append(f"[WEBSITE CONTENT]\n{scraped_text[:8000]}")
        else:
            block_parts.append("[WEBSITE CONTENT]\nNot available")

        # Reviews
        reviews = reviews_by_domain.get(domain, [])
        if reviews:
            review_text = "\n".join(
                f"- {r['title']}: {r['snippet']}" for r in reviews[:10]
            )
            block_parts.append(f"[REVIEWS & FEEDBACK]\n{review_text}")
        else:
            block_parts.append("[REVIEWS & FEEDBACK]\nNone found")

        # Financials
        fin_results = financials_by_domain.get(domain, [])
        if fin_results:
            fin_text = "\n".join(
                f"- {r['title']}: {r['snippet']}" for r in fin_results[:8]
            )
            block_parts.append(f"[FINANCIAL DATA]\n{fin_text}")
        else:
            block_parts.append("[FINANCIAL DATA]\nNone found (likely private company)")

        blocks.append("\n".join(block_parts))

    combined = "\n\n".join(blocks)

    # Enforce context limit
    if len(combined) > MAX_CONTEXT_CHARS:
        print(f"WARNING Total data ({len(combined):,} chars) exceeds limit ({MAX_CONTEXT_CHARS:,} chars). Truncating proportionally...")
        ratio = MAX_CONTEXT_CHARS / len(combined)
        per_block = int(len(combined) / len(blocks) * ratio)
        truncated_blocks = [b[:per_block] for b in blocks]
        combined = "\n\n".join(truncated_blocks)
        print(f"  Truncated to {len(combined):,} chars ({per_block:,} chars per competitor)")

    return combined, profile


def parse_json_response(raw: str) -> dict | None:
    # Direct parse
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Extract JSON block
    match = re.search(r'\{[\s\S]*\}', raw)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return None


COMPETITOR_SCHEMA = """
{
  "name": "string",
  "domain": "string",
  "positioning": "1-2 sentence summary",
  "products_services": ["list of main products or services"],
  "pricing_signals": "any pricing info found, or 'Not publicly disclosed'",
  "target_markets": ["list: agriculture, automotive, construction, commercial vehicles, etc."],
  "geographic_reach": ["list of countries or regions"],
  "differentiators": ["list of stated or inferred USPs"],
  "web_seo_quality": "High / Medium / Low — brief rationale",
  "social_presence": {
    "linkedin": "url or null",
    "twitter": "url or null",
    "facebook": "url or null",
    "youtube": "url or null",
    "other": []
  },
  "review_sentiment": "Positive / Mixed / Negative / No data — brief summary",
  "threat_level_to_mrs": "High / Medium / Low — brief rationale",
  "financials": {
    "revenue_by_year": {"2021": null, "2022": null, "2023": null, "2024": null},
    "profit_by_year": {"2021": null, "2022": null, "2023": null, "2024": null},
    "employees_by_year": {"2021": null, "2022": null, "2023": null, "2024": null},
    "currency": "EUR or USD or unknown",
    "data_confidence": "High / Medium / Low / None",
    "sources": ["list of source URLs"]
  }
}
"""


def analyze_batch(client: OpenAI, data: str, profile: str, batch_num: int, retry: bool = False) -> list:
    """Analyze a batch of competitors; returns list of competitor dicts."""
    today = date.today().isoformat()

    user_message = f"""[MRS ELECTRONIC PROFILE]
{profile}

[COMPETITOR DATA]
{data}

[INSTRUCTIONS]
Analyze each competitor above in the context of MRS Electronic's business.
Return a JSON ARRAY (not an object) where each element matches this schema:

{COMPETITOR_SCHEMA}

Important:
- Include ALL {'' if not retry else '— you previously missed some'} competitors listed in the data above
- For financials, only include numbers explicitly stated in the financial data sections
- Return ONLY the JSON array, nothing else, no markdown fences"""

    if retry:
        user_message += "\n\nCRITICAL: Return a valid JSON array. No markdown, no explanation text."

    response = client.chat.completions.create(
        model="gpt-4.1-nano",
        max_tokens=16000,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ]
    )
    raw = response.choices[0].message.content.strip()

    # Try direct parse
    try:
        result = json.loads(raw)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass

    # Extract array
    match = re.search(r'\[[\s\S]*\]', raw)
    if match:
        try:
            result = json.loads(match.group())
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass

    if not retry:
        print(f"  WARNING Batch {batch_num} parse failed, retrying...")
        time.sleep(3)
        return analyze_batch(client, data, profile, batch_num, retry=True)

    # Save raw for debugging
    raw_path = TMP_DIR / f"analysis_raw_batch{batch_num}.txt"
    raw_path.write_text(raw, encoding="utf-8")
    print(f"  ERROR Batch {batch_num} failed. Raw saved to {raw_path.name}")
    return []


def run_strategic_analysis(client: OpenAI, all_competitors: list, profile: str) -> dict:
    """Generate feature matrix, opportunities, threats, and executive summary."""
    today = date.today().isoformat()
    names = [c["name"] for c in all_competitors]

    user_message = f"""[MRS ELECTRONIC PROFILE]
{profile}

[ANALYZED COMPETITORS]
{json.dumps(all_competitors, indent=2)[:40000]}

[INSTRUCTIONS]
Based on the competitor analysis above, produce strategic insights as JSON:

{{
  "feature_matrix": {{
    "description": "Comparison of key capabilities",
    "features": [
      {{
        "feature": "feature name",
        "mrs_electronic": true,
        "notes": "optional context"
      }}
    ]
  }},
  "gaps_mrs_could_exploit": ["string — specific opportunity"],
  "threats_to_watch": ["string — specific threat"],
  "executive_summary": "3-5 sentence overview of competitive landscape and MRS Electronic's position",
  "analysis_date": "{today}"
}}

Competitor names: {names}
Return ONLY the JSON object, nothing else."""

    response = client.chat.completions.create(
        model="gpt-4.1-nano",
        max_tokens=8000,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ]
    )
    raw = response.choices[0].message.content.strip()
    result = parse_json_response(raw)
    if result is None:
        return {
            "feature_matrix": {"description": "", "features": []},
            "gaps_mrs_could_exploit": [],
            "threats_to_watch": [],
            "executive_summary": "Strategic analysis unavailable.",
            "analysis_date": today
        }
    return result


def main():
    for required in [COMPETITORS_PATH, PROFILE_PATH]:
        if not required.exists():
            raise FileNotFoundError(f"Required file not found: {required}")

    print("Loading all competitor data...")
    data, profile = load_all_data()
    print(f"Total context size: {len(data):,} characters")

    # Split competitor blocks into two batches
    blocks = data.split("\n\n### COMPETITOR:")
    header = blocks[0]
    competitor_blocks = ["### COMPETITOR:" + b for b in blocks[1:]]
    mid = len(competitor_blocks) // 2
    batch1_data = header + "\n\n" + "\n\n".join(competitor_blocks[:mid])
    batch2_data = header + "\n\n" + "\n\n".join(competitor_blocks[mid:])

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    print(f"Analyzing batch 1 ({mid} competitors)...")
    batch1_results = analyze_batch(client, batch1_data, profile, batch_num=1)

    print(f"Analyzing batch 2 ({len(competitor_blocks) - mid} competitors)...")
    batch2_results = analyze_batch(client, batch2_data, profile, batch_num=2)

    all_competitors = batch1_results + batch2_results
    print(f"Combined: {len(all_competitors)} competitors analyzed")

    print("Generating strategic analysis...")
    strategic = run_strategic_analysis(client, all_competitors, profile)

    result = {
        "competitors": all_competitors,
        "feature_matrix": strategic.get("feature_matrix", {"description": "", "features": []}),
        "gaps_mrs_could_exploit": strategic.get("gaps_mrs_could_exploit", []),
        "threats_to_watch": strategic.get("threats_to_watch", []),
        "executive_summary": strategic.get("executive_summary", ""),
        "analysis_date": strategic.get("analysis_date", date.today().isoformat())
    }

    OUTPUT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nOK Analysis complete!")
    print(f"  {len(all_competitors)} competitors analyzed")
    print(f"  {len(result.get('gaps_mrs_could_exploit', []))} opportunities identified")
    print(f"  {len(result.get('threats_to_watch', []))} threats identified")
    print(f"  Results saved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
