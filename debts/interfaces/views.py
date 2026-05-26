from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from debts.application.service import DebtConsultationService

from .serializers import (
    ConsultaResponseSerializer,
    PlacaRequestSerializer,
    result_to_dict,
)


class DebtConsultationView(APIView):
    """Consulta de débitos veiculares e simulação de pagamento."""

    def get_service(self) -> DebtConsultationService:
        return DebtConsultationService()

    @extend_schema(
        request=PlacaRequestSerializer,
        responses={200: ConsultaResponseSerializer},
        summary="Consulta débitos e simula pagamento",
        description=(
            "Consulta múltiplos provedores (com fallback), normaliza os "
            "débitos, aplica juros simples e retorna as opções de pagamento.\n\n"
            "Erros: 400 `invalid_plate` / `invalid_request`, "
            "422 `unknown_debt_type`, 503 `all_providers_unavailable`."
        ),
        examples=[
            OpenApiExample(
                "Sucesso - placa antiga (IPVA + MULTA)",
                description="Placa no padrão antigo com dois débitos vencidos.",
                value={"placa": "ABC1234"},
                request_only=True,
            ),
            OpenApiExample(
                "Sucesso - placa Mercosul",
                description="Placa Mercosul; inclui um débito ainda não vencido "
                "(dias_atraso <= 0, sem juros).",
                value={"placa": "BRA2E19"},
                request_only=True,
            ),
            OpenApiExample(
                "Sucesso - sem débitos",
                description="Placa sem débitos (lista vazia / <debts/>).",
                value={"placa": "XYZ9999"},
                request_only=True,
            ),
            OpenApiExample(
                "Erro 400 - placa inválida",
                description="Placa fora do padrão Mercosul/antigo -> invalid_plate.",
                value={"placa": "ABC123"},
                request_only=True,
            ),
            OpenApiExample(
                "Erro 400 - campo desconhecido",
                description="Corpo com campo não previsto -> invalid_request.",
                value={"placa": "ABC1234", "documento": "123"},
                request_only=True,
            ),
            OpenApiExample(
                "Erro 422 - tipo de débito desconhecido",
                description="Provedor retorna tipo sem regra de juros -> "
                "unknown_debt_type.",
                value={"placa": "LIC0001"},
                request_only=True,
            ),
            OpenApiExample(
                "Erro 503 - provedores indisponíveis",
                description="Todos os provedores falham (timeout) -> "
                "all_providers_unavailable.",
                value={"placa": "ERR0001"},
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        serializer = PlacaRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = self.get_service().consult(serializer.validated_data["placa"])
        return Response(result_to_dict(result))
