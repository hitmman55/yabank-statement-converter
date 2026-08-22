"""Генератор синтетических PDF-макетов выписок YABANK для тестов.

Данные полностью вымышленные (см. spec.md §17). Таблицы, как и в настоящих
выписках, без линий — просто текстовые строки. Запуск:

    uv run python tests/fixtures/make_fixtures.py
"""
from pathlib import Path

from fpdf import FPDF

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
OUT_DIR = Path(__file__).parent / "input"

DEPOSIT_HEADER = ["Описание операции Дата операции Сумма в валюте", "МСК Договора"]
CARD_HEADER = [
    "Описание операции Дата и время Дата Карта Сумма в валюте Сумма в валюте",
    "операции обработки операции Договора",
    "МСК МСК",
]

DEPOSIT_PAGES = [
    [
        "Выписка по договору Исх. № 202601160000001",
        "«Договор банковского вклада до востребования для физических лиц",
        '"Сейв"» (далее — «Договор»).',
        "Входящий остаток на 13.01.2026 0,00 ₽",
        *DEPOSIT_HEADER,
        "Капитализация процентов 13.01.2026 +42,03 ₽",
        "Перевод между счетами одного клиента 14.01.2026 +3 500,00 ₽",
        "Исходящий перевод СБП, Иван Тестовый И., +7 900 000-00-00 15.01.2026 –3 000,00 ₽",
    ],
    [
        *DEPOSIT_HEADER,
        "Капитализация процентов 16.01.2026 +1 457,97 ₽",
    ],
]

CARD_PAGES = [
    [
        "Выписка по договору Исх. № 202601160000002",
        "«Банковский счёт» (далее — «Договор»).",
        "Входящий остаток на 30.12.2025 0,00 ₽",
        *CARD_HEADER,
        "Оплата товаров и услуг BORK 30.12.2025 01.01.2026 *6839 –1 500,00 ₽ –1 500,00 ₽",
        "в 03:56",
        "Входящий перевод СБП, Иван 14.01.2026 14.01.2026 +2 060,63 ₽ +2 060,63 ₽",
        "Тестовый И., +7 900 000-00-00, Т- в 11:33",
        "Банк",
        "Перевод между счетами одного 14.01.2026 14.01.2026 –60,63 ₽ –60,63 ₽",
        "клиента в 11:33",
    ],
    [
        *CARD_HEADER,
        "Оплата СБП QR (AVITO) 16.01.2026 16.01.2026 –94,00 ₽ –94,00 ₽",
        "в 23:53",
        "Входящий перевод по номеру 16.01.2026 16.01.2026 *6839 +1 594,00 ₽ +1 594,00 ₽",
        "карты (avito.ru) в 23:58",
    ],
]

DEPOSIT_TOTALS = [
    "Исходящий остаток за 16.01.2026 2 000,00 ₽",
    "Итого списаний –3 000,00 ₽",
    "Итого зачислений +5 000,00 ₽",
    "С уважением,",
]

DEPOSIT_TOTALS_BROKEN = [
    "Исходящий остаток за 16.01.2026 2 000,00 ₽",
    "Итого списаний –3 000,00 ₽",
    "Итого зачислений +9 999,99 ₽",
    "С уважением,",
]

CARD_TOTALS = [
    "Исходящий остаток за 16.01.2026 2 000,00 ₽",
    "Всего расходных операций –1 654,63 ₽",
    "Всего приходных операций +3 654,63 ₽",
    "С уважением,",
]


def build_pdf(pages: list[list[str]], totals: list[str], out_path: Path) -> None:
    pdf = FPDF()
    pdf.add_font("dejavu", fname=FONT_PATH)
    pdf.set_font("dejavu", size=9)
    for index, lines in enumerate(pages):
        pdf.add_page()
        content = list(lines)
        if index == len(pages) - 1:
            content += totals
        for line in content:
            pdf.cell(text=line)
            pdf.ln(5)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out_path))


if __name__ == "__main__":
    build_pdf(DEPOSIT_PAGES, DEPOSIT_TOTALS, OUT_DIR / "synthetic_deposit.pdf")
    build_pdf(CARD_PAGES, CARD_TOTALS, OUT_DIR / "synthetic_card.pdf")
    build_pdf(DEPOSIT_PAGES, DEPOSIT_TOTALS_BROKEN,
              OUT_DIR / "synthetic_deposit_broken_totals.pdf")
    print("Синтетические PDF-макеты записаны в", OUT_DIR)
