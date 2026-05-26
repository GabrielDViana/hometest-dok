from datetime import date
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from debts.application.service import DebtConsultationService
from debts.domain.models import CanonicalDebt
from debts.infrastructure.logging import mask_plate
from debts.infrastructure.providers.base import ProviderUnavailable
from debts.infrastructure.providers.chain import ProviderChain
from debts.interfaces.views import DebtConsultationView
from debts.tests.test_resilience import StubProvider

URL = "/api/v1/debitos/consulta"


@pytest.fixture
def client():
    return APIClient()


def use_chain(monkeypatch, *providers):
    chain = ProviderChain(list(providers))
    service = DebtConsultationService(chain=chain)
    monkeypatch.setattr(DebtConsultationView, "get_service", lambda self: service)


class TestConsultationAPI:
    def test_happy_path_matches_expected_output(self, client):
        resp = client.post(URL, {"placa": "ABC1234"}, format="json")
        assert resp.status_code == 200
        body = resp.json()
        assert body["placa"] == "ABC1234"
        assert body["resumo"] == {
            "total_original": "1800.50",
            "total_atualizado": "2355.93",
        }
        total = body["pagamentos"]["opcoes"][0]
        assert total["tipo"] == "TOTAL"
        assert total["pix"]["total_com_desconto"] == "2238.13"
        assert total["cartao_credito"]["parcelas"][1] == {
            "quantidade": 6,
            "valor_parcela": "427.72",
        }

    def test_invalid_plate_returns_400(self, client):
        resp = client.post(URL, {"placa": "INVALIDA"}, format="json")
        assert resp.status_code == 400
        assert resp.json() == {"error": "invalid_plate"}

    def test_unknown_debt_type_returns_422(self, client, monkeypatch):
        unknown = StubProvider(
            "a", debts=[CanonicalDebt("LICENCIAMENTO", Decimal("100.00"), date(2024, 1, 1))]
        )
        use_chain(monkeypatch, unknown)
        resp = client.post(URL, {"placa": "ABC1234"}, format="json")
        assert resp.status_code == 422
        assert resp.json() == {"error": "unknown_debt_type", "type": "LICENCIAMENTO"}

    def test_all_providers_down_returns_503(self, client, monkeypatch):
        down_a = StubProvider("a", error=ProviderUnavailable("timeout"))
        down_b = StubProvider("b", error=ProviderUnavailable("timeout"))
        use_chain(monkeypatch, down_a, down_b)
        resp = client.post(URL, {"placa": "ABC1234"}, format="json")
        assert resp.status_code == 503
        assert resp.json() == {"error": "all_providers_unavailable"}

    def test_zero_debts(self, client, monkeypatch):
        empty = StubProvider("a", debts=[])
        use_chain(monkeypatch, empty)
        resp = client.post(URL, {"placa": "XYZ9999"}, format="json")
        assert resp.status_code == 200
        body = resp.json()
        assert body["debitos"] == []
        assert body["resumo"] == {"total_original": "0", "total_atualizado": "0"}

    def test_unknown_fields_rejected(self, client):
        resp = client.post(
            URL, {"placa": "ABC1234", "extra": "x"}, format="json"
        )
        assert resp.status_code == 400
        assert resp.json()["error"] == "invalid_request"

    def test_fallback_when_first_provider_fails(self, client, monkeypatch):
        down = StubProvider("a", error=ProviderUnavailable("timeout"))
        up = StubProvider(
            "b", debts=[CanonicalDebt("IPVA", Decimal("1500.00"), date(2024, 1, 10))]
        )
        use_chain(monkeypatch, down, up)
        resp = client.post(URL, {"placa": "ABC1234"}, format="json")
        assert resp.status_code == 200
        assert resp.json()["debitos"][0]["valor_atualizado"] == "1800.00"
        assert down.calls == 1 and up.calls == 1

    def test_body_too_large_returns_413(self, client):
        huge = "A" * (1024 * 1024 + 10)
        resp = client.post(URL, {"placa": huge}, format="json")
        assert resp.status_code == 413


def test_mask_plate_for_lgpd():
    assert mask_plate("ABC1234") == "ABC****"
    assert mask_plate("") == ""
