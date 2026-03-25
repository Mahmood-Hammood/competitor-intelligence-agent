"""
search_financials.py
Searches for financial data (revenue, profit, employee count) for each competitor.
Uses Tavily to find annual reports, financial news, Crunchbase, LinkedIn data.
Outputs .tmp/financials.json — a list of raw search results per competitor.
Claude will later parse actual figures from these snippets in analyze_competitors.py.
"""

import os
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
TMP_DIR.mkdir(exist_ok=True)

COMPETITORS_PATH = TMP_DIR / "competitors.json"
OUTPUT_PATH = TMP_DIR / "financials.json"


def search_with_retry(client: TavilyClient, query: str) -> list:
    try:
        results = client.search(query=query, max_results=8, search_depth="advanced")
        return results.get("results", [])
    except Exception as e:
        print(f"  Tavily error: {e}. Retrying in 2s...")
        time.sleep(2)
        try:
            results = client.search(query=query, max_results=8, search_depth="advanced")
            return results.get("results", [])
        except Exception as e2:
            print(f"  Retry failed: {e2}. Skipping.")
            return []


def build_financial_queries(name: str, domain: str) -> list[str]:
    return [
        f'"{name}" annual revenue profit financial results 2022 2023 2024',
        f'"{name}" Umsatz Jahresbericht Gewinn financials Bundesanzeiger',
        f'"{name}" employees headcount size growth',
        f'"{name}" site:crunchbase.com OR site:companieshouse.gov.uk OR site:northdata.de',
    ]


def main():
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise ValueError("TAVILY_API_KEY not found in .env file.")

    if not COMPETITORS_PATH.exists():
        raise FileNotFoundError(
            f"Competitors file not found at {COMPETITORS_PATH}. "
            "Run search_competitors.py first."
        )

    competitors = json.loads(COMPETITORS_PATH.read_text(encoding="utf-8"))
    client = TavilyClient(api_key=api_key)

    print(f"Searching financial data for {len(competitors)} competitors...\n")
    all_financials = []

    for i, competitor in enumerate(competitors):
        name = competitor["name"]
        domain = competitor["domain"]

        print(f"[{i+1}/{len(competitors)}] Financial search for {name}...")

        queries = build_financial_queries(name, domain)
        raw_results = []

        for query in queries:
            results = search_with_retry(client, query)
            for r in results:
                raw_results.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("content", "")[:500],
                    "query": query
                })

        # Deduplicate by URL
        seen_urls = set()
        deduped = []
        for r in raw_results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                deduped.append(r)

        entry = {
            "competitor": name,
            "domain": domain,
            "raw_results": deduped
        }
        all_financials.append(entry)

        result_count = len(deduped)
        status = "OK" if result_count > 0 else "- (no data found — likely private company)"
        print(f"  {status} {result_count} results found")

    OUTPUT_PATH.write_text(json.dumps(all_financials, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nOK Financial search complete. Results saved to {OUTPUT_PATH}")
    print("Note: Empty results are normal for private companies — chart will handle gracefully.")


if __name__ == "__main__":
    main()
