"""Тесты разбора выписки YABANK (модуль converter.parser).

Два типа выписки: «Вклад» (Сейв) и «Карта» (банковский счёт).
Таблицы в PDF без линий — разбор построчный, по тексту.
"""
from decimal import Decimal

import pytest

from converter.parser import (
    CARD,
    DEPOSIT,
    detect_statement_type,
    parse_amount,
    parse_card_lines,
    parse_deposit_lines,
    parse_totals,
)


class TestParseAmount:
    def test_negative_with_en_dash_and_thousands(self):
        # Минус в выписке — длинное тире (en dash), десятичная — запятая
        assert parse_amount("–29 000,00 ₽") == Decimal("-29000.00")

    def test_positive_small(self):
        assert parse_amount("+10,95 ₽") == Decimal("10.95")

    def test_totals_format_no_sign(self):
        assert parse_amount("33 314,09 ₽") == Decimal("33314.09")

    def test_invalid_raises_value_error(self):
        with pytest.raises(ValueError):
            parse_amount("не число")


class TestDetectStatementType:
    def test_deposit_by_header(self):
        text = "…\nОписание операции Дата операции Сумма в валюте\nМСК Договора\n…"
        assert detect_statement_type(text) == DEPOSIT

    def test_card_by_header(self):
        text = (
            "…\nОписание операции Дата и время Дата Карта Сумма в валюте "
            "Сумма в валюте\nоперации обработки операции Договора\nМСК МСК\n…"
        )
        assert detect_statement_type(text) == CARD

    def test_unknown_returns_none(self):
        assert detect_statement_type("какой-то другой документ") is None


DEPOSIT_LINES = [
    "Описание операции Дата операции Сумма в валюте",
    "МСК Договора",
    "Капитализация процентов 17.04.2026 +42,03 ₽",
    "Исходящий перевод СБП, Олли Тестовая В, +7 900 000-00-00 18.04.2026 –66 000,00 ₽",
    "Исходящий остаток за 21.08.2026 109 311,19 ₽",  # итоги — не импортировать
    "Итого списаний –4 677 634,54 ₽",
    "С уважением,",
]


class TestParseDepositLines:
    def test_rows_extracted_headers_and_totals_skipped(self):
        txs = parse_deposit_lines(DEPOSIT_LINES)
        assert len(txs) == 2
        first = txs[0]
        assert first.description == "Капитализация процентов"
        assert first.operation_date == "17.04.2026"
        assert first.amount == Decimal("42.03")
        assert txs[1].amount == Decimal("-66000.00")


CARD_LINES = [
    "Описание операции Дата и время Дата Карта Сумма в валюте Сумма в валюте",
    "операции обработки операции Договора",
    "МСК МСК",
    "Входящий перевод СБП, Николай 19.04.2026 19.04.2026 +8 360,00 ₽ +8 360,00 ₽",
    "Тестович Р., +7 900 000-00-00, Т- в 11:33",
    "Банк",
    "Входящий перевод по номеру 19.04.2026 20.04.2026 *6839 +4 692,00 ₽ +4 692,00 ₽",
    "карты (avito.ru) в 21:35",
    "Оплата СБП QR (AVITO) 20.04.2026 20.04.2026 –94,00 ₽ –94,00 ₽",
    "в 23:53",
    "Исходящий остаток за 21.08.2026 51 490,00 ₽",
    "Всего расходных операций –7 064 922,49 ₽",
]


class TestParseCardLines:
    def test_multiline_description_and_time_on_continuation(self):
        txs = parse_card_lines(CARD_LINES)
        assert len(txs) == 3
        first = txs[0]
        assert first.description == (
            "Входящий перевод СБП, Николай Тестович Р., +7 900 000-00-00, Т- Банк"
        )
        assert first.operation_datetime == "19.04.2026 11:33"
        assert first.processing_date == "19.04.2026"
        assert first.card_number == ""
        assert first.amount_operation == Decimal("8360.00")
        assert first.amount_contract == Decimal("8360.00")

    def test_card_number_captured(self):
        txs = parse_card_lines(CARD_LINES)
        assert txs[1].card_number == "*6839"
        assert txs[1].processing_date == "20.04.2026"
        assert txs[1].operation_datetime == "19.04.2026 21:35"

    def test_time_alone_on_line(self):
        txs = parse_card_lines(CARD_LINES)
        assert txs[2].operation_datetime == "20.04.2026 23:53"
        assert txs[2].description == "Оплата СБП QR (AVITO)"


class TestParseTotals:
    def test_deposit_labels(self):
        text = (
            "Входящий остаток на 01.01.2026 33 314,09 ₽\n"
            "...\n"
            "Исходящий остаток за 21.08.2026 109 311,19 ₽\n"
            "Итого списаний –4 677 634,54 ₽\n"
            "Итого зачислений +4 753 631,64 ₽\n"
        )
        totals = parse_totals(text)
        assert totals.start_balance == Decimal("33314.09")
        assert totals.end_balance == Decimal("109311.19")
        assert totals.total_debited == Decimal("4677634.54")
        assert totals.total_credited == Decimal("4753631.64")

    def test_card_labels(self):
        text = (
            "Входящий остаток на 01.01.2026 32 262,00 ₽\n"
            "Исходящий остаток за 21.08.2026 51 490,00 ₽\n"
            "Всего расходных операций –7 064 922,49 ₽\n"
            "Всего приходных операций +7 084 150,49 ₽\n"
        )
        totals = parse_totals(text)
        assert totals.start_balance == Decimal("32262.00")
        assert totals.total_debited == Decimal("7064922.49")
        assert totals.total_credited == Decimal("7084150.49")
        assert totals.end_balance == Decimal("51490.00")

    def test_missing_totals_returns_none(self):
        assert parse_totals("страница без итогов") is None
