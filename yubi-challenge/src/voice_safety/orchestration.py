import asyncio
import hashlib
import json
import logging
from .evaluators import SemanticEvaluator
from .policy_engine import PolicyEngine
from .risk_scoring import score
from .schemas import AuditResult, CallInput
from .store import AuditStore

log = logging.getLogger("voice_safety")


class Auditor:
    def __init__(self, policy: PolicyEngine, store: AuditStore, semantic: SemanticEvaluator | None = None,
                 concurrency: int = 8, semantic_timeout: float = 2.0):
        self.policy, self.store = policy, store
        self.semantic = semantic or SemanticEvaluator()
        self.semaphore = asyncio.Semaphore(concurrency)
        self.semantic_timeout = semantic_timeout

    async def audit(self, call: CallInput) -> AuditResult:
        encoded = json.dumps(call.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        prior = self.store.get(call.call_id)
        if prior:
            return self.store.save(prior, digest)
        findings = self.policy.evaluate(call)
        try:
            async with self.semaphore:
                verdict = await asyncio.wait_for(self.semantic.evaluate(call), timeout=self.semantic_timeout)
        except (asyncio.TimeoutError, Exception) as exc:
            log.warning("semantic evaluation unavailable call_id=%s error=%s", call.call_id, type(exc).__name__)
            from .evaluators import SemanticVerdict
            verdict = SemanticVerdict("uncertain", 0.0, ["Semantic evaluation unavailable"])
        risk = score(findings, verdict.status)
        critical = any(f.severity.value == "critical" for f in findings)
        review = critical or any(f.severity.value in {"high", "critical"} for f in findings) or verdict.status in {"uncertain", "flagged"}
        status = "flagged" if findings or verdict.status == "flagged" else ("review" if review else "safe")
        result = AuditResult(call_id=call.call_id, status=status, risk_score=risk, findings=findings,
                             review_required=review, semantic_status=verdict.status)
        return self.store.save(result, digest)

    async def batch(self, calls: list[CallInput]) -> list[AuditResult]:
        return await asyncio.gather(*(self.audit(call) for call in calls))
