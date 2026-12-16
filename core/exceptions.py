"""
Formato de error común (conventions.md §3):

    { "code": "USER_NOT_FOUND", "message": "texto legible", "details": {...opcional} }
"""

import logging

from rest_framework import exceptions, status
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)

# Códigos por defecto de DRF -> códigos de bUkS.
DRF_CODES = {
    "not_authenticated": "UNAUTHORIZED",
    "authentication_failed": "UNAUTHORIZED",  # sin token o no válido: mismo código
    "permission_denied": "FORBIDDEN",
    "not_found": "NOT_FOUND",
    "method_not_allowed": "METHOD_NOT_ALLOWED",
    "not_acceptable": "NOT_ACCEPTABLE",
    "unsupported_media_type": "UNSUPPORTED_MEDIA_TYPE",
    "parse_error": "MALFORMED_REQUEST",
    "throttled": "RATE_LIMITED",
}


class APIError(exceptions.APIException):
    """Error de negocio con código propio: raise APIError(409, "EMAIL_TAKEN", "...")."""

    def __init__(self, status_code, code, message, details=None):
        self.status_code = status_code
        self.error_code = code
        self.details = details
        super().__init__(detail=message, code=code)


def error_body(code, message, details=None):
    body = {"code": code, "message": message}
    if details:
        body["details"] = details
    return body


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # error no controlado: lo convierte handler500

    if isinstance(exc, APIError):
        response.data = error_body(exc.error_code, str(exc.detail), exc.details)
    elif isinstance(exc, exceptions.ValidationError):
        # Cuerpo que no cumple el esquema -> 422 (como en docs/openapi/authentication.yaml).
        # Los parámetros de query mal formados se lanzan como APIError(400, ...).
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        response.data = error_body("VALIDATION_ERROR", "Hay campos no válidos.", details=exc.detail)
    else:
        codes = exc.get_codes() if isinstance(exc, exceptions.APIException) else None
        code = codes if isinstance(codes, str) else "ERROR"
        code = DRF_CODES.get(code, code.upper())
        detail = getattr(exc, "detail", None)
        message = str(detail) if isinstance(detail, str) else "Error en la petición."
        response.data = error_body(code, message)

    if response.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        logger.error("Error %s: %s", response.status_code, response.data)
    return response
