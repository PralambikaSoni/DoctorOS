from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

class DoctorOSException(Exception):
    """Base exception class for DoctorOS custom error codes."""
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

def register_exception_handlers(app: FastAPI):
    @app.exception_handler(DoctorOSException)
    async def doctoros_exception_handler(request: Request, exc: DoctorOSException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message
                }
            }
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        code = "HTTP_ERROR"
        if exc.status_code == 404:
            code = "NOT_FOUND"
        elif exc.status_code == 401:
            code = "UNAUTHORIZED"
        elif exc.status_code == 403:
            code = "FORBIDDEN"
        
        # In FastAPI, exc.detail could be any type, but usually is a string.
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": code,
                    "message": detail
                }
            }
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        message = "Validation failed"
        if errors:
            # Construct a clear validation error string from the first error details
            first_err = errors[0]
            loc = " -> ".join(str(x) for x in first_err.get("loc", []))
            msg = first_err.get("msg", "invalid value")
            message = f"Validation failed at {loc}: {msg}"
            
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_FAILED",
                    "message": message,
                    "details": errors
                }
            }
        )
