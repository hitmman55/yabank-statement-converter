"""Разбор PDF-выписки YABANK: построчный, таблицы в PDF без линий.

Два типа выписки:
- «Вклад» (продукт «Сейв»): описание, дата операции, сумма;
- «Карта» (банковский счёт): описание в несколько строк, время операции
  на строке-продолжении («в 11:33»), даты операции/обработки, карта,
  две суммы.
"""
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional, Union

DEPOSIT = "deposit"
CARD = "card"

# Обычные, неразрывные и узкие пробелы — разделители разрядов в суммах
_SPACE_CHARS = "     "

_DATE = r"\d{2}\.\d{2}\.\d{4}"
_AMOUNT = r"[+–-]?\d[\d     ]*,\d{2} ₽"


def parse_amount(text: str) -> Decimal:
    """Преобразует сумму («–29 000,00 ₽», «+10,95 ₽») в Decimal.

    Минус в выписке — длинное тире (en dash), десятичный разделитель — запятая.
    """
    cleaned = text.replace("₽", "").replace("–", "-").replace(",", ".")
    for ch in _SPACE_CHARS:
        cleaned = cleaned.replace(ch, "")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"Не удалось разобрать сумму: {text!r}") from None


@dataclass
class DepositTransaction:
    description: str
    operation_date: str  # «DD.MM.YYYY» — времени в выписке вклада нет
    amount: Decimal      # Сумма в валюте Договора


@dataclass
class CardTransaction:
    description: str
    operation_datetime: str  # «DD.MM.YYYY HH:MM»
    processing_date: str     # «DD.MM.YYYY»
    card_number: str         # «*6839» или пусто
    amount_operation: Decimal
    amount_contract: Decimal


_CARD_HEADER_RE = re.compile(
    r"Описание операции Дата и время Дата Карта Сумма в валюте"
)
_DEPOSIT_HEADER_RE = re.compile(r"Описание операции Дата операции Сумма в валюте")


def detect_statement_type(text: str) -> Optional[str]:
    """Определяет тип выписки по строке заголовка таблицы."""
    if _CARD_HEADER_RE.search(text):
        return CARD
    if _DEPOSIT_HEADER_RE.search(text):
        return DEPOSIT
    return None


# Строки, которые не являются операциями ни в одном типе выписки
_SKIP_PREFIXES = (
    "Описание операции ",      # первая строка заголовка
    "Входящий остаток на",
    "АО «Яндекс Банк»",
    "Страница ",
)
_SKIP_EXACT = {
    "МСК Договора",            # вторые строки заголовков
    "операции обработки операции Договора",
    "МСК МСК",
}
_STOP_PREFIX = "Исходящий остаток за"  # дальше только итоги и подписи

_DEPOSIT_ROW_RE = re.compile(rf"^(.*?) ({_DATE}) ({_AMOUNT})$")
_CARD_ROW_RE = re.compile(
    rf"^(.*?) ?({_DATE}) ({_DATE})(?: (\*\d+))? ({_AMOUNT}) ({_AMOUNT})$"
)
_TIME_TAIL_RE = re.compile(r"(?:^| )в (\d{2}:\d{2})$")


def _skippable(line: str) -> bool:
    return line.startswith(_SKIP_PREFIXES) or line in _SKIP_EXACT


def parse_deposit_lines(lines: list[str]) -> list[DepositTransaction]:
    transactions: list[DepositTransaction] = []
    for raw in lines:
        line = raw.strip()
        if not line or _skippable(line):
            continue
        if line.startswith(_STOP_PREFIX):
            break
        match = _DEPOSIT_ROW_RE.match(line)
        if match:
            description, date, amount = match.groups()
            transactions.append(
                DepositTransaction(
                    description=description.strip(),
                    operation_date=date,
                    amount=parse_amount(amount),
                )
            )
        elif transactions:
            # перенос описания на следующую строку
            transactions[-1].description += " " + line
    return transactions


def parse_card_lines(lines: list[str]) -> list[CardTransaction]:
    transactions: list[CardTransaction] = []
    pending_time: dict[int, str] = {}

    def set_time(tx_index: int, time_str: str) -> None:
        if tx_index >= 0 and tx_index not in pending_time:
            pending_time[tx_index] = time_str

    for raw in lines:
        line = raw.strip()
        if not line or _skippable(line):
            continue
        if line.startswith(_STOP_PREFIX):
            break
        match = _CARD_ROW_RE.match(line)
        if match:
            description, op_date, proc_date, card, amount_op, amount_contract = (
                match.groups()
            )
            transactions.append(
                CardTransaction(
                    description=description.strip(),
                    operation_datetime=op_date,  # время добавится со строки «в HH:MM»
                    processing_date=proc_date,
                    card_number=card or "",
                    amount_operation=parse_amount(amount_op),
                    amount_contract=parse_amount(amount_contract),
                )
            )
            continue
        if not transactions:
            continue  # преамбула первой страницы до заголовка
        time_match = _TIME_TAIL_RE.search(line)
        if time_match:
            set_time(len(transactions) - 1, time_match.group(1))
            line = line[: time_match.start()].strip()
        if line:
            transactions[-1].description += " " + line

    for index, time_str in pending_time.items():
        transactions[index].operation_datetime += f" {time_str}"
    return transactions


@dataclass
class Totals:
    start_balance: Decimal    # Входящий остаток
    total_credited: Decimal   # Итого зачислений / Всего приходных операций
    total_debited: Decimal    # Итого списаний / Всего расходных операций (модуль)
    end_balance: Decimal      # Исходящий остаток


_TOTALS_PATTERNS = {
    "start_balance": rf"Входящий остаток на {_DATE}\s+(.+?)\s*$",
    "end_balance": rf"Исходящий остаток за {_DATE}\s+(.+?)\s*$",
    "total_debited": r"(?:Итого списаний|Всего расходных операций)\s+(.+?)\s*$",
    "total_credited": r"(?:Итого зачислений|Всего приходных операций)\s+(.+?)\s*$",
}


def parse_totals(text: str) -> Optional[Totals]:
    """Ищет строки итогов (метки различаются у вклада и карты)."""
    values = {}
    for field, pattern in _TOTALS_PATTERNS.items():
        match = re.search(pattern, text, re.MULTILINE)
        if not match:
            return None
        values[field] = parse_amount(match.group(1))
    values["total_debited"] = abs(values["total_debited"])
    return Totals(**values)


ParsedStatement = tuple[
    str, Union[list[DepositTransaction], list[CardTransaction]], Optional[Totals]
]


def parse_statement(path: Union[str, Path]) -> ParsedStatement:
    """Читает PDF-выписку: (тип, операции, итоги)."""
    import pdfplumber  # импорт здесь, чтобы юнит-тесты не тянули pdfplumber

    with pdfplumber.open(path) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)

    statement_type = detect_statement_type(text)
    if statement_type is None:
        raise ValueError("Не найден заголовок таблицы операций Яндекс Банка")
    lines = text.split("\n")
    if statement_type == CARD:
        transactions = parse_card_lines(lines)
    else:
        transactions = parse_deposit_lines(lines)
    return statement_type, transactions, parse_totals(text)
