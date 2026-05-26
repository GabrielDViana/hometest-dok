class DomainError(Exception):
    """Base para erros de domínio mapeáveis a respostas HTTP estruturadas."""

    error_code: str
    status_code: int

    def payload(self) -> dict:
        return {"error": self.error_code}


class InvalidPlateError(DomainError):
    error_code = "invalid_plate"
    status_code = 400


class UnknownDebtTypeError(DomainError):
    error_code = "unknown_debt_type"
    status_code = 422

    def __init__(self, debt_type: str):
        self.debt_type = debt_type
        super().__init__(debt_type)

    def payload(self) -> dict:
        return {"error": self.error_code, "type": self.debt_type}


class AllProvidersUnavailableError(DomainError):
    error_code = "all_providers_unavailable"
    status_code = 503
