"""
search_competitors.py
Uses Tavily to discover competitors of MRS Electronic.
Outputs .tmp/competitors.json with a deduplicated list of competitor companies.
"""

import os
import json
import time
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
TMP_DIR.mkdir(exist_ok=True)

OUTPUT_PATH = TMP_DIR / "competitors.json"

# Domains to exclude (MRS Electronic itself + known non-competitor sites)
EXCLUDED_DOMAINS = {
    "mrs-electronic.com",
    "mrs-electronic.de",
    "wikipedia.org",
    "linkedin.com",
    "facebook.com",
    "twitter.com",
    "youtube.com",
    "xing.com",
    "glassdoor.com",
    "indeed.com",
    "amazon.com",
    "ebay.com",
    "alibaba.com",
    "aliexpress.com",
    "digikey.com",
    "mouser.com",
    "farnell.com",
    "rs-online.com",
    "tme.eu",
    "reichelt.de",
}

# Targeted search queries to maximize competitor coverage
SEARCH_QUERIES = [
    "vehicle control unit manufacturer automotive OEM embedded electronics",
    "CAN bus gateway embedded electronics manufacturer supplier",
    "smart relay e-mobility vehicle electronics industrial manufacturer",
    "ECU manufacturer off-highway agriculture construction vehicles Germany",
    "automotive embedded electronics supplier Europe B2B",
    "HMI display rugged vehicle electronics manufacturer",
    "mobile machine control system supplier off-highway vehicles",
]


def normalize_domain(url: str) -> str:
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


def is_excluded(domain: str) -> bool:
    if domain in EXCLUDED_DOMAINS:
        return True
    # Exclude news sites, job boards, directories
    excluded_tlds_and_patterns = [
        "news", "blog", "medium.com", "substack.com", ".gov", ".edu",
        "reddit.com", "quora.com", "researchgate.net", "semanticscholar.org",
        "patents.google.com", "ieeexplore.ieee.org"
    ]
    return any(pattern in domain for pattern in excluded_tlds_and_patterns)


def search_with_retry(client: TavilyClient, query: str) -> list:
    try:
        results = client.search(
            query=query,
            max_results=10,
            search_depth="advanced"
        )
        return results.get("results", [])
    except Exception as e:
        print(f"  Tavily error on query '{query}': {e}. Retrying in 2s...")
        time.sleep(2)
        try:
            results = client.search(query=query, max_results=10, search_depth="advanced")
            return results.get("results", [])
        except Exception as e2:
            print(f"  Retry also failed: {e2}. Skipping query.")
            return []


def extract_company_name(title: str, url: str) -> str:
    """Best-effort extraction of company name from title or domain."""
    # Try to get a clean name from the page title
    # Titles often look like: "COMPANY NAME | Products" or "Products - COMPANY"
    separators = [" | ", " - ", " – ", " — ", " :: ", " > "]
    for sep in separators:
        if sep in title:
            parts = [p.strip() for p in title.split(sep)]
            # Pick the shortest non-empty part (usually the brand name)
            parts = [p for p in parts if len(p) > 2]
            if parts:
                return min(parts, key=len)
    # Fallback to domain
    domain = normalize_domain(url)
    return domain.split(".")[0].replace("-", " ").title()


def main():
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise ValueError("TAVILY_API_KEY not found in .env file.")

    client = TavilyClient(api_key=api_key)
    seen_domains: dict[str, dict] = {}

    print(f"Running {len(SEARCH_QUERIES)} competitor discovery queries...\n")

    for i, query in enumerate(SEARCH_QUERIES, 1):
        print(f"[{i}/{len(SEARCH_QUERIES)}] Searching: {query}")
        results = search_with_retry(client, query)
        new_found = 0

        for result in results:
            url = result.get("url", "")
            title = result.get("title", "")
            snippet = result.get("content", "")

            if not url:
                continue

            domain = normalize_domain(url)
            if not domain or is_excluded(domain):
                continue

            if domain not in seen_domains:
                name = extract_company_name(title, url)
                # Use the root URL, not a deep page
                parsed = urlparse(url)
                root_url = f"{parsed.scheme}://{parsed.netloc}"

                seen_domains[domain] = {
                    "name": name,
                    "url": root_url,
                    "domain": domain,
                    "discovery_query": query,
                    "snippet": snippet[:300] if snippet else ""
                }
                new_found += 1

        print(f"  Found {new_found} new competitors. Total so far: {len(seen_domains)}")

    competitors = list(seen_domains.values())

    if not competitors:
        raise RuntimeError(
            "No competitors found. Check your TAVILY_API_KEY and network connection."
        )

    OUTPUT_PATH.write_text(json.dumps(competitors, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nOK {len(competitors)} competitors saved to {OUTPUT_PATH}")
    print("\nDiscovered companies:")
    for c in competitors:
        print(f"  - {c['name']} ({c['domain']})")


if __name__ == "__main__":
    main()
