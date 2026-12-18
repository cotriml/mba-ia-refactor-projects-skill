"""Typed application errors, translated to HTTP responses by the error-handling middleware."""


class AppError(Exception):
    status_code = 400

    def __init__(self, message, status_code=None, with_success_flag=False):
        """`with_success_flag` adds `"sucesso": false` to the body — kept only where the original API sent it."""
        super().__init__(message)
        self.message = message
        self.with_success_flag = with_success_flag
        if status_code is not None:
            self.status_code = status_code


class ValidationError(AppError):
    status_code = 400


class UnauthorizedError(AppError):
    status_code = 401


class ForbiddenError(AppError):
    status_code = 403


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409
