"""Independent local FastAPI application; existing AI gateway is untouched."""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from legal_snapshots import configured_index
import contract_transport as wire


def load_verified_index():
    # All paths are local administrator configuration, not request input.
    try:
        if os.environ.get("CONTRACT_AI_DAILY") == "1":
            from daily_laws import DailyIndex
            return DailyIndex()
        return configured_index(os.environ)
    except Exception:
        # No fallback, provider calls, paths, secrets or contract data in errors.
        raise RuntimeError("LEGAL_SNAPSHOT_UNAVAILABLE") from None


def payment_jobs():
    if os.environ.get("CONTRACT_AI_PAYMENT_ENABLED") != "1": return None
    from local_contract_model import LocalContractModel
    from prepare_local_contract_runtime import ALIAS, MODEL_SHA, check_file
    from payment_jobs import PaymentJobs
    check_file(Path(os.environ["CONTRACT_AI_MODEL_FILE"]),2497280448,MODEL_SHA)
    port=int(os.environ["CONTRACT_AI_MODEL_PORT"])
    secret=os.environ["CONTRACT_AI_LOCAL_MODEL_TOKEN"]
    if secret == os.environ.get("CONTRACT_AI_SERVICE_TOKEN"): raise RuntimeError("SEPARATE_MODEL_TOKEN_REQUIRED")
    def factory():
        return LocalContractModel(port,ALIAS,secret,MODEL_SHA,timeout=180,capture_synthetic=False)
    factory().preflight()
    return PaymentJobs(factory,clauses_enabled=os.environ.get("CONTRACT_AI_CLAUSES_ENABLED")=="1")


def create_app():
    token = wire.validate_token(os.environ.get("CONTRACT_AI_SERVICE_TOKEN"))
    index = load_verified_index()
    return build_app(token,index,payment_jobs())


def build_app(token,index,jobs):
    wire.validate_token(token)
    @asynccontextmanager
    async def lifespan(app):
        try: yield
        finally:
            if jobs is not None: jobs.close()
    app = FastAPI(lifespan=lifespan, title="Contract Intelligence (local only)", docs_url=None, redoc_url=None, openapi_url=None)

    @app.post("/internal/contract-intelligence/v1/preview")
    async def preview(request: Request):
        try:
            # Defense in depth: use actual peer, not forwarded headers.
            if request.client is None or request.client.host != "127.0.0.1":
                raise wire.TransportError(403, "LOCAL_ONLY")
            if len(request.headers.getlist("X-Contract-Token")) != 1:
                raise wire.TransportError(401, "UNAUTHORIZED")
            wire.authenticate(token, request.headers.get("X-Contract-Token"))
            if len(request.headers.getlist("X-Request-SHA256")) != 1:
                raise wire.TransportError(422, "REQUEST_HASH_MISMATCH")
            types = request.headers.getlist("content-type")
            if len(types) != 1 or types[0].split(";", 1)[0].strip().lower() != "application/json":
                raise wire.TransportError(415, "UNSUPPORTED_CONTENT_TYPE")
            body = bytearray()
            async for chunk in request.stream():
                if len(chunk) > wire.MAX_REQUEST - len(body):
                    raise wire.TransportError(413, "REQUEST_TOO_LARGE")
                body.extend(chunk)
            try:
                active = await run_in_threadpool(index.current) if hasattr(index, "current") else index
            except Exception:
                raise wire.TransportError(503, "LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE") from None
            output = await run_in_threadpool(wire.execute, bytes(body), request.headers.get("X-Request-SHA256"), active, jobs)
            return Response(output, media_type="application/json", headers={"Cache-Control": "no-store"})
        except wire.TransportError as e:
            return JSONResponse({"code": e.code}, status_code=e.status, headers={"Cache-Control": "no-store"})
        except Exception:
            return JSONResponse({"code": "INTERNAL_ERROR"}, status_code=500, headers={"Cache-Control": "no-store"})

    return app
