"""Тесты записи результата (converter.formatter): два набора колонок."""
import csv
import json
from datetime import datetime
from decimal import Decimal

from openpyxl import load_workbook

from converter.formatter import (
    CARD_COLUMNS,
    DEPOSIT_COLUMNS,
    write_csv,
    write_json,
    write_xlsx,
)
from converter.parser import CardTransaction, DepositTransaction

DEPOSIT_TXS = [
    DepositTransaction(
        description="Капитализация процентов",
        operation_date="17.04.2026",
        amount=Decimal("42.03"),
    ),
]

CARD_TXS = [
    CardTransaction(
        description="Оплата товаров и услуг BORK",
        operation_datetime="30.12.2025 03:56",
        processing_date="01.01.2026",
        card_number="*6839",
        amount_operation=Decimal("-29000.00"),
        amount_contract=Decimal("-29000.00"),
    ),
    CardTransaction(
        description="Перевод между счетами одного клиента",
        operation_datetime="19.04.2026 13:10",
        processing_date="19.04.2026",
        card_number="",
        amount_operation=Decimal("-16000.00"),
        amount_contract=Decimal("-16000.00"),
    ),
]


class TestCsv:
    def test_deposit_columns(self, tmp_path):
        path = tmp_path / "out.csv"
        write_csv(DEPOSIT_TXS, path)
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh, delimiter=";"))
        assert rows[0] == DEPOSIT_COLUMNS
        assert rows[1] == ["Капитализация процентов", "17.04.2026", "42.03"]

    def test_card_columns(self, tmp_path):
        path = tmp_path / "out.csv"
        write_csv(CARD_TXS, path)
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh, delimiter=";"))
        assert rows[0] == CARD_COLUMNS
        assert rows[1] == [
            "Оплата товаров и услуг BORK", "30.12.2025 03:56", "01.01.2026",
            "*6839", "-29000.00", "-29000.00",
        ]
        assert rows[2][3] == ""  # карта не указана -> пусто


class TestJson:
    def test_card_json(self, tmp_path):
        path = tmp_path / "out.json"
        write_json(CARD_TXS, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data[0]["Дата и время операции"] == "30.12.2025 03:56"
        assert data[0]["Сумма в валюте Договора"] == -29000.0
        assert data[1]["Номер карты"] == ""

    def test_deposit_json(self, tmp_path):
        path = tmp_path / "out.json"
        write_json(DEPOSIT_TXS, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data[0]["Сумма в валюте договора"] == 42.03


class TestXlsx:
    def test_card_xlsx_formats(self, tmp_path):
        path = tmp_path / "out.xlsx"
        write_xlsx(CARD_TXS, path)
        ws = load_workbook(path).active
        assert [c.value for c in ws[1]] == CARD_COLUMNS
        assert ws.cell(row=2, column=2).value == datetime(2025, 12, 30, 3, 56)
        assert ws.cell(row=2, column=2).number_format == "DD.MM.YYYY HH:MM"
        assert ws.cell(row=2, column=3).value == datetime(2026, 1, 1)
        assert ws.cell(row=2, column=3).number_format == "DD.MM.YYYY"
        assert ws.cell(row=2, column=5).value == -29000.00
        assert "₽" in ws.cell(row=2, column=5).number_format

    def test_deposit_xlsx_date_without_time(self, tmp_path):
        path = tmp_path / "out.xlsx"
        write_xlsx(DEPOSIT_TXS, path)
        ws = load_workbook(path).active
        assert [c.value for c in ws[1]] == DEPOSIT_COLUMNS
        # времени в выписке вклада нет — дата с форматом без времени
        assert ws.cell(row=2, column=2).value == datetime(2026, 4, 17)
        assert ws.cell(row=2, column=2).number_format == "DD.MM.YYYY"
        assert ws.cell(row=2, column=3).value == 42.03
