"""Сквозные тесты конвертации: синтетические PDF обоих типов выписки."""
import csv
import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from converter.core import ConverterError, convert_file

FIXTURES = Path(__file__).parent / "fixtures"
DEPOSIT_PDF = FIXTURES / "input" / "synthetic_deposit.pdf"
CARD_PDF = FIXTURES / "input" / "synthetic_card.pdf"
BROKEN_PDF = FIXTURES / "input" / "synthetic_deposit_broken_totals.pdf"
EXPECTED_DEPOSIT_CSV = FIXTURES / "expected" / "synthetic_deposit.csv"
EXPECTED_CARD_CSV = FIXTURES / "expected" / "synthetic_card.csv"


def read_csv_rows(path: Path, delimiter: str = ";") -> list[list[str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.reader(fh, delimiter=delimiter))


class TestBasicConversion:
    def test_deposit_conversion_matches_expected(self, tmp_path):
        out = tmp_path / "result.csv"
        result = convert_file(DEPOSIT_PDF, out)
        assert result.problems == []
        assert result.statement_type == "deposit"
        assert read_csv_rows(out) == read_csv_rows(EXPECTED_DEPOSIT_CSV)

    def test_card_conversion_matches_expected(self, tmp_path):
        out = tmp_path / "result.csv"
        result = convert_file(CARD_PDF, out)
        assert result.problems == []
        assert result.statement_type == "card"
        assert read_csv_rows(out) == read_csv_rows(EXPECTED_CARD_CSV)

    def test_card_json(self, tmp_path):
        out = tmp_path / "result.json"
        convert_file(CARD_PDF, out)
        data = json.loads(out.read_text(encoding="utf-8"))
        assert len(data) == 5
        assert data[0]["Дата и время операции"] == "30.12.2025 03:56"

    def test_card_xlsx_default_format(self, tmp_path):
        out = tmp_path / "result.xlsx"
        result = convert_file(CARD_PDF, out)
        assert result.problems == []
        ws = load_workbook(out).active
        expected_rows = read_csv_rows(EXPECTED_CARD_CSV)
        assert ws.max_row == len(expected_rows)
        assert [c.value for c in ws[1]] == expected_rows[0]
        assert ws.cell(row=2, column=4).value == "*6839"

    def test_csv_custom_delimiter(self, tmp_path):
        out = tmp_path / "result.csv"
        convert_file(DEPOSIT_PDF, out, delimiter=",")
        rows = read_csv_rows(out, delimiter=",")
        assert rows == read_csv_rows(EXPECTED_DEPOSIT_CSV)

    def test_output_path_defaults_to_converted_suffix(self, tmp_path):
        src = tmp_path / "statement.pdf"
        src.write_bytes(DEPOSIT_PDF.read_bytes())
        result = convert_file(src)
        assert result.output_path == tmp_path / "statement_converted.xlsx"
        assert result.output_path.exists()


class TestVerification:
    def test_broken_totals_convert_with_explicit_mark(self, tmp_path):
        out = tmp_path / "result.xlsx"
        result = convert_file(BROKEN_PDF, out)
        assert result.problems  # расхождение найдено
        marked = tmp_path / "result_VERIFICATION_FAILED.xlsx"
        assert result.output_path == marked
        assert marked.exists()


class TestUserErrors:
    def test_missing_file(self, tmp_path):
        with pytest.raises(ConverterError, match="не найден"):
            convert_file(tmp_path / "no_such.pdf", tmp_path / "out.xlsx")

    def test_unsupported_input_format(self, tmp_path):
        src = tmp_path / "statement.docx"
        src.write_text("не pdf")
        with pytest.raises(ConverterError, match="PDF"):
            convert_file(src, tmp_path / "out.xlsx")

    def test_unsupported_output_format(self, tmp_path):
        with pytest.raises(ConverterError, match="формат"):
            convert_file(DEPOSIT_PDF, tmp_path / "out.docx")

    def test_empty_file(self, tmp_path):
        src = tmp_path / "empty.pdf"
        src.write_bytes(b"")
        with pytest.raises(ConverterError, match="пуст"):
            convert_file(src, tmp_path / "out.xlsx")

    def test_pdf_without_statement_table(self, tmp_path):
        src = tmp_path / "other.pdf"
        src.write_bytes(_minimal_pdf_bytes())
        with pytest.raises(ConverterError, match="выписки"):
            convert_file(src, tmp_path / "out.xlsx")


def _minimal_pdf_bytes() -> bytes:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(text="Just a PDF")
    return bytes(pdf.output())
