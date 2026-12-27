class AppServiceError(Exception):
    """Expected service failure that is safe to return to an API client."""

    def __init__(self, message: str, code: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code