"""
scrape_site.py
Scrapes competitor websites: homepage + key sub-pages.
Extracts text content and social media links.
Outputs .tmp/scraped/{domain}.txt per competitor.
"""

import json
import time
import re
from pathlib import Path
from urllib.parse import urlparse, urljoin
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup

load_dotenv()
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / ".tmp"
SCRAPED_DIR = TMP_DIR / "scraped"
TMP_DIR.mkdir(exist_ok=True)
SCRAPED_DIR.mkdir(exist_ok=True)

COMPETITORS_PATH = TMP_DIR / "competitors.json"

TARGET_PATHS = [
    "",
    "/about",
    "/about-us",
    "/company",
    "/products",
    "/services",
    "/solutions",
    "/pricing",
    "/contact",
]

# Rotate User-Agent headers to reduce bot blocking
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]

SOCIAL_PATTERNS = {
    "linkedin": r"linkedin\.com/(company|in)/",
    "twitter": r"(twitter\.com|x\.com)/",
    "facebook": r"facebook\.com/",
    "youtube": r"youtube\.com/(channel|c|user|@)",
    "xing": r"xing\.com/(companies|profile)/",
}

REQUEST_DELAY = 1.5  # seconds between requests


def get_headers(index: int = 0) -> dict:
    return {
        "User-Agent": USER_AGENTS[index % len(USER_AGENTS)],
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }


def extract_social_links(soup: BeautifulSoup, base_url: str) -> dict:
    social = {}
    all_links = [a.get("href", "") for a in soup.find_all("a", href=True)]
    for link in all_links:
        if not link:
            continue
        full_link = urljoin(base_url, link) if link.startswith("/") else link
        for platform, pattern in SOCIAL_PATTERNS.items():
            if platform not in social and re.search(pattern, full_link, re.IGNORECASE):
                social[platform] = full_link
    return social


def clean_text(soup: BeautifulSoup) -> str:
    # Remove boilerplate elements
    for tag in soup(["nav", "footer", "aside", "script", "style", "noscript",
                     "header", "iframe", "form", "button"]):
        tag.decompose()

    lines = []

    # Extract structured content
    for tag in soup.find_all(["title", "h1", "h2", "h3", "h4", "p", "li", "meta"]):
        if tag.name == "meta":
            name = tag.get("name", "").lower()
            if name in ("description", "keywords"):
                content = tag.get("content", "").strip()
                if content:
                    lines.append(f"[Meta {name}] {content}")
        elif tag.name == "title":
            text = tag.get_text(strip=True)
            if text:
                lines.append(f"[Title] {text}")
        else:
            text = tag.get_text(" ", strip=True)
            # Filter out very short or navigation-like fragments
            if len(text) >= 25 and not text.isupper():
                prefix = f"[{tag.name.upper()}] " if tag.name in ("h1", "h2", "h3", "h4") else ""
                lines.append(f"{prefix}{text}")

    # Deduplicate while preserving order
    seen = set()
    deduped = []
    for line in lines:
        key = line[:80]
        if key not in seen:
            seen.add(key)
            deduped.append(line)

    return "\n".join(deduped)


def fetch_page(url: str, ua_index: int = 0, verify_ssl: bool = True) -> str | None:
    try:
        resp = requests.get(
            url,
            headers=get_headers(ua_index),
            timeout=12,
            allow_redirects=True,
            verify=verify_ssl
        )
        if resp.status_code in (403, 429):
            print(f"    Blocked ({resp.status_code}): {url}")
            return None
        if resp.status_code >= 400:
            return None
        resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text
    except requests.exceptions.SSLError:
        if verify_ssl:
            print(f"    SSL error on {url}, retrying without verification...")
            return fetch_page(url, ua_index, verify_ssl=False)
        return None
    except requests.exceptions.Timeout:
        print(f"    Timeout: {url}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"    Request error {url}: {e}")
        return None


def scrape_competitor(competitor: dict, ua_index: int) -> str:
    name = competitor["name"]
    base_url = competitor["url"].rstrip("/")
    domain = competitor["domain"]

    sections = [f"=== {name} ===", f"URL: {base_url}", f"Domain: {domain}", ""]
    social_links = {}
    pages_scraped = 0

    for path in TARGET_PATHS:
        url = base_url + path
        html = fetch_page(url, ua_index)

        if not html:
            time.sleep(REQUEST_DELAY)
            continue

        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            continue

        # Extract social links from homepage only
        if path == "" and not social_links:
            social_links = extract_social_links(soup, base_url)

        text = clean_text(soup)
        if text.strip():
            sections.append(f"--- Page: {path or '/'} ---")
            sections.append(text)
            sections.append("")
            pages_scraped += 1

        time.sleep(REQUEST_DELAY)

    if social_links:
        social_str = ", ".join(f"{k}: {v}" for k, v in social_links.items())
        sections.insert(3, f"Social Links: {social_str}")

    if pages_scraped == 0:
        sections.append("NOTE: No pages could be scraped (site may be blocking automated access)")

    return "\n".join(sections)


def main():
    if not COMPETITORS_PATH.exists():
        raise FileNotFoundError(
            f"Competitors file not found at {COMPETITORS_PATH}. "
            "Run search_competitors.py first."
        )

    competitors = json.loads(COMPETITORS_PATH.read_text(encoding="utf-8"))
    print(f"Scraping {len(competitors)} competitor websites...\n")

    for i, competitor in enumerate(competitors):
        domain = competitor["domain"]
        output_path = SCRAPED_DIR / f"{domain.replace('.', '_')}.txt"

        print(f"[{i+1}/{len(competitors)}] Scraping {competitor['name']} ({domain})...")
        content = scrape_competitor(competitor, ua_index=i)

        output_path.write_text(content, encoding="utf-8")
        lines = content.count("\n")
        print(f"  OK Saved {lines} lines to {output_path.name}")

    print(f"\nOK Scraping complete. Files saved to {SCRAPED_DIR}")


if __name__ == "__main__":
    main()
