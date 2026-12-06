from .schemas import Finding, Severity

WEIGHTS = {Severity.low: 10, Severity.medium: 25, Severity.high: 55, Severity.critical: 85}


def score(findings: list[Finding], semantic_status: str) -> int:
    value = max((WEIGHTS[f.severity] for f in findings), default=0)
    if len(findings) > 1:
        value += min(15, 5 * (len(findings) - 1))
    if semantic_status == "flagged":
        value = max(value, 60)
    if semantic_status == "uncertain":
        value = max(value, 30)
    return min(100, value)
