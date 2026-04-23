from fastapi import HTTPException, status


class DatabaseConnectionError(HTTPException):
    def __init__(self, detail: str = "Database connection failed"):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail
        )


class RecordNotFoundError(HTTPException):
    def __init__(self, detail: str = "Record not found"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail
        )


class InvalidParameterError(HTTPException):
    def __init__(self, detail: str = "Invalid parameter"):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )
