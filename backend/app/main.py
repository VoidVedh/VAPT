from datetime import datetime, timezone

from fastapi import FastAPI

app = FastAPI(
    title="Unified VAPT Platform",
    version="0.1.0",
    description="Web and Android security assessment management API",
)


@app.get("/api/v1/health")
def health():
    return {
        "data": {
            "status": "ok",
            "service": "vapt-backend",
            "version": app.version,
            "scannerExecutionEnabled": False,
        },
        "provenance": "backend",
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
    }


from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.auth import router as auth_router


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {
                    "loc": list(error["loc"]),
                    "type": error["type"],
                    "msg": "Invalid request field.",
                }
                for error in exc.errors()
            ]
        },
        headers={"Cache-Control": "no-store"},
    )


app.include_router(auth_router)


from app.api.engagements import router as engagement_router

app.include_router(engagement_router)


from app.api.audit import router as audit_router

app.include_router(audit_router)

from app.api.snapshots import router as snapshot_router

app.include_router(snapshot_router)


from app.api.assessments import router as assessment_router

app.include_router(assessment_router)

from app.api.findings import router as finding_router

app.include_router(finding_router)

from app.api.endpoints import router as endpoint_router

app.include_router(endpoint_router)

from app.api.reports import router as report_router

app.include_router(report_router)
