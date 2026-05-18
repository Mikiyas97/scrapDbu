"""
DBU News Scraper — Fast single-page extraction
================================================
All 325+ news posts are embedded as a JavaScript JSON array (newsRecords)
directly in https://www.dbu.edu.et/older_posts — no pagination crawling needed.

This script:
  1. Loads the older_posts page once with Playwright
  2. Extracts the newsRecords JSON from the embedded <script>
  3. Cleans the HTML content from each record's "detail" field
  4. Saves everything to dbu_posts.txt (numbered, with title + content)
"""

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import re
import json
import time

BASE_URL = "https://www.dbu.edu.et"
PAGE_URL = f"{BASE_URL}/older_posts"
OUTPUT_FILE = "dbu_posts.txt"


# =========================================================
# CLEAN TEXT
# =========================================================

def clean_text(text):
    """Remove excess whitespace and blank lines."""
    text = text.replace("\t", " ")
    text = re.sub(r" +", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


# =========================================================
# EXTRACT HTML → PLAIN TEXT
# =========================================================

def html_to_text(html_str):
    """Convert HTML content to clean plain text."""
    if not html_str or not html_str.strip():
        return "No Content"

    soup = BeautifulSoup(html_str, "html.parser")

    # Remove unwanted tags
    for tag in soup(["script", "style", "iframe", "img", "nav", "header", "footer"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    return clean_text(text)


# =========================================================
# EXTRACT newsRecords JSON FROM PAGE
# =========================================================

def extract_news_records(page_html):
    """
    The older_posts page embeds ALL posts in a JS variable:
        newsRecords = [{...}, {...}, ...];
    We extract and parse this JSON array.
    """
    match = re.search(r'newsRecords\s*=\s*(\[.*?\]);\s*', page_html, re.DOTALL)

    if not match:
        print("ERROR: Could not find newsRecords in page HTML!")
        print("The website structure may have changed.")
        return []

    try:
        records = json.loads(match.group(1))
        return records
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse newsRecords JSON: {e}")
        return []


# =========================================================
# MAIN
# =========================================================

def main():
    print("=" * 60)
    print("DBU NEWS SCRAPER")
    print("=" * 60)

    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()

        # =====================================================
        # STEP 1: Load the older_posts page (just once!)
        # =====================================================

        print(f"\n Loading page: {PAGE_URL}")
        page.goto(PAGE_URL, timeout=60000)
        page.wait_for_timeout(3000)

        html = page.content()
        browser.close()

        print(f" Page loaded ({len(html):,} chars)")

    # =====================================================
    # STEP 2: Extract all news records from embedded JSON
    # =====================================================

    print("\n Extracting embedded newsRecords...")

    records = extract_news_records(html)

    if not records:
        print("No records found. Exiting.")
        return

    print(f" Found {len(records)} total posts!\n")

    # =====================================================
    # STEP 3: Process and save all posts
    # =====================================================

    print("=" * 60)
    print(f"SAVING {len(records)} POSTS TO {OUTPUT_FILE}")
    print("=" * 60 + "\n")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:

        for i, record in enumerate(records, start=1):

            news_id = record.get("news_id", "?")
            title = clean_text(record.get("title", "No Title"))
            intro = clean_text(record.get("introtext", ""))
            detail_html = record.get("detail", "")
            created_at = record.get("created_at", "Unknown Date")

            # Convert HTML detail to plain text
            content = html_to_text(detail_html)

            # Build the post URL
            post_url = f"{BASE_URL}/news_details?newsID={news_id}"

            # Write to file
            f.write("=" * 90 + "\n")
            f.write(f"POST {i}\n")
            f.write(f"TITLE: {title}\n")
            f.write(f"DATE: {created_at}\n")
            f.write(f"URL: {post_url}\n\n")

            if intro:
                f.write(f"INTRO: {intro}\n\n")

            f.write("DATA:\n")
            f.write(content if content else "No Content")
            f.write("\n\n")

            # Progress
            if i % 25 == 0 or i == len(records):
                print(f"  [{i}/{len(records)}] posts written...")

    print(f"\n{'=' * 60}")
    print(f"DONE! {len(records)} posts saved to: {OUTPUT_FILE}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()