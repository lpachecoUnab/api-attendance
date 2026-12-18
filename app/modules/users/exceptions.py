from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.modules.users.codes import UserCode


class UserNotFoundError(NotFoundError):
    code = UserCode.USER_NOT_FOUND


class UsernameTakenError(ConflictError):
    code = UserCode.USER_USERNAME_TAKEN


class EmailTakenError(ConflictError):
    code = UserCode.USER_EMAIL_TAKEN


class WeakPasswordError(BusinessRuleError):
    code = UserCode.USER_WEAK_PASSWORD


class InvalidFileError(BusinessRuleError):
    code = UserCode.USER_INVALID_FILE


class CannotDeleteSelfError(BusinessRuleError):
    code = UserCode.USER_CANNOT_DELETE_SELF
