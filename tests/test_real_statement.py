"""Интеграционные тесты на реальных выписках (только локально).

Реальные PDF содержат персональные данные, в репозиторий не попадают
(data/ в .gitignore); на CI тесты автоматически пропускаются.
"""
from pathlib import Path

import pytest

from converter.core import convert_file

DATA = Path(__file__).parent.parent / "data"
DEPOSIT_PDF = DATA / "18141c9c-98ec-4b43-a735-f5af36113de9.pdf"
CARD_PDF = DATA / "a5d3ff48-9f1b-4a69-a656-e7aea0f3fd96.pdf"

pytestmark = pytest.mark.skipif(
    not DEPOSIT_PDF.exists(), reason="реальные выписки доступны только локально"
)


def test_real_deposit_converts_and_verifies(tmp_path):
    result = convert_file(DEPOSIT_PDF, tmp_path / "deposit.csv")
    assert result.statement_type == "deposit"
    assert result.problems == []  # сверка с итогами банка сошлась
    assert result.row_count == 993


def test_real_card_converts_and_verifies(tmp_path):
    result = convert_file(CARD_PDF, tmp_path / "card.csv")
    assert result.statement_type == "card"
    assert result.problems == []
    assert result.row_count == 2860
