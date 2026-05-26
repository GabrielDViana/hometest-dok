import logging

from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger("debts.request")


class BodySizeLimitMiddleware:
    """Rejeita com 413 corpos de requisição acima do limite configurado."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.max_bytes = getattr(settings, "MAX_REQUEST_BODY_BYTES", 1024 * 1024)

    def __call__(self, request):
        content_length = request.META.get("CONTENT_LENGTH")
        if content_length:
            try:
                size = int(content_length)
            except (TypeError, ValueError):
                size = 0
            if size > self.max_bytes:
                return JsonResponse({"error": "payload_too_large"}, status=413)
        return self.get_response(request)


class RequestContextLogMiddleware:
    """Log estruturado de cada requisição concluída (método, rota, status)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        logger.info(
            "request handled",
            extra={
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
            },
        )
        return response
