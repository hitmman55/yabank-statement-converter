"""Тесты локального web-интерфейса (converter.web)."""
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import converter.web
from converter.web import make_server, serve

INPUT_PDF = Path(__file__).parent / "fixtures" / "input" / "synthetic_card.pdf"


@pytest.fixture(scope="module")
def base_url():
    server = make_server(port=0)  # свободный порт
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()


class TestWebServer:
    def test_binds_localhost_only(self, base_url):
        assert base_url.startswith("http://127.0.0.1:")

    def test_index_page_names_bank_and_privacy_note(self, base_url):
        with urllib.request.urlopen(f"{base_url}/") as resp:
            html = resp.read().decode("utf-8")
        assert resp.status == 200
        assert "Конвертер банковской выписки Яндекс Банк" in html
        assert "не отправляются на сервер" in html  # текст о приватности

    def test_convert_returns_csv_attachment(self, base_url):
        req = urllib.request.Request(
            f"{base_url}/convert?format=csv&delimiter=%3B&name=statement.pdf",
            data=INPUT_PDF.read_bytes(),
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            body = resp.read().decode("utf-8-sig")
            disposition = resp.headers["Content-Disposition"]
        assert "statement_converted.csv" in disposition
        assert body.splitlines()[0].startswith("Описание операции;")
        assert len(body.splitlines()) == 6  # заголовок + 5 операций

    def test_convert_xlsx_default_format(self, base_url):
        req = urllib.request.Request(
            f"{base_url}/convert?name=statement.pdf",
            data=INPUT_PDF.read_bytes(),
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            first_bytes = resp.read(4)
            disposition = resp.headers["Content-Disposition"]
        assert "statement_converted.xlsx" in disposition
        assert first_bytes[:2] == b"PK"  # XLSX = zip-контейнер

    def test_invalid_file_returns_400_with_message(self, base_url):
        req = urllib.request.Request(
            f"{base_url}/convert?format=csv&name=broken.pdf",
            data="это не PDF".encode("utf-8"),
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            urllib.request.urlopen(req)
        assert excinfo.value.code == 400
        message = excinfo.value.read().decode("utf-8")
        assert "Traceback" not in message
        assert message  # понятное сообщение об ошибке

    def test_unsafe_filename_normalized(self, base_url):
        req = urllib.request.Request(
            f"{base_url}/convert?format=csv&name=..%2F..%2Fevil.pdf",
            data=INPUT_PDF.read_bytes(),
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            disposition = resp.headers["Content-Disposition"]
        assert "/" not in disposition and ".." not in disposition

    def test_serve_opens_browser_on_started_server(self, monkeypatch):
        """--web должен сам открыть браузер на уже слушающем адресе."""
        opened = []
        monkeypatch.setattr(
            converter.web.webbrowser, "open", lambda url: opened.append(url)
        )

        class FakeServer:
            server_address = ("127.0.0.1", 9999)

            def serve_forever(self):
                assert opened == ["http://127.0.0.1:9999/"]
                raise KeyboardInterrupt

        monkeypatch.setattr(converter.web, "make_server", lambda port: FakeServer())
        serve(port=0)
        assert opened == ["http://127.0.0.1:9999/"]

    def test_serve_can_skip_browser(self, monkeypatch):
        opened = []
        monkeypatch.setattr(
            converter.web.webbrowser, "open", lambda url: opened.append(url)
        )

        class FakeServer:
            server_address = ("127.0.0.1", 9999)

            def serve_forever(self):
                raise KeyboardInterrupt

        monkeypatch.setattr(converter.web, "make_server", lambda port: FakeServer())
        serve(port=0, open_browser=False)
        assert opened == []
