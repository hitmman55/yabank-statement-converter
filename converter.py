#!/usr/bin/env python3
"""CLI офлайн-конвертера выписок Яндекс Банка (YABANK).

Примеры:
    python converter.py statement.pdf
    python converter.py statement.pdf result.csv --delimiter ";"
    python converter.py --web
"""
import argparse
import sys

from converter.core import ConverterError, convert_file
from converter.formatter import DEFAULT_CSV_DELIMITER


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Офлайн-конвертер PDF-выписок Яндекс Банка в XLSX/CSV/JSON. "
        "Все данные обрабатываются локально.",
    )
    parser.add_argument("input", nargs="?", help="PDF-файл выписки Яндекс Банка")
    parser.add_argument(
        "output",
        nargs="?",
        help="файл результата (.xlsx/.csv/.json); по умолчанию "
        "<имя>_converted.xlsx рядом с исходником",
    )
    parser.add_argument(
        "--delimiter",
        default=DEFAULT_CSV_DELIMITER,
        help=f"разделитель для CSV (по умолчанию «{DEFAULT_CSV_DELIMITER}»)",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="запустить локальный web-интерфейс (только 127.0.0.1)",
    )
    parser.add_argument(
        "--port", type=int, default=8739, help="порт web-интерфейса"
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="не открывать браузер автоматически при --web",
    )
    return parser


def main(argv: "list[str] | None" = None) -> int:
    args = build_arg_parser().parse_args(argv)

    if args.web:
        from converter.web import serve

        serve(port=args.port, open_browser=not args.no_browser)
        return 0

    if not args.input:
        build_arg_parser().print_usage(sys.stderr)
        print("Ошибка: укажите PDF-файл выписки или флаг --web", file=sys.stderr)
        return 1

    try:
        result = convert_file(args.input, args.output, delimiter=args.delimiter)
    except ConverterError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1

    print(f"Готово: {result.output_path} ({result.row_count} операций)")
    if result.problems:
        print(
            "ВНИМАНИЕ: сверка с итогами банка не сошлась, "
            "файл помечен как VERIFICATION_FAILED:",
            file=sys.stderr,
        )
        for problem in result.problems:
            print(f"  - {problem}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
