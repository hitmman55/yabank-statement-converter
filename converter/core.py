"""Бизнес-логика конвертера: сортировка, сверка с итогами, convert_file."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional, Sequence, Union

from .formatter import (
    DEFAULT_CSV_DELIMITER,
    AnyTransaction,
    write_csv,
    write_json,
    write_xlsx,
)
from .parser import CardTransaction, Totals, parse_statement


class ConverterError(Exception):
    """Ожидаемая пользовательская ошибка с понятным сообщением."""


def _tx_amount(tx: AnyTransaction) -> Decimal:
    return tx.amount_contract if isinstance(tx, CardTransaction) else tx.amount


def _sort_key(tx: AnyTransaction) -> datetime:
    if isinstance(tx, CardTransaction):
        value, fmt = tx.operation_datetime, "%d.%m.%Y %H:%M"
        if " " not in value:  # защита: вдруг время не нашлось
            fmt = "%d.%m.%Y"
    else:
        value, fmt = tx.operation_date, "%d.%m.%Y"
    return datetime.strptime(value, fmt)


def sort_transactions(transactions: list) -> list:
    """Сортирует от старых к новым.

    Выписки Яндекс Банка уже идут от старых к новым, поэтому устойчивая
    (stable) сортировка сохраняет порядок банка при равных датах.
    """
    return sorted(transactions, key=_sort_key)


def verify_statement(
    transactions: Sequence[AnyTransaction], totals: Optional[Totals]
) -> list[str]:
    """Сверяет суммы операций с итогами банка.

    Возвращает список расхождений; пустой список — проверка пройдена.
    """
    if totals is None:
        return ["В файле не найдены строки итогов (Входящий/Исходящий остаток)"]

    amounts = [_tx_amount(tx) for tx in transactions]
    credited = sum((a for a in amounts if a > 0), Decimal("0"))
    debited = -sum((a for a in amounts if a < 0), Decimal("0"))
    problems = []
    if credited != totals.total_credited:
        problems.append(
            f"Итого зачислений по операциям {credited}, "
            f"в итогах банка {totals.total_credited}"
        )
    if debited != totals.total_debited:
        problems.append(
            f"Итого списаний по операциям {debited}, "
            f"в итогах банка {totals.total_debited}"
        )
    expected_end = totals.start_balance + totals.total_credited - totals.total_debited
    if expected_end != totals.end_balance:
        problems.append(
            f"Исходящий остаток {totals.end_balance} не сходится "
            f"с расчётом {expected_end}"
        )
    return problems


VERIFICATION_FAILED_MARK = "_VERIFICATION_FAILED"

_WRITERS = {
    "xlsx": write_xlsx,
    "csv": write_csv,
    "json": write_json,
}


@dataclass
class ConversionResult:
    output_path: Path
    statement_type: str  # "deposit" | "card"
    problems: list[str]  # пусто — сверка с итогами банка пройдена
    row_count: int


def convert_file(
    input_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    delimiter: str = DEFAULT_CSV_DELIMITER,
) -> ConversionResult:
    """Конвертирует PDF-выписку Яндекс Банка (вклад или карта) в XLSX/CSV/JSON.

    Тип выписки определяется автоматически. Формат результата — по расширению
    output_path; без output_path результат пишется рядом с исходником как
    <имя>_converted.xlsx. При расхождении с итогами банка файл создаётся,
    но с явной пометкой в имени.
    """
    input_path = Path(input_path)
    if not input_path.exists():
        raise ConverterError(f"Файл не найден: {input_path}")
    if input_path.suffix.lower() != ".pdf":
        raise ConverterError(
            f"Поддерживаются только PDF-выписки Яндекс Банка, получен файл "
            f"«{input_path.name}»"
        )
    if input_path.stat().st_size == 0:
        raise ConverterError(f"Файл пуст, прочитать нечего: {input_path.name}")

    if output_path is None:
        output_path = input_path.with_name(input_path.stem + "_converted.xlsx")
    output_path = Path(output_path)
    fmt = output_path.suffix.lower().lstrip(".")
    if fmt not in _WRITERS:
        raise ConverterError(
            f"Неподдерживаемый формат результата «.{fmt}»: "
            f"доступны xlsx, csv, json"
        )

    try:
        statement_type, transactions, totals = parse_statement(input_path)
    except Exception as exc:
        raise ConverterError(
            f"Не удалось прочитать структуру выписки из {input_path.name}: {exc}"
        ) from exc
    if not transactions:
        raise ConverterError(
            f"В файле {input_path.name} не найдено ни одной операции — "
            f"это точно выписка Яндекс Банка?"
        )

    transactions = sort_transactions(transactions)
    problems = verify_statement(transactions, totals)
    if problems:
        output_path = output_path.with_name(
            output_path.stem + VERIFICATION_FAILED_MARK + output_path.suffix
        )

    try:
        if fmt == "csv":
            write_csv(transactions, output_path, delimiter=delimiter)
        else:
            _WRITERS[fmt](transactions, output_path)
    except OSError as exc:
        raise ConverterError(f"Не удалось записать результат: {exc}") from exc

    return ConversionResult(
        output_path=output_path,
        statement_type=statement_type,
        problems=problems,
        row_count=len(transactions),
    )
