"""Локальный web-интерфейс: сервер стандартной библиотеки на 127.0.0.1.

Протокол намеренно простой (без multipart): страница отправляет
POST /convert?format=...&delimiter=...&name=..., телом запроса — сами
байты PDF. Ответ — готовый файл (attachment) либо 400 с текстом ошибки.
Данные никуда, кроме localhost, не уходят.
"""
import re
import tempfile
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .core import ConverterError, convert_file
from .formatter import DEFAULT_CSV_DELIMITER

INDEX_PATH = Path(__file__).parent.parent / "web" / "index.html"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # выписки — единицы мегабайт


def safe_stem(name: str) -> str:
    """Нормализует имя загруженного файла: только безопасные символы."""
    stem = Path(urllib.parse.unquote(name)).stem
    stem = re.sub(r"[^\w\-]+", "_", stem, flags=re.UNICODE).strip("_")
    return stem or "statement"


class ConverterHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        # Не пишем в лог пути и имена файлов — там могут быть личные данные
        pass

    def _send_text(self, status: int, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path not in ("/", "/index.html"):
            self._send_text(404, "Страница не найдена")
            return
        body = INDEX_PATH.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/convert":
            self._send_text(404, "Неизвестный запрос")
            return
        params = urllib.parse.parse_qs(parsed.query)
        fmt = params.get("format", ["xlsx"])[0]
        delimiter = params.get("delimiter", [DEFAULT_CSV_DELIMITER])[0]
        stem = safe_stem(params.get("name", ["statement"])[0])

        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            self._send_text(400, "Файл не получен")
            return
        if length > MAX_UPLOAD_BYTES:
            self._send_text(400, "Файл слишком большой")
            return
        payload = self.rfile.read(length)

        with tempfile.TemporaryDirectory() as tmp_dir:
            input_path = Path(tmp_dir) / f"{stem}.pdf"
            input_path.write_bytes(payload)
            output_path = Path(tmp_dir) / f"{stem}_converted.{fmt}"
            try:
                result = convert_file(input_path, output_path, delimiter=delimiter)
            except ConverterError as exc:
                self._send_text(400, str(exc))
                return
            data = result.output_path.read_bytes()
            filename = result.output_path.name

        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        quoted = urllib.parse.quote(filename)
        self.send_header(
            "Content-Disposition",
            f"attachment; filename*=UTF-8''{quoted}",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def make_server(port: int = 8739) -> ThreadingHTTPServer:
    # Только localhost: данные выписки не должны быть видны из сети
    return ThreadingHTTPServer(("127.0.0.1", port), ConverterHandler)


def serve(port: int = 8739, open_browser: bool = True) -> None:
    server = make_server(port)
    host, real_port = server.server_address[:2]
    url = f"http://{host}:{real_port}/"
    print(f"Конвертер запущен: {url} (Ctrl+C — остановить)")
    if open_browser:
        # адрес уже слушается (make_server выполнил bind), страница откроется сразу
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлено")
