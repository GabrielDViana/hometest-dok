from rest_framework import serializers

from debts.application.service import ConsultationResult


class PlacaRequestSerializer(serializers.Serializer):
    """Entrada da consulta. Rejeita campos desconhecidos no corpo."""

    placa = serializers.CharField(max_length=10)

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError(
                {"unknown_fields": sorted(unknown)}
            )
        return attrs


# --- Serializers apenas para documentação do schema (Swagger/Redoc) ---


class DebitoSerializer(serializers.Serializer):
    tipo = serializers.CharField()
    valor_original = serializers.CharField()
    valor_atualizado = serializers.CharField()
    vencimento = serializers.CharField()
    dias_atraso = serializers.IntegerField()


class ResumoSerializer(serializers.Serializer):
    total_original = serializers.CharField()
    total_atualizado = serializers.CharField()


class PixSerializer(serializers.Serializer):
    total_com_desconto = serializers.CharField()


class ParcelaSerializer(serializers.Serializer):
    quantidade = serializers.IntegerField()
    valor_parcela = serializers.CharField()


class CartaoCreditoSerializer(serializers.Serializer):
    parcelas = ParcelaSerializer(many=True)


class OpcaoPagamentoSerializer(serializers.Serializer):
    tipo = serializers.CharField()
    valor_base = serializers.CharField()
    pix = PixSerializer()
    cartao_credito = CartaoCreditoSerializer()


class PagamentosSerializer(serializers.Serializer):
    opcoes = OpcaoPagamentoSerializer(many=True)


class ConsultaResponseSerializer(serializers.Serializer):
    placa = serializers.CharField()
    debitos = DebitoSerializer(many=True)
    resumo = ResumoSerializer()
    pagamentos = PagamentosSerializer()


def result_to_dict(result: ConsultationResult) -> dict:
    """Presenter: converte o resultado de domínio no JSON canônico de saída
    (valores monetários como strings decimais)."""
    return {
        "placa": result.plate,
        "debitos": [
            {
                "tipo": debt.type,
                "valor_original": str(debt.original_amount),
                "valor_atualizado": str(debt.updated_amount),
                "vencimento": debt.due_date.isoformat(),
                "dias_atraso": debt.days_overdue,
            }
            for debt in result.debts
        ],
        "resumo": {
            "total_original": str(result.total_original),
            "total_atualizado": str(result.total_updated),
        },
        "pagamentos": {
            "opcoes": [
                {
                    "tipo": option.kind,
                    "valor_base": str(option.base),
                    "pix": {"total_com_desconto": str(option.pix_amount)},
                    "cartao_credito": {
                        "parcelas": [
                            {
                                "quantidade": inst.quantity,
                                "valor_parcela": str(inst.value),
                            }
                            for inst in option.installments
                        ]
                    },
                }
                for option in result.options
            ]
        },
    }
