import pytest
from unittest.mock import patch, MagicMock
from src.web_fetcher import clean_html, extract_pdf_text, fetch_page_content


def test_clean_html():
    raw_html = """
    <html>
        <head><style>body { color: red; }</style></head>
        <body>
            <nav>Menu link</nav>
            <script>console.log("secret");</script>
            <h1>Dotační výzva pro obce a firmy</h1>
            <p>Tato výzva podporuje modernizaci a <strong>energetické úspory</strong>.</p>
            <footer>Copyright 2026</footer>
        </body>
    </html>
    """
    cleaned = clean_html(raw_html)
    assert "Dotační výzva pro obce a firmy" in cleaned
    assert "energetické úspory" in cleaned
    assert "console.log" not in cleaned
    assert "Menu link" not in cleaned


@patch("src.web_fetcher.requests.get")
def test_fetch_page_content_html_success(mock_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.headers = {"Content-Type": "text/html; charset=utf-8"}
    mock_response.apparent_encoding = "utf-8"
    mock_response.text = "<html><body><h1>Testovací výzva</h1></body></html>"
    mock_get.return_value = mock_response

    text, pdf_links = fetch_page_content("https://example.gov.cz/vyzva")
    assert text is not None
    assert "Testovací výzva" in text


@patch("src.web_fetcher.requests.get")
def test_fetch_page_content_error_handling(mock_get):
    mock_get.side_effect = Exception("Connection timeout")
    text, pdf_links = fetch_page_content("https://invalid-domain-xyz.gov.cz")
    assert text is None
    assert pdf_links == []
