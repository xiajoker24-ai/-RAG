import requests
from bs4 import BeautifulSoup
import time
import urllib.parse

BASE_URL = "https://www.hufe.edu.cn/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
OUTPUT_FILE = "content.txt"
MAX_PAGES = 5


def fetch_page(url):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.encoding = resp.apparent_encoding
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        print(f"[ERROR] Failed to fetch {url}: {e}")
        return None


def extract_links(soup, base_url):
    links = set()
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        if not href or href.startswith("#") or href.startswith("javascript"):
            continue
        full_url = urllib.parse.urljoin(base_url, href)
        if full_url.startswith("https://www.hufe.edu.cn") or full_url.startswith("http://www.hufe.edu.cn"):
            if full_url.endswith((".html", ".htm", "/")) or "hufe.edu.cn/" in full_url:
                links.add(full_url.split("#")[0])
    return links


def extract_text(soup):
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def crawl():
    print(f"[INFO] Starting crawl from {BASE_URL}")
    html = fetch_page(BASE_URL)
    if not html:
        print("[ERROR] Cannot fetch the homepage, aborting.")
        return

    soup = BeautifulSoup(html, "html.parser")
    homepage_text = extract_text(soup)
    homepage_links = extract_links(soup, BASE_URL)

    print(f"[INFO] Found {len(homepage_links)} links on homepage")

    results = []
    results.append(f"=== Source: {BASE_URL} ===\n{homepage_text}\n")

    visited = {BASE_URL}
    count = 1

    for link in sorted(homepage_links):
        if count >= MAX_PAGES:
            break
        if link in visited:
            continue
        visited.add(link)
        print(f"[INFO] Crawling ({count}/{MAX_PAGES - 1}): {link}")
        page_html = fetch_page(link)
        if page_html:
            page_soup = BeautifulSoup(page_html, "html.parser")
            page_text = extract_text(page_soup)
            results.append(f"=== Source: {link} ===\n{page_text}\n")
            count += 1
        time.sleep(1)

    full_content = "\n\n".join(results)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(full_content)

    print(f"[INFO] Done! Saved content to {OUTPUT_FILE} ({len(full_content)} characters, {count} pages)")


if __name__ == "__main__":
    crawl()
