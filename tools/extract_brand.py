"""
extract_brand.py
Reads brand/brand_guidelines.png using GPT-4.1-nano vision and extracts brand tokens.
Outputs brand/brand_config.json with colors, fonts, and style notes.
"""

import os
import json
import base64
import re
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
BRAND_DIR = BASE_DIR / "brand"
TMP_DIR = BASE_DIR / ".tmp"
TMP_DIR.mkdir(exist_ok=True)

GUIDELINES_PATH = BRAND_DIR / "brand guidlines.png"
CONFIG_OUTPUT = BRAND_DIR / "brand_config.json"

DEFAULT_CONFIG = {
    "primary_color": "#003366",
    "secondary_colors": ["#0055A4", "#004080"],
    "accent_color": "#FF6600",
    "background_color": "#FFFFFF",
    "text_color": "#1A1A1A",
    "heading_font": "Arial",
    "body_font": "Arial",
    "any_style_notes": "Default MRS Electronic brand config (brand_guidelines.png not found)"
}

EXTRACTION_PROMPT = """You are a brand analyst. Carefully examine this brand guidelines image and extract all design tokens.

Return ONLY valid JSON with exactly these keys (no markdown fences, no extra text):
{
  "primary_color": "hex color string e.g. #003366",
  "secondary_colors": ["list of hex strings"],
  "accent_color": "hex color string or null",
  "background_color": "hex color string",
  "text_color": "hex color string",
  "heading_font": "font name string",
  "body_font": "font name string",
  "any_style_notes": "brief notes on style, logo usage, spacing, etc."
}

Rules:
- All colors must be hex format (#RRGGBB)
- If a color is shown but no hex given, estimate the hex from the visual
- If a field cannot be determined, use null
- Do not include any text outside the JSON object"""


def extract_brand_config(retry: bool = False) -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    with open(GUIDELINES_PATH, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    prompt = EXTRACTION_PROMPT if not retry else (
        EXTRACTION_PROMPT + "\n\nCRITICAL: Your previous response was not valid JSON. "
        "Return ONLY the raw JSON object. No explanation, no markdown, no code fences."
    )

    response = client.chat.completions.create(
        model="gpt-4.1-nano",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{image_data}"
                    }
                },
                {"type": "text", "text": prompt}
            ],
        }]
    )

    return response.choices[0].message.content.strip()


def parse_json_response(raw: str) -> dict:
    # Try direct parse first
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Try extracting JSON block
    match = re.search(r'\{[\s\S]*\}', raw)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return None


def fill_defaults(config: dict) -> dict:
    """Replace null values with safe defaults."""
    defaults = DEFAULT_CONFIG.copy()
    for key, value in config.items():
        if value is not None and value != [] and value != "":
            defaults[key] = value
    return defaults


def main():
    if not GUIDELINES_PATH.exists():
        print(f"ERROR: Brand guidelines image not found at {GUIDELINES_PATH}")
        print("Please place your brand_guidelines.png in the brand/ folder and rerun.")
        print(f"Using default brand config instead...")
        CONFIG_OUTPUT.write_text(json.dumps(DEFAULT_CONFIG, indent=2))
        print(f"Default config written to {CONFIG_OUTPUT}")
        return

    print(f"Reading brand guidelines from {GUIDELINES_PATH}...")
    raw = extract_brand_config(retry=False)

    config = parse_json_response(raw)
    if config is None:
        print("First parse failed. Retrying with stricter prompt...")
        raw = extract_brand_config(retry=True)
        config = parse_json_response(raw)

    if config is None:
        print("ERROR: Could not parse brand config JSON from Claude response.")
        print("Raw response saved to .tmp/brand_extraction_raw.txt")
        (TMP_DIR / "brand_extraction_raw.txt").write_text(raw, encoding="utf-8")
        print("Using default brand config...")
        config = DEFAULT_CONFIG
    else:
        config = fill_defaults(config)
        print("Brand config extracted successfully:")
        for key, value in config.items():
            print(f"  {key}: {value}")

    CONFIG_OUTPUT.write_text(json.dumps(config, indent=2))
    print(f"\nBrand config written to {CONFIG_OUTPUT}")


if __name__ == "__main__":
    main()
