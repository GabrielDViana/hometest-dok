from datetime import date
from decimal import Decimal

import pytest

from debts.infrastructure.providers.base import ProviderError
from debts.infrastructure.providers.provider_a import ProviderA
from debts.infrastructure.providers.provider_b import ProviderB


class TestProviderA:
    def test_parses_json(self):
        debts = ProviderA().fetch("ABC1234")
        assert [d.type for d in debts] == ["IPVA", "MULTA"]
        assert debts[0].amount == Decimal("1500.00")
        assert debts[0].due_date == date(2024, 1, 10)

    def test_empty_when_no_debts(self):
        assert ProviderA().fetch("XYZ9999") == []

    def test_invalid_payload_raises(self):
        provider = ProviderA(transport=lambda plate: "not-json")
        with pytest.raises(ProviderError):
            provider.fetch("ABC1234")


class TestProviderB:
    def test_parses_xml(self):
        debts = ProviderB().fetch("ABC1234")
        assert [d.type for d in debts] == ["IPVA", "MULTA"]
        assert debts[1].amount == Decimal("300.50")
        assert debts[1].due_date == date(2024, 2, 15)

    def test_self_closing_debts_means_empty(self):
        raw = "<response><plate>XYZ9999</plate><debts/></response>"
        provider = ProviderB(transport=lambda plate: raw)
        assert provider.fetch("XYZ9999") == []

    def test_default_empty_uses_self_closing_tag(self):
        from debts.infrastructure.providers.provider_b import _default_transport

        assert "<debts/>" in _default_transport("XYZ9999")

    def test_malformed_xml_raises(self):
        provider = ProviderB(transport=lambda plate: "<response>")
        with pytest.raises(ProviderError):
            provider.fetch("ABC1234")
