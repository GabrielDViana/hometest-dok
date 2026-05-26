"""Fonte simulada dos provedores externos.

Os mesmos débitos são expostos em formatos diferentes (JSON e XML) pelos
adapters. Placas ausentes neste mapa representam "sem débitos".
"""

SIMULATED_DEBTS: dict[str, list[dict]] = {
    # Placa antiga com IPVA (atinge o teto) e MULTA vencidos.
    "ABC1234": [
        {"type": "IPVA", "amount": "1500.00", "due_date": "2024-01-10"},
        {"type": "MULTA", "amount": "300.50", "due_date": "2024-02-15"},
    ],
    # Placa Mercosul: um débito vencido e um ainda não vencido (dias_atraso <= 0).
    "BRA2E19": [
        {"type": "IPVA", "amount": "2000.00", "due_date": "2024-03-01"},
        {"type": "MULTA", "amount": "450.00", "due_date": "2024-12-31"},
    ],
    # Placa sem débitos (caso de borda: lista vazia / <debts/>).
    "XYZ9999": [],
    # Placa com tipo de débito desconhecido (gera 422).
    "LIC0001": [
        {"type": "LICENCIAMENTO", "amount": "120.00", "due_date": "2024-01-05"},
    ],
}

# Placas que fazem todos os provedores falharem (timeout/indisponibilidade -> 503).
UNAVAILABLE_PLATES: set[str] = {"ERR0001"}


def raw_debts_for(plate: str) -> list[dict]:
    return SIMULATED_DEBTS.get(plate.upper(), [])


def is_unavailable(plate: str) -> bool:
    return plate.upper() in UNAVAILABLE_PLATES
