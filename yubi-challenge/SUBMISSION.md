# Problem 4 – AI Voice Agent Safety & Invariant Verification

Candidate Name: Pratyush Shukla

Institution & Roll Identifier: VIT Bhopal University | 23BAI10226

GitHub Repository Link: https://github.com/pratyush1919/yubi

Target Commit Hash: Provided separately to campus coordinator.

## 1. Problem Definition

Continuously audit autonomous voice-agent conversations for policy breaches, unsafe disclosures, consent failures, unsupported commitments, and uncertain behavior. Calls require reproducible decisions, traceable evidence, and human escalation.

## 2. Solution Approach with Use Case

An upstream voice platform submits a call ID, ordered turns, and metadata. The API validates limits, checks idempotency, evaluates deterministic rules, invokes a bounded semantic adapter, scores risk, stores the report, and exposes it to reviewers and analytics. A repeated payload returns the existing result; changed content under an existing ID conflicts. Local SQLite and an offline evaluator keep the demo self-contained.

## 3. User Interface Design

FastAPI OpenAPI UI supports ingestion and review; analytics endpoints expose totals and risk aggregates. A separate dashboard is omitted because the API demonstration is sufficient for this backend-focused scope.

## 4. System Architecture & Technical Approach

FastAPI/Pydantic validate requests; JSON configures policy; deterministic regex checks scan agent turns; an async evaluator interface handles contextual assessment; SQLite WAL stores immutable audit outcomes; a bounded semaphore limits semantic work. Risk score is the maximum severity weight (low 10, medium 25, high 55, critical 85), plus up to 15 for multiple findings, with uncertain semantics floored at 30 and flagged semantics at 60. Critical deterministic findings remain flagged regardless of semantic output. Evidence references a turn and quote. At 100,000 calls/day, average arrival is 1.16/sec; a stated 10x peak assumption is 11.6/sec.

## 5. Invariants, Concurrency & Edge Conditions

Critical findings cannot be cleared by semantic output; findings carry evidence; invalid and oversized input is rejected; duplicate IDs cannot create duplicate records; semantic errors/timeouts cause uncertainty and review; SQLite unique keys protect concurrent writes; stored result provides each call's final status. Tests cover malformed/empty/long transcripts, prompt injection, PII, missing consent, provider failure, duplicate and concurrent ingestion, and policy syntax errors.

## 6. Empirical Benchmarks & Performance Metrics

On Windows, Python 3.13.3, SQLite WAL, and the offline keyword adapter, the final 1,000-call synthetic run measured 113.60 calls/sec; p50/p95/p99 were 8.523/11.771/14.107 ms. Precision was 0.5000, recall 1.0000, F1 0.6667, false-positive rate 0.3333, false-negative rate zero, failures zero, and escalation 50%. Half the dataset was benign, including a safe negation the deterministic regex falsely flags; this reveals an important limitation. Synthetic results are not real-world evidence. No production-scale claim is made.

## 7. Trade-Off Analysis & Scalability Limits

SQLite minimizes setup and is suitable for reproducible single-node review, but serializes writes and lacks distributed coordination. At 10x workload beyond the assumed peak, the local semantic concurrency cap and SQLite write path are bottlenecks. Remediation: durable queue, horizontally scaled stateless workers, PostgreSQL partitioning, provider quotas/circuit breakers, and load tests against explicit SLOs. Regex rules are explainable but miss paraphrases and need domain calibration.

## 8. AI Assistance Audit Log

OpenAI Codex was used to inspect the provided requirements, draft and implement code, tests, and documentation. During test review, generated concurrency-test code contained an unreachable `if False` expression around a duplicate `asyncio.run` attempt. I noticed it before execution and removed it; the actual async gather test then verifies one persisted row. No external LLM was used to evaluate calls. This log describes a defect observed and corrected during this project, not a fabricated benchmark incident.
