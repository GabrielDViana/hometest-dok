import json
import logging


def mask_plate(plate: str) -> str:
    """Mascara a placa para logs (LGPD): mantém os 3 primeiros caracteres."""
    if not plate:
        return ""
    visible = plate[:3]
    return visible + "*" * max(0, len(plate) - 3)


_RESERVED = set(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys()
) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    """Formata logs como JSON de uma linha, anexando campos extras."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _RESERVED:
                payload[key] = value
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)
