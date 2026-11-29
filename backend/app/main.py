"""FastAPI application entry point."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import assessments, attainment, auth, courses, dashboard, imports, organisation, see_ces, students
from app.core.config import get_settings

settings = get_settings()
log = logging.getLogger("copo")

app = FastAPI(title=settings.app_name, version="1.0.0",
              description="Standardised CO-PO attainment: data collection, configurable calculation and six-sheet reports.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Disposition", "X-Report-SHA256"])

if settings.environment == "production" and settings.secret_key == "dev-only-change-me":
    raise RuntimeError("SECRET_KEY must be set in production")


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e.get("loc", []) if x not in ("body",))
        errors.append(f"{loc}: {e.get('msg')}" if loc else e.get("msg"))
    return JSONResponse(status_code=422, content={"detail": {"message": "Some fields are invalid.", "errors": errors}})


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "co-po-attainment-api", "version": app.version}


for r in (auth, organisation, courses, students, assessments, see_ces, imports, attainment, dashboard):
    app.include_router(r.router, prefix="/api")
