from django.core.exceptions import RequestDataTooBig
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from debts.domain.exceptions import DomainError


def domain_exception_handler(exc, context):
    """Mapeia exceções de domínio para respostas HTTP estruturadas."""
    if isinstance(exc, DomainError):
        return Response(exc.payload(), status=exc.status_code)

    if isinstance(exc, RequestDataTooBig):
        return Response({"error": "payload_too_large"}, status=413)

    if isinstance(exc, ValidationError):
        return Response(
            {"error": "invalid_request", "detail": exc.detail}, status=400
        )

    return exception_handler(exc, context)
