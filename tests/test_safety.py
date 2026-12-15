from src.safety import clean_plain_text, normalize_url_for_dedupe, safe_http_url


def test_clean_plain_text_removes_markup_controls_and_whitespace():
    assert clean_plain_text(" <b>Hello</b>\x00\n world ", 100) == "Hello world"


def test_safe_http_url_allows_only_absolute_http_urls():
    assert safe_http_url("HTTPS://Example.COM:443/a?q=1") == "https://example.com/a?q=1"
    assert safe_http_url("javascript:alert(1)") == ""
    assert safe_http_url("https://user:pass@example.com/") == ""
    assert safe_http_url("https://example.com/a b") == ""


def test_normalize_url_removes_tracking_fragment_and_trailing_slash():
    first = normalize_url_for_dedupe("https://EXAMPLE.com/post/?utm_source=x&id=1#part")
    second = normalize_url_for_dedupe("https://example.com/post?id=1")
    assert first == second


def test_preserves_ranges_in_technical_prose():
    assert clean_plain_text("当 1 < x 时且 y > 2 时。", 100) == "当 1 < x 时且 y > 2 时。"


def test_url_with_unicode_path_is_fetchable_and_dedupes_with_encoded_url():
    url = "https://example.com/教程?lang=中文"
    encoded = safe_http_url(url)
    assert encoded.isascii() and encoded.startswith("https://example.com/%")
    assert normalize_url_for_dedupe(encoded) == normalize_url_for_dedupe(url)
    assert not safe_http_url("https://example.com/a\0b")
    assert not safe_http_url("https://@example.com/path")
