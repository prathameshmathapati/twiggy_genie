class DomainError(Exception):
    """A rule refused the request. `code` is stable and machine readable."""

    def __init__(
        self,
        code: str,
        message: str,
        status: int = 400,
        details: dict | None = None,
        keep_changes: bool = False,  # commit what was done before refusing
    ):
        super().__init__(message)
        self.keep_changes = keep_changes
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


def not_found(code: str, message: str) -> DomainError:
    return DomainError(code, message, status=404)
