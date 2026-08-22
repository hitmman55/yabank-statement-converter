"""Скрипты запуска в один щелчок — единая точка входа для неспециалистов."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
BAT = PROJECT_ROOT / "start_windows.bat"
SH = PROJECT_ROOT / "start_linux_mac.sh"


class TestLaunchers:
    def test_windows_launcher_exists_and_starts_web_ui(self):
        text = BAT.read_text(encoding="utf-8")
        assert "converter.py --web" in text
        assert "requirements.txt" in text  # первый запуск ставит зависимости

    def test_windows_launcher_is_ascii_only(self):
        """cmd.exe разбирает .bat в OEM-кодировке (cp866 и т.п.):
        любые не-ASCII байты ломают парсинг команд. Только транслит."""
        raw = BAT.read_bytes()
        assert all(b < 128 for b in raw), "в start_windows.bat есть не-ASCII символы"

    def test_windows_launcher_uses_crlf(self):
        """Канонические для cmd.exe окончания строк — CRLF; голый LF в блоках
        со скобками изредка ломает разбор."""
        raw = BAT.read_bytes()
        assert b"\r\n" in raw
        assert b"\n" not in raw.replace(b"\r\n", b"")

    def test_unix_launcher_exists_and_starts_web_ui(self):
        text = SH.read_text(encoding="utf-8")
        assert "converter.py --web" in text
        assert "requirements.txt" in text
        assert os.access(SH, os.X_OK)  # исполняемый бит для запуска щелчком

    def test_readme_mentions_launchers(self):
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        assert "start_windows.bat" in readme
        assert "start_linux_mac.sh" in readme
