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
                "Placa de teste",
                value={"placa": "ABC1234"},
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = PlacaRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = self.get_service().consult(serializer.validated_data["placa"])
        return Response(result_to_dict(result))
