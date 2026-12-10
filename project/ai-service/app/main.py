"""Team AI service. The legacy v2 bootstrap and the v3 CHANGE route are separate."""
import hashlib
import os
import secrets
from enum import Enum
from typing import Literal
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, model_validator
from app.change_v3 import router as change_v3_router

CONTRACT_VERSION = "java-ai-handoff-v2-draft1"
class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
class Task(str, Enum):
    CONSULT = "CONSULT"
    RECOMMEND = "RECOMMEND"
    EXTRACT = "EXTRACT"
    COMPARE = "COMPARE"
    CHANGE = "CHANGE"
    REVIEW_GUIDE = "REVIEW_GUIDE"
class Context(StrictModel):
    workspace_id: StrictStr | None
    draft_id: StrictStr | None
    posting_revision_id: StrictStr | None
    base_revision_id: StrictStr | None
    delivery_id: StrictStr | None
    state_epoch: StrictInt | None
    base_snapshot_hash: StrictStr | None
class EvidenceChunk(StrictModel):
    chunk_id: StrictStr
    document_id: StrictStr
    role: Literal["CURRENT_CONFIRMED", "CANDIDATE_UNCONFIRMED", "POSTING_SNAPSHOT", "APPLICATION_SNAPSHOT", "HISTORICAL_REFERENCE", "ADVISORY_ONLY"]
    source_kind: StrictStr
    page_no: StrictInt | None
    start_offset: StrictInt = Field(ge=0)
    end_offset: StrictInt = Field(ge=0)
    content_text: StrictStr
    content_hash: StrictStr
    @model_validator(mode="after")
    def consistent_chunk(self):
        if self.end_offset - self.start_offset != len(self.content_text):
            raise ValueError("Chunk offsets must count Unicode code points")
        if hashlib.sha256(self.content_text.encode("utf-8")).hexdigest() != self.content_hash:
            raise ValueError("Invalid UTF-8 chunk hash")
        return self
class Restrictions(StrictModel):
    read_only: Literal[True]
    evidence_allowlist_only: Literal[True]
    external_fetch_allowed: Literal[False]
class AnalysisRequest(StrictModel):
    schema_version: Literal["java-ai-handoff-v2-draft1"]
    request_id: StrictStr = Field(min_length=1, max_length=120)
    task: Literal["CONSULT", "RECOMMEND", "EXTRACT", "COMPARE", "CHANGE", "REVIEW_GUIDE"]
    context: Context
    payload: dict
    evidence_chunks: list[EvidenceChunk]
    restrictions: Restrictions
    @model_validator(mode="after")
    def unique_evidence_ids(self):
        ids = [e.chunk_id for e in self.evidence_chunks]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate evidence IDs")
        return self
app = FastAPI(title="Scope AI environment bootstrap", version="0.0.1")
app.include_router(change_v3_router)
@app.exception_handler(RequestValidationError)
async def invalid_request_handler(request, exc):
    return JSONResponse(status_code=422, content={"error": {"code": "INVALID_REQUEST", "fields": [{"location": list(e["loc"]), "type": e["type"]} for e in exc.errors()]}})

@app.get("/health")
def health():
    return {"status": "UP", "service": "ai", "mode": "NO_MODEL_CONFIGURED", "model_called": False, "contract_version": CONTRACT_VERSION}
@app.post("/internal/v1/analyses")
def analyse(request: AnalysisRequest, x_internal_token: str | None = Header(default=None)):
    expected = os.getenv("AI_SERVICE_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="AI_SERVICE_TOKEN_NOT_CONFIGURED")
    if not x_internal_token or not secrets.compare_digest(x_internal_token, expected):
        raise HTTPException(status_code=401, detail="INTERNAL_AUTH_REQUIRED")
    return JSONResponse(status_code=503, content={"schema_version": CONTRACT_VERSION, "request_id": request.request_id, "task": request.task, "context_echo": request.context.model_dump(), "status": "ERROR", "result": None, "used_evidence_ids": [], "warnings": [], "error": {"code": "MODEL_NOT_CONFIGURED", "message": "Environment bootstrap only; AI owner implements the six tasks."}})
