"""
search_reviews.py
Searches for reviews, ratings, and customer feedback for each competitor.
Sources: G2, Trustpilot, Capterra, Reddit, industry forums.
Outputs .tmp/reviews/{competitor_slug}.json per competitor.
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
REVIEWS_DIR = TMP_DIR / "reviews"
TMP_DIR.mkdir(exist_ok=True)
REVIEWS_DIR.mkdir(exist_ok=True)

COMPETITORS_PATH = TMP_DIR / "competitors.json"


def make_slug(domain: str) -> str:
    return domain.replace(".", "_").replace("-", "_")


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
            print(f"  Retry failed: {e2}. Skipping query.")
            return []


def build_queries(name: str, domain: str) -> list[str]:
    return [
        f'"{name}" reviews site:g2.com OR site:trustpilot.com OR site:capterra.com',
        f'"{name}" customer review rating feedback',
        f'"{name}" Reddit OR forum OR community discussion',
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

    print(f"Searching reviews for {len(competitors)} competitors...\n")

    for i, competitor in enumerate(competitors):
        name = competitor["name"]
        domain = competitor["domain"]
        slug = make_slug(domain)
        output_path = REVIEWS_DIR / f"{slug}.json"

        print(f"[{i+1}/{len(competitors)}] Searching reviews for {name}...")

        queries = build_queries(name, domain)
        all_results = []

        for query in queries:
            results = search_with_retry(client, query)
            for r in results:
                all_results.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("content", "")[:400],
                    "query": query
                })

        # Deduplicate by URL
        seen_urls = set()
        deduped = []
        for r in all_results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                deduped.append(r)

        output = {
            "competitor": name,
            "domain": domain,
            "review_results": deduped
        }

        output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  OK Found {len(deduped)} review results -> {output_path.name}")

    print(f"\nOK Review search complete. Files saved to {REVIEWS_DIR}")


if __name__ == "__main__":
    main()
