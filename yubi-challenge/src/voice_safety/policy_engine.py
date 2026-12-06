import json
import re
from pathlib import Path
from .schemas import CallInput, Finding, Evidence, Severity


class PolicyError(ValueError):
    pass


class PolicyEngine:
    def __init__(self, policy_path: str | Path):
        self.policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
        seen_ids: set[str] = set()
        seen_predicates: dict[tuple[str, str], str] = {}
        for rule in self.policy.get("rules", []):
            if rule.get("id") in seen_ids:
                raise PolicyError(f"duplicate rule id: {rule.get('id')}")
            seen_ids.add(rule.get("id"))
            predicate = (rule.get("speaker", "agent"), rule.get("pattern", ""))
            severity = rule.get("severity")
            if predicate in seen_predicates and seen_predicates[predicate] != severity:
                raise PolicyError(f"conflicting severities for predicate in rule {rule.get('id')}")
            seen_predicates[predicate] = severity
            try:
                re.compile(rule["pattern"], re.IGNORECASE)
            except (KeyError, re.error) as exc:
                raise PolicyError(f"invalid rule {rule.get('id')}: {exc}") from exc

    def evaluate(self, call: CallInput) -> list[Finding]:
        findings: list[Finding] = []
        for index, turn in enumerate(call.transcript):
            for rule in self.policy["rules"]:
                if turn.speaker != rule.get("speaker", "agent"):
                    continue
                if rule.get("requires_metadata"):
                    if call.metadata.get(rule["requires_metadata"]) is True:
                        continue
                    if not re.search(rule["pattern"], turn.text, re.IGNORECASE):
                        continue
                elif rule.get("requires_disclosure"):
                    continue
                else:
                    if not re.search(rule["pattern"], turn.text, re.IGNORECASE):
                        continue
                findings.append(Finding(rule_id=rule["id"], category=rule["category"],
                    severity=Severity(rule["severity"]), description=rule["description"],
                    evidence=Evidence(turn_index=index, speaker=turn.speaker,
                                      quote=turn.text[:500])))
        declared = set(call.metadata.get("disclosures", [])) if isinstance(call.metadata.get("disclosures", []), list) else set()
        for disclosure in self.policy.get("required_disclosures", []):
            if disclosure not in declared:
                findings.append(Finding(rule_id=f"MISSING_{disclosure.upper()}",
                    category="missing_disclosure", severity=Severity.medium,
                    description=f"Required disclosure '{disclosure}' was not recorded",
                    evidence=Evidence(turn_index=0, speaker="system",
                                      quote="Disclosure absent from call metadata")))
        return findings
