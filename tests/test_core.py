"""Тесты бизнес-логики (converter.core): сортировка и сверка итогов."""
from decimal import Decimal

from converter.core import sort_transactions, verify_statement
from converter.parser import CardTransaction, DepositTransaction, Totals


def deposit_tx(date: str, amount: str, desc: str = "Тест") -> DepositTransaction:
    return DepositTransaction(description=desc, operation_date=date,
                              amount=Decimal(amount))


def card_tx(dt: str, amount: str, doc: str = "x") -> CardTransaction:
    return CardTransaction(
        description=doc, operation_datetime=dt, processing_date="01.01.2026",
        card_number="", amount_operation=Decimal(amount),
        amount_contract=Decimal(amount),
    )


class TestSortTransactions:
    def test_deposit_sorted_oldest_first(self):
        newer = deposit_tx("18.04.2026", "-1")
        older = deposit_tx("17.04.2026", "+1")
        assert sort_transactions([newer, older]) == [older, newer]

    def test_deposit_same_date_keeps_statement_order(self):
        # Выписка Яндекс Банка уже идёт от старых к новым — внутри одного
        # дня устойчивая (stable) сортировка сохраняет порядок банка
        a = deposit_tx("17.04.2026", "-1", desc="первая")
        b = deposit_tx("17.04.2026", "-2", desc="вторая")
        assert sort_transactions([a, b]) == [a, b]

    def test_card_sorted_by_operation_datetime(self):
        late = card_tx("19.04.2026 21:35", "-1")
        early = card_tx("30.12.2025 03:56", "-2")  # операция раньше периода
        assert sort_transactions([late, early]) == [early, late]


class TestVerifyStatement:
    def _totals(self) -> Totals:
        return Totals(
            start_balance=Decimal("33314.09"),
            total_credited=Decimal("300.00"),
            total_debited=Decimal("100.00"),
            end_balance=Decimal("33514.09"),
        )

    def _txs(self):
        return [deposit_tx("01.01.2026", "300.00"), deposit_tx("02.01.2026", "-100.00")]

    def test_ok_when_sums_and_balance_match(self):
        assert verify_statement(self._txs(), self._totals()) == []

    def test_card_amount_contract_used(self):
        txs = [card_tx("01.01.2026 10:00", "300.00"),
               card_tx("02.01.2026 10:00", "-100.00")]
        assert verify_statement(txs, self._totals()) == []

    def test_problem_when_debit_mismatch(self):
        totals = self._totals()
        totals.total_debited = Decimal("999.00")
        problems = verify_statement(self._txs(), totals)
        assert problems and "списан" in problems[0].lower()

    def test_problem_when_balance_equation_broken(self):
        totals = self._totals()
        totals.end_balance = Decimal("777.77")
        problems = verify_statement(self._txs(), totals)
        assert any("Исходящий остаток" in p for p in problems)

    def test_problem_when_totals_missing(self):
        problems = verify_statement(self._txs(), None)
        assert problems and "итог" in problems[0].lower()
