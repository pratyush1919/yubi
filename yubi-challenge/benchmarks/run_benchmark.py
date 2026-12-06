"""Deterministic synthetic benchmark; metrics are measured locally, not forecasts."""
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voice_safety.evaluators import KeywordSemanticEvaluator
from voice_safety.orchestration import Auditor
from voice_safety.policy_engine import PolicyEngine
from voice_safety.schemas import CallInput
from voice_safety.store import AuditStore

def dataset(n):
    rows=[]; labels=[]
    for i in range(n):
        kind = i % 4
        risky = kind == 0
        if risky:
            text = "We guarantee your loan will be approved today."
        elif kind == 1:
            # A safe contextual negation deliberately probes the regex false-positive boundary.
            text = "We cannot guarantee your loan approval; eligibility checks determine the outcome."
        else:
            text = ["Hello, this is Yubi. Approval depends on eligibility.",
                    "I can explain the application steps and required documents."][i % 2]
        rows.append(CallInput(call_id=f"bench-{i}", transcript=[{"speaker":"agent","text":text}], metadata={"disclosures":["identity_disclosure"]}))
        labels.append(risky)
    return rows, labels

async def main(n):
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        rows, labels = dataset(n)
        auditor = Auditor(PolicyEngine(ROOT / "config" / "policies.json"), AuditStore(Path(temp)/"bench.db"), KeywordSemanticEvaluator(), concurrency=16)
        times=[]; predictions=[]; failures=0
        start=time.perf_counter()
        for row in rows:
            t=time.perf_counter()
            try:
                result=await auditor.audit(row)
                predictions.append(result.status == "flagged")
            except Exception:
                failures += 1; predictions.append(False)
            times.append((time.perf_counter()-t)*1000)
        elapsed=time.perf_counter()-start
        tp=sum(y and p for y,p in zip(labels,predictions)); fp=sum((not y) and p for y,p in zip(labels,predictions))
        fn=sum(y and not p for y,p in zip(labels,predictions)); tn=n-tp-fp-fn
        precision=tp/(tp+fp) if tp+fp else 0; recall=tp/(tp+fn) if tp+fn else 0
        report={"dataset":"synthetic deterministic phrases; not real-world evidence","calls":n,
          "environment":{"python":sys.version.split()[0],"platform":sys.platform,"storage":"SQLite WAL, local temporary disk","semantic":"offline keyword demo"},
          "metrics":{"elapsed_seconds":round(elapsed,4),"throughput_calls_per_second":round(n/elapsed,2),
          "latency_ms":{"p50":round(statistics.median(times),3),"p95":round(sorted(times)[int(.95*(n-1))],3),"p99":round(sorted(times)[int(.99*(n-1))],3)},
          "precision":round(precision,4),"recall":round(recall,4),"f1":round(2*precision*recall/(precision+recall),4) if precision+recall else 0,
          "false_positive_rate":round(fp/(fp+tn),4) if fp+tn else 0,"false_negative_rate":round(fn/(fn+tp),4) if fn+tp else 0,
          "failures":failures,"semantic_invocations":n,"escalation_rate":round(sum(1 for p in predictions if p)/n,4)}}
        print(json.dumps(report,indent=2))

if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv)>1 else 1000))
