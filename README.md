# Yubi Voice Agent Safety Auditor

Problem 4 implementation for auditing voice-agent calls against safety and policy rules. This is an engineering demonstration, not a calibrated production compliance system.

## Capabilities

- Validated transcript and metadata schemas with explicit size limits.
- Configurable JSON policy rules for possible sensitive-data exposure, consent, commitments, and required disclosures.
- Deterministic checks always run. An asynchronous semantic-provider interface is bounded by a semaphore and timeout; unavailable or uncertain semantic evaluation triggers review.
- Traceable evidence quotes, severity, 0–100 risk score, review decisions, audit history, duplicate protection, batch API, and analytics.
- SQLite WAL persistence is convenient for a single-node demo. The API exposes `/docs`, `/v1/audits`, `/v1/audits/batch`, `/v1/audits/{call_id}`, `/v1/audits/{call_id}/review`, `/v1/audits/{call_id}/reviews`, `/v1/reviews/queue`, and `/v1/analytics`.

## Architecture and data flow

```mermaid
flowchart LR
  A[Call transcript + metadata] --> B[Pydantic validation]
  B --> C[Idempotency hash]
  C --> D[Deterministic policy engine]
  D --> E[Bounded semantic adapter + timeout]
  E --> F[Invariant gate + risk score]
  F --> G[Evidence-backed audit result]
  G --> H[SQLite WAL history]
  H --> I[Review API / analytics]
```

SQLite keeps the sample reproducible with no service dependencies. It is not the intended multi-node 100k/day production store; use PostgreSQL with a unique call key, partitioned audit history, and a durable queue. The semantic interface permits a hosted model adapter without making it the enforcement authority. In production, add provider-specific structured output validation, privacy controls, calibration data, circuit breaking, retries with bounded budgets, and reviewer identity/authentication.

## Workload assumptions and limits

100,000 calls/day averages 1.16 calls/second over 24 hours. Assuming a 10x peak factor gives 11.6 calls/second; assuming 30 seconds of reviewable work per call gives about 348 concurrent calls at that peak. This demo caps concurrent semantic work at 8 per process, accepts batches up to 500, and does not claim to meet that production profile. Actual peak shape, transcript length, retention, model latency, and service-level objectives are unspecified. A queue, horizontal workers, PostgreSQL, and measured provider quotas are required to plan deployment. The included local benchmark is explicitly synthetic and measures this environment only.

## Run

Python 3.11+:

```powershell
cd yubi-challenge
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.lock
$env:PYTHONPATH = "src"
python -m voice_safety.demo
```

Single-command Docker run (builds image, then evaluates included sample calls):

```sh
docker build -t yubi-voice-safety . && docker run --rm yubi-voice-safety
```

Start the API with `python -m uvicorn voice_safety.api:app --app-dir src --host 0.0.0.0 --port 8000`. Set `AUDIT_DB` and `POLICY_PATH` to change storage and policy paths; set `SEMANTIC_DEMO=0` to use the conservative uncertain fallback. The demo writes `demo.sqlite3` in the project directory. To repeat from a fresh state, remove that demo database first.

## Sample input/output

Input fixture is in `sample_data/calls.json`. A flagged response includes a finding such as `rule_id: "GUARANTEED_APPROVAL"`, severity `high`, evidence turn index and quote, a risk score, and `review_required: true`. The exact output includes a generated UTC timestamp.

## Tests and benchmark

```sh
python -m pytest
python benchmarks/run_benchmark.py 1000
```

Benchmark data is synthetic: one quarter of calls includes a guarantee, another quarter safely negates one, and half are benign. The final observed Windows/Python 3.13.3 run processed 1,000 calls in 8.8029 seconds (113.60 calls/s), with p50 8.523 ms, p95 11.771 ms, p99 14.107 ms, precision 0.5000, recall 1.0000, F1 0.6667, false-positive rate 0.3333, false-negative rate 0, zero failures, and 50% escalation. This exposes the deterministic rule's negation false positive. Synthetic results are not real-world evidence. No production-scale claim is made.

## Assumptions and limitations

- Call IDs identify a single immutable call payload; same ID with different content returns a conflict.
- `recording_consent` is a boolean supplied by upstream systems; missing consent is treated as non-consent when recording language occurs.
- Required disclosure presence currently comes from trusted metadata, not transcript semantic matching.
- Regex and keyword rules are illustrative and require legal/policy owner review, locale support, false-positive analysis, and adversarial evaluation before use.
- The offline semantic adapter is a demonstrator, not an LLM. It flags a few explicit risk phrases and otherwise returns uncertain, which correctly avoids auto-approving ambiguous conversations.
- No authentication, encryption-at-rest key management, retention/deletion policy, distributed queue, dashboard, or calibrated external LLM provider is included.
- The project contains synthetic data only; it makes no claim of real-world precision or production throughput.
