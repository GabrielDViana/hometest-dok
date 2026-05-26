from datetime import date
from decimal import Decimal

import pytest

from debts.domain.exceptions import InvalidPlateError, UnknownDebtTypeError
from debts.domain.interest import assess_debt
from debts.domain.models import CanonicalDebt, normalize_plate
from debts.domain.payment import (
    build_payment_options,
    installment_value,
    pix_amount,
)

REF = date(2024, 5, 10)


def debt(type_, amount, due):
    return CanonicalDebt(type_, Decimal(amount), date.fromisoformat(due))


class TestInterest:
    def test_ipva_hits_cap(self):
        result = assess_debt(debt("IPVA", "1500.00", "2024-01-10"), REF)
        assert result.days_overdue == 121
        # juros = min(598.95, 300.00) = 300.00 -> total 1800.00
        assert result.updated_amount == Decimal("1800.00")

    def test_multa_no_cap_half_up(self):
        result = assess_debt(debt("MULTA", "300.50", "2024-02-15"), REF)
        assert result.days_overdue == 85
        # 255.425 -> 255.43 (HALF_UP) -> total 555.93
        assert result.updated_amount == Decimal("555.93")

    def test_not_overdue_keeps_original(self):
        result = assess_debt(debt("IPVA", "1500.00", "2024-12-31"), REF)
        assert result.days_overdue < 0
        assert result.updated_amount == result.original_amount == Decimal("1500.00")

    def test_due_today_has_no_interest(self):
        result = assess_debt(debt("MULTA", "100.00", "2024-05-10"), REF)
        assert result.days_overdue == 0
        assert result.updated_amount == Decimal("100.00")

    def test_unknown_type_raises(self):
        with pytest.raises(UnknownDebtTypeError) as exc:
            assess_debt(debt("LICENCIAMENTO", "100.00", "2024-01-01"), REF)
        assert exc.value.debt_type == "LICENCIAMENTO"


class TestPayment:
    def test_pix_discount(self):
        assert pix_amount(Decimal("2355.93")) == Decimal("2238.13")

    def test_installment_1x_is_base(self):
        assert installment_value(Decimal("1800.00"), 1) == Decimal("1800.00")

    @pytest.mark.parametrize(
        "base,n,expected",
        [
            (Decimal("2355.93"), 6, Decimal("427.72")),
            (Decimal("2355.93"), 12, Decimal("229.67")),
            (Decimal("1800.00"), 6, Decimal("326.79")),
            (Decimal("555.93"), 12, Decimal("54.20")),
        ],
    )
    def test_price_pmt(self, base, n, expected):
        assert abs(installment_value(base, n) - expected) <= Decimal("0.02")

    def test_options_group_by_type_singular(self):
        assessed = [
            assess_debt(debt("IPVA", "1500.00", "2024-01-10"), REF),
            assess_debt(debt("MULTA", "300.50", "2024-02-15"), REF),
        ]
        kinds = [o.kind for o in build_payment_options(assessed)]
        assert kinds == ["TOTAL", "SOMENTE_IPVA", "SOMENTE_MULTA"]

    def test_same_type_is_aggregated(self):
        assessed = [
            assess_debt(debt("MULTA", "100.00", "2024-01-10"), REF),
            assess_debt(debt("MULTA", "200.00", "2024-01-10"), REF),
        ]
        options = build_payment_options(assessed)
        kinds = [o.kind for o in options]
        assert kinds == ["TOTAL", "SOMENTE_MULTA"]


class TestPlate:
    @pytest.mark.parametrize("plate", ["ABC1234", "abc1234", "ABC1D23"])
    def test_valid_plates(self, plate):
        assert normalize_plate(plate) == plate.upper()

    @pytest.mark.parametrize("plate", ["AB1234", "ABCD234", "1234ABC", "", "ABC12345"])
    def test_invalid_plates(self, plate):
        with pytest.raises(InvalidPlateError):
            normalize_plate(plate)
