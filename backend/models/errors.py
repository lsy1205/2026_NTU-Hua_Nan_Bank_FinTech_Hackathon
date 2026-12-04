"""Shared domain error; wire errors are rendered by the HTTP boundary."""


class DomainError(Exception):
    def __init__(self, code: str, message: str, *, status: int = 409, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.retryable = retryable


def unavailable(message="服務暫時不可用"):
    return DomainError("DEPENDENCY_UNAVAILABLE", message, status=503, retryable=True)
