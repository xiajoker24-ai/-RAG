"""
爬虫模块 —— 负责从 https://www.hufe.edu.cn/ 爬取页面文本数据
功能：页面抓取、HTML 清洗、正文提取、去重去噪
"""
import requests
from bs4 import BeautifulSoup
import time
import urllib.parse
from app.config import CRAWL_BASE_URL, CRAWL_MAX_PAGES, CRAWL_OUTPUT_FILE

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


def fetch_page(url: str, timeout: int = 15) -> str | None:
    """请求单个页面，返回 HTML 文本"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.encoding = resp.apparent_encoding
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        print(f"[爬虫] 请求失败 {url}: {e}")
        return None


def extract_links(soup: BeautifulSoup, base_url: str) -> set[str]:
    """从 BeautifulSoup 对象中提取同域名的有效链接"""
    links = set()
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        if not href or href.startswith("#") or href.startswith("javascript"):
            continue
        full_url = urllib.parse.urljoin(base_url, href)
        if "hufe.edu.cn" in full_url:
            clean_url = full_url.split("#")[0]
            links.add(clean_url)
    return links


def extract_text(soup: BeautifulSoup) -> str:
    """
    从 HTML 中提取正文文本
    去除 script、style、noscript 等标签，清洗空白行
    """
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def deduplicate_texts(texts: list[str]) -> list[str]:
    """对提取的文本列表做简单去重"""
    seen = set()
    result = []
    for text in texts:
        key = text[:200]
        if key not in seen:
            seen.add(key)
            result.append(text)
    return result


def crawl() -> dict:
    """
    主爬取流程
    1. 先爬首页，提取所有链接
    2. 依次爬取子页面（受 MAX_PAGES 限制）
    3. 清洗、去重后写入 content.txt
    返回: {"pages": 页数, "chars": 字符数, "links": 发现链接数}
    """
    print(f"[爬虫] 开始爬取 {CRAWL_BASE_URL}")

    html = fetch_page(CRAWL_BASE_URL)
    if not html:
        raise RuntimeError("无法访问首页，爬虫终止")

    soup = BeautifulSoup(html, "html.parser")
    homepage_text = extract_text(soup)
    homepage_links = extract_links(soup, CRAWL_BASE_URL)

    print(f"[爬虫] 首页发现 {len(homepage_links)} 个链接")

    all_texts = [homepage_text]
    visited = {CRAWL_BASE_URL}
    page_count = 1

    for link in sorted(homepage_links):
        if page_count >= CRAWL_MAX_PAGES:
            break
        if link in visited:
            continue
        if not link.startswith(("http://", "https://")):
            continue

        visited.add(link)
        print(f"[爬虫] 正在爬取 ({page_count}/{CRAWL_MAX_PAGES - 1}): {link}")

        page_html = fetch_page(link)
        if page_html:
            page_soup = BeautifulSoup(page_html, "html.parser")
            page_text = extract_text(page_soup)
            if len(page_text) > 50:
                all_texts.append(page_text)
                page_count += 1

        time.sleep(0.5)

    all_texts = deduplicate_texts(all_texts)

    full_content = "\n\n".join(
        f"=== 来源: {CRAWL_BASE_URL} (第{i+1}页) ===\n{text}\n"
        for i, text in enumerate(all_texts)
    )

    with open(CRAWL_OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(full_content)

    result = {
        "pages": len(all_texts),
        "chars": len(full_content),
        "links": len(homepage_links),
    }
    print(f"[爬虫] 完成！共 {result['pages']} 页，{result['chars']} 字符")
    return result
