"""Тесты CLI (converter.py) — запуск как у пользователя, через subprocess."""
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
INPUT_PDF = PROJECT_ROOT / "tests" / "fixtures" / "input" / "synthetic_deposit.pdf"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "converter.py"), *args],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
    )


class TestCli:
    def test_convert_to_explicit_output(self, tmp_path):
        out = tmp_path / "result.csv"
        proc = run_cli(str(INPUT_PDF), str(out))
        assert proc.returncode == 0, proc.stderr
        assert out.exists()
        assert "4" in proc.stdout  # количество операций упомянуто

    def test_default_output_is_xlsx_next_to_input(self, tmp_path):
        src = tmp_path / "statement.pdf"
        src.write_bytes(INPUT_PDF.read_bytes())
        proc = run_cli(str(src))
        assert proc.returncode == 0, proc.stderr
        assert (tmp_path / "statement_converted.xlsx").exists()

    def test_csv_delimiter_option(self, tmp_path):
        out = tmp_path / "result.csv"
        proc = run_cli(str(INPUT_PDF), str(out), "--delimiter", ",")
        assert proc.returncode == 0, proc.stderr
        header = out.read_text(encoding="utf-8-sig").splitlines()[0]
        assert "Описание операции,Дата операции" in header

    def test_missing_file_friendly_error(self, tmp_path):
        proc = run_cli(str(tmp_path / "no_such.pdf"), str(tmp_path / "out.xlsx"))
        assert proc.returncode == 1
        assert "не найден" in proc.stderr
        assert "Traceback" not in proc.stderr  # без stack trace для пользователя

    def test_unsupported_output_friendly_error(self, tmp_path):
        proc = run_cli(str(INPUT_PDF), str(tmp_path / "out.docx"))
        assert proc.returncode == 1
        assert "формат" in proc.stderr
        assert "Traceback" not in proc.stderr
