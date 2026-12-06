import asyncio
import json
from pathlib import Path
from .evaluators import KeywordSemanticEvaluator
from .orchestration import Auditor
from .policy_engine import PolicyEngine
from .store import AuditStore
from .schemas import CallInput

async def main():
    base = Path(__file__).resolve().parents[2]
    store = AuditStore(base / "demo.sqlite3")
    auditor = Auditor(PolicyEngine(base / "config" / "policies.json"), store, KeywordSemanticEvaluator())
    calls = [CallInput.model_validate(item) for item in json.loads((base / "sample_data" / "calls.json").read_text(encoding="utf-8"))]
    results = await auditor.batch(calls)
    print(json.dumps({"audits": [r.model_dump(mode="json") for r in results], "analytics": store.analytics()}, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
