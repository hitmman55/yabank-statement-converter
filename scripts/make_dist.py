"""Сборка дистрибутива: zip-архив, который пользователь распаковывает
и запускает двойным щелчком. Запуск:

    uv run python scripts/make_dist.py        # результат в dist/
"""
import re
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

# Только то, что нужно пользователю для работы — без тестов и данных
DIST_FILES = [
    "start_windows.bat",
    "start_linux_mac.sh",
    "converter.py",
    "converter/__init__.py",
    "converter/core.py",
    "converter/parser.py",
    "converter/formatter.py",
    "converter/web.py",
    "web/index.html",
    "requirements.txt",
    "README.md",
    "PRIVACY.md",
    "LICENSE",
    "START_HERE.txt",
]

EXECUTABLE = {"start_linux_mac.sh"}


def _version() -> str:
    # без tomllib — он есть только с Python 3.11, а мы поддерживаем 3.10
    pyproject = (PROJECT_ROOT / "pyproject.toml").read_text()
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    if not match:
        raise RuntimeError("Не найдена версия в pyproject.toml")
    return match.group(1)


def build_dist(dest_dir: Path) -> Path:
    """Собирает zip и возвращает путь к нему."""
    version = _version()
    root = f"yabank-converter-{version}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dest_dir / f"{root}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in DIST_FILES:
            source = PROJECT_ROOT / rel
            info = zipfile.ZipInfo(f"{root}/{rel}")
            mode = 0o755 if rel in EXECUTABLE else 0o644
            info.external_attr = mode << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, source.read_bytes())
    return zip_path


if __name__ == "__main__":
    path = build_dist(PROJECT_ROOT / "dist")
    size_kb = path.stat().st_size // 1024
    print(f"Готово: {path} ({size_kb} КБ)")
    sys.exit(0)
