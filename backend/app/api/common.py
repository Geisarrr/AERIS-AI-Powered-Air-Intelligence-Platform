from fastapi import status
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class CapabilityUnavailableResponse(BaseModel):
    """Document an API capability that is intentionally not live yet."""

    status: str = "not_implemented"
    capability: str
    detail: str


def unavailable_capability(
    capability: str,
    detail: str,
) -> JSONResponse:
    """Return a truthful response while an intelligence capability is integrated."""
    payload = CapabilityUnavailableResponse(
        capability=capability,
        detail=detail,
    )
    return JSONResponse(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        content=payload.model_dump(),
    )
