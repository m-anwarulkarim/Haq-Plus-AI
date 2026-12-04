class AdminError(Exception):
    """Base for failures the admin API maps to a specific HTTP status."""

    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AdminError):
    status_code = 404

    def __init__(self, entity: str) -> None:
        super().__init__(f"{entity} not found")


class ConflictError(AdminError):
    status_code = 409


class InvalidRequestError(AdminError):
    status_code = 422
