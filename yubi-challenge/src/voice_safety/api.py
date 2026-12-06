import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from .evaluators import KeywordSemanticEvaluator
from .orchestration import Auditor
from .policy_engine import PolicyEngine
from .schemas import AuditResult, CallInput, ReviewUpdate
from .store import AuditStore, IdempotencyConflict

BASE = Path(__file__).resolve().parents[2]
DB_PATH = os.getenv("AUDIT_DB", str(BASE / "audit.sqlite3"))
POLICY_PATH = os.getenv("POLICY_PATH", str(BASE / "config" / "policies.json"))
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
store = AuditStore(DB_PATH)
auditor = Auditor(PolicyEngine(POLICY_PATH), store, KeywordSemanticEvaluator() if os.getenv("SEMANTIC_DEMO", "1") == "1" else None)

@asynccontextmanager
async def lifespan(app):
    yield

app = FastAPI(title="Voice Agent Safety Auditor", version="0.1.0", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/v1/audits", response_model=AuditResult)
async def create_audit(call: CallInput):
    try:
        return await auditor.audit(call)
    except IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.post("/v1/audits/batch", response_model=list[AuditResult])
async def batch_audits(calls: list[CallInput]):
    if not 1 <= len(calls) <= 500:
        raise HTTPException(status_code=422, detail="batch size must be between 1 and 500")
    try:
        return await auditor.batch(calls)
    except IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get("/v1/audits", response_model=list[AuditResult])
def list_audits(limit: int = Query(100, ge=1, le=1000)):
    return store.list(limit)

@app.get("/v1/audits/{call_id}", response_model=AuditResult)
def get_audit(call_id: str):
    result = store.get(call_id)
    if not result:
        raise HTTPException(status_code=404, detail="audit not found")
    return result

@app.post("/v1/audits/{call_id}/review")
def review_audit(call_id: str, review: ReviewUpdate):
    if not store.review(call_id, review.model_dump()):
        raise HTTPException(status_code=404, detail="audit not found")
    return {"call_id": call_id, "review": review}

@app.get("/v1/audits/{call_id}/reviews")
def review_history(call_id: str):
    if not store.get(call_id):
        raise HTTPException(status_code=404, detail="audit not found")
    return {"call_id": call_id, "reviews": store.review_history(call_id)}

@app.get("/v1/reviews/queue", response_model=list[AuditResult])
def review_queue(limit: int = Query(100, ge=1, le=1000)):
    return store.review_queue(limit)

@app.get("/v1/analytics")
def analytics():
    return store.analytics()
