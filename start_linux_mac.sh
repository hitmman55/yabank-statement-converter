#!/usr/bin/env sh
# Единая точка входа для Linux/Mac: запускает конвертер одним действием.
# Первый запуск сам создаст окружение и установит зависимости.
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 не найден. Установите его: https://www.python.org/downloads/"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Первый запуск: подготовка окружения, это займёт около минуты..."
    python3 -m venv .venv
    .venv/bin/python -m pip install --quiet -r requirements.txt
fi

echo "Запуск конвертера... Браузер откроется автоматически. Ctrl+C — остановить."
exec .venv/bin/python converter.py --web
