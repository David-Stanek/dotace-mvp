import io
import logging
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
from urllib.parse import urljoin, urlparse
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}

MAX_TEXT_LENGTH = 50000


def clean_html(html_content: str) -> str:
    soup = BeautifulSoup(html_content, "html.parser")
    for element in soup(["script", "style", "nav", "header", "footer", "aside", "iframe", "noscript", "svg"]):
        element.decompose()

    text = soup.get_text(separator="\n")
    lines = (line.strip() for line in text.splitlines())
    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
    cleaned_text = "\n".join(chunk for chunk in chunks if chunk)
    return cleaned_text[:MAX_TEXT_LENGTH]


import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def check_url_working(url: str, timeout: int = 5) -> bool:
    """Ověří, zda URL adresa reálně existuje a vrací kód 200/3xx (nevrací 404/500)."""
    if not url or not url.startswith("http"):
        return False
    try:
        res = requests.head(url, headers=HEADERS, timeout=timeout, allow_redirects=True, verify=False)
        if res.status_code < 400:
            return True
        res_get = requests.get(url, headers=HEADERS, timeout=timeout, stream=True, allow_redirects=True, verify=False)
        return res_get.status_code < 400
    except Exception as e:
        logger.debug(f"Kontrola dostupnosti URL {url} selhala: {e}")
        return False


def extract_pdf_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    text_parts = []
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text_parts.append(page_text)
    full_text = "\n".join(text_parts)
    return full_text[:MAX_TEXT_LENGTH]


def find_pdf_links(html_content: str, base_url: str, max_links: int = 3) -> list[str]:
    """Vyhledá na HTML stránce odkazy na PDF přílohy/pravidla výzvy."""
    soup = BeautifulSoup(html_content, "html.parser")
    pdf_urls = []
    seen = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        full_url = urljoin(base_url, href)
        
        if full_url in seen:
            continue

        link_text = a_tag.get_text().lower()
        href_lower = href.lower()

        if href_lower.endswith(".pdf") or "pdf" in href_lower or "priloha" in link_text or "pravidla" in link_text:
            seen.add(full_url)
            pdf_urls.append(full_url)
            if len(pdf_urls) >= max_links:
                break

    return pdf_urls


def fetch_page_content(
    url: str, timeout: int = 15, fetch_attached_pdfs: bool = True
) -> Tuple[Optional[str], list[str]]:
    """
    Stáhne obsah z URL (HTML nebo PDF) a stahuje i připojené PDF soubory (pravidla/text výzvy).
    Vrací dvojici (extrahovaný_text, seznam_pdf_odkazů).
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True, verify=False)
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()

        if "application/pdf" in content_type or url.lower().endswith(".pdf"):
            logger.info(f"Stahuji přímé PDF z {url}")
            text = extract_pdf_text(response.content)
            if not text.strip():
                return None, []
            return text, [url]

        response.encoding = response.apparent_encoding or "utf-8"
        main_text = clean_html(response.text)
        pdf_links = []

        if fetch_attached_pdfs:
            pdf_links = find_pdf_links(response.text, url, max_links=3)
            logger.info(f"Nalezeno {len(pdf_links)} PDF příloh na stránce {url}")

            pdf_texts = []
            for pdf_url in pdf_links:
                try:
                    logger.info(f"Stahuji připojenou PDF přílohu: {pdf_url}")
                    p_resp = requests.get(pdf_url, headers=HEADERS, timeout=10, verify=False)
                    if p_resp.status_code < 400:
                        p_text = extract_pdf_text(p_resp.content)
                        if p_text.strip():
                            pdf_texts.append(f"\n--- PDF PŘÍLOHA/PRAVIDLA ({pdf_url}) ---\n{p_text[:15000]}")
                except Exception as p_err:
                    logger.warning(f"Nepodařilo se stáhnout PDF přílohu {pdf_url}: {p_err}")

            if pdf_texts:
                main_text += "\n\n" + "\n".join(pdf_texts)

        if not main_text.strip():
            logger.warning(f"Stránka na {url} po vyčištění neobsahuje žádný text.")
            return None, pdf_links

        return main_text[:MAX_TEXT_LENGTH], pdf_links

    except Exception as e:
        logger.warning(f"Nepodařilo se stáhnout obsah z URL {url}: {e}")
        return None, []
