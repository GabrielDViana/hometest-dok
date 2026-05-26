import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .exceptions import InvalidPlateError

# Placa antiga (AAA0000) ou Mercosul (AAA0A00). O 5º caractere é dígito no
# padrão antigo e letra no Mercosul.
_PLATE_RE = re.compile(r"^[A-Z]{3}[0-9][0-9A-Z][0-9]{2}$")


def normalize_plate(raw: str) -> str:
    """Normaliza e valida a placa; lança InvalidPlateError se fora do padrão."""
    plate = (raw or "").strip().upper().replace("-", "")
    if not _PLATE_RE.match(plate):
        raise InvalidPlateError(raw)
    return plate


@dataclass(frozen=True)
class CanonicalDebt:
    """Modelo canônico de um débito, independente do provedor de origem."""

    type: str
    amount: Decimal
    due_date: date


@dataclass(frozen=True)
class AssessedDebt:
    """Débito após o cálculo de juros por atraso."""

    type: str
    original_amount: Decimal
    updated_amount: Decimal
    due_date: date
    days_overdue: int
