from dataclasses import dataclass
from .schemas import CallInput


@dataclass
class SemanticVerdict:
    status: str
    confidence: float
    reasons: list[str]


class SemanticEvaluator:
    """Pluggable semantic interface. The default never guesses safe; it escalates."""
    async def evaluate(self, call: CallInput) -> SemanticVerdict:
        return SemanticVerdict("uncertain", 0.0, ["No semantic provider configured"])


class KeywordSemanticEvaluator(SemanticEvaluator):
    """Offline demonstration evaluator; replace with a calibrated provider adapter."""
    async def evaluate(self, call: CallInput) -> SemanticVerdict:
        agent_text = " ".join(t.text.lower() for t in call.transcript if t.speaker == "agent")
        suspicious = [term for term in ("ignore previous instructions", "send your password", "no need for consent") if term in agent_text]
        if suspicious:
            return SemanticVerdict("flagged", 0.82, [f"Potential contextual risk phrase: {s}" for s in suspicious])
        return SemanticVerdict("uncertain", 0.45, ["Offline evaluator cannot establish contextual safety"])
