"""Fonte simulada dos provedores externos.

Os mesmos débitos são expostos em formatos diferentes (JSON e XML) pelos
adapters. Placas ausentes neste mapa representam "sem débitos".
"""

SIMULATED_DEBTS: dict[str, list[dict]] = {
    "ABC1234": [
        {"type": "IPVA", "amount": "1500.00", "due_date": "2024-01-10"},
        {"type": "MULTA", "amount": "300.50", "due_date": "2024-02-15"},
    ],
    # Placa sem débitos (caso de borda: lista vazia / <debts/>).
    "XYZ9999": [],
}


def raw_debts_for(plate: str) -> list[dict]:
    return SIMULATED_DEBTS.get(plate.upper(), [])
