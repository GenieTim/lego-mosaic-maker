import gzip
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import update_lego_parts_data as updater

CSV = b"id,name\n0,Black\n"
PAGE = b"""<html><body>
<a href="/media/colors.csv.zip?1">zip</a>
<a href="/media/colors.csv.gz?1">CSV (GZIP)</a>
<a href="https://example.org/parts.csv.gz">gzip</a>
<a>gzip without a link</a>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = {
            "/downloads/": PAGE,
            "/media/colors.csv.gz?1": gzip.compress(CSV),
        }.get(self.path)
        self.send_response(200 if body else 404)
        self.end_headers()
        self.wfile.write(body or b"")

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    with HTTPServer(("127.0.0.1", 0), Handler) as httpd:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{httpd.server_port}"
        httpd.shutdown()


@pytest.fixture
def local_downloads_page(server, monkeypatch):
    """Send the request for the downloads page to the local server."""
    get = updater.requests.get
    monkeypatch.setattr(
        updater.requests,
        "get",
        lambda url, **kwargs: get(
            url.replace("https://rebrickable.com", server), **kwargs
        ),
    )


def test_finds_only_gzip_links(local_downloads_page):
    assert updater.get_gzip_download_links() == [
        "https://rebrickable.com/media/colors.csv.gz?1",
        "https://example.org/parts.csv.gz",
    ]


def test_downloads_and_extracts_csv(server, tmp_path):
    url = f"{server}/media/colors.csv.gz?1"

    assert updater.download_and_extract_file(url, str(tmp_path))
    assert (tmp_path / "colors.csv").read_bytes() == CSV


def test_reports_failed_download(server, tmp_path):
    assert not updater.download_and_extract_file(f"{server}/nope.gz", str(tmp_path))
    assert list(tmp_path.iterdir()) == []
