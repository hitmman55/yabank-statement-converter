"""Запись результата: XLSX (по умолчанию), CSV, JSON — для обоих типов выписки."""
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Sequence, Union

from openpyxl import Workbook

from .parser import CardTransaction, DepositTransaction

PathLike = Union[str, Path]
AnyTransaction = Union[DepositTransaction, CardTransaction]

# Порядок и названия колонок — по таблицам соответствия в spec.md (§2.3, §2.4)
DEPOSIT_COLUMNS = ["Описание операции", "Дата операции", "Сумма в валюте договора"]
CARD_COLUMNS = [
    "Описание операции",
    "Дата и время операции",
    "Дата обработки",
    "Номер карты",
    "Сумма в валюте операции",
    "Сумма в валюте Договора",
]

DEFAULT_CSV_DELIMITER = ";"

RUBLE_FORMAT = '#,##0.00" ₽"'
_DT_XLSX = [None, "DD.MM.YYYY HH:MM", "DD.MM.YYYY"]


def _parse_dt(value: str) -> datetime:
    fmt = "%d.%m.%Y %H:%M" if " " in value else "%d.%m.%Y"
    return datetime.strptime(value, fmt)


def _columns(transactions: Sequence[AnyTransaction]) -> list[str]:
    if transactions and isinstance(transactions[0], CardTransaction):
        return CARD_COLUMNS
    return DEPOSIT_COLUMNS


def _text_row(tx: AnyTransaction) -> list[str]:
    if isinstance(tx, CardTransaction):
        return [
            tx.description,
            tx.operation_datetime,
            tx.processing_date,
            tx.card_number,
            f"{tx.amount_operation:.2f}",
            f"{tx.amount_contract:.2f}",
        ]
    return [tx.description, tx.operation_date, f"{tx.amount:.2f}"]


def _json_row(tx: AnyTransaction) -> dict:
    if isinstance(tx, CardTransaction):
        return {
            CARD_COLUMNS[0]: tx.description,
            CARD_COLUMNS[1]: tx.operation_datetime,
            CARD_COLUMNS[2]: tx.processing_date,
            CARD_COLUMNS[3]: tx.card_number,
            CARD_COLUMNS[4]: float(tx.amount_operation),
            CARD_COLUMNS[5]: float(tx.amount_contract),
        }
    return {
        DEPOSIT_COLUMNS[0]: tx.description,
        DEPOSIT_COLUMNS[1]: tx.operation_date,
        DEPOSIT_COLUMNS[2]: float(tx.amount),
    }


def _xlsx_cells(tx: AnyTransaction) -> list[tuple]:
    if isinstance(tx, CardTransaction):
        return [
            (tx.description, None),
            (_parse_dt(tx.operation_datetime), "DD.MM.YYYY HH:MM"),
            (_parse_dt(tx.processing_date), "DD.MM.YYYY"),
            (tx.card_number, "@"),
            (float(tx.amount_operation), RUBLE_FORMAT),
            (float(tx.amount_contract), RUBLE_FORMAT),
        ]
    return [
        (tx.description, None),
        (_parse_dt(tx.operation_date), "DD.MM.YYYY"),
        (float(tx.amount), RUBLE_FORMAT),
    ]


def write_csv(
    transactions: Sequence[AnyTransaction],
    path: PathLike,
    delimiter: str = DEFAULT_CSV_DELIMITER,
) -> None:
    # utf-8-sig (BOM), чтобы Excel корректно открыл кириллицу
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=delimiter)
        writer.writerow(_columns(transactions))
        for tx in transactions:
            writer.writerow(_text_row(tx))


def write_json(transactions: Sequence[AnyTransaction], path: PathLike) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump([_json_row(tx) for tx in transactions], fh,
                  ensure_ascii=False, indent=2)


def write_xlsx(transactions: Sequence[AnyTransaction], path: PathLike) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Операции"
    ws.append(_columns(transactions))
    for tx in transactions:
        row_idx = ws.max_row + 1
        for col_idx, (value, number_format) in enumerate(_xlsx_cells(tx), start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            if number_format:
                cell.number_format = number_format
    wb.save(path)
