from app.core.exceptions import BadRequestError, BusinessRuleError, ForbiddenError, UnauthorizedError
from app.modules.auth.codes import AuthCode


class NotAuthenticatedError(UnauthorizedError):
    code = AuthCode.AUTH_NOT_AUTHENTICATED


class InvalidCredentialsError(UnauthorizedError):
    code = AuthCode.AUTH_INVALID_CREDENTIALS


class TokenInvalidError(UnauthorizedError):
    code = AuthCode.AUTH_TOKEN_INVALID


class CsrfError(ForbiddenError):
    code = AuthCode.AUTH_CSRF_FAILED


class InvalidCurrentPasswordError(BusinessRuleError):
    code = AuthCode.AUTH_INVALID_PASSWORD


class ResetTokenInvalidError(BadRequestError):
    code = AuthCode.AUTH_RESET_TOKEN_INVALID
