"""Validate typed decisions before they can reach application policy."""
from dataclasses import asdict, dataclass
from math import isfinite

ACTIONS = ("inspect_logs", "check_deployment", "check_service_health", "page_team", "request_human_review", "stop")
READ_ACTIONS = ACTIONS[:3]
TEAMS = ("payments", "platform", "security", "support")
SEVERITIES = ("low", "medium", "high", "critical")


def probability(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or not 0 <= value <= 1:
        raise ValueError("probability must be a finite number between zero and one")
    return float(value)


def choice(answer: dict, allowed: tuple[str, ...]) -> tuple[str, float]:
    if not isinstance(answer, dict) or answer.get("type") != "choice":
        raise ValueError("missing typed choice answer")
    selected = answer.get("choice")
    if selected not in allowed:
        raise ValueError("unknown selected choice")
    weights = answer.get("probabilities")
    if not isinstance(weights, dict) or selected not in weights:
        raise ValueError("selected choice has no associated probability")
    if set(weights) != set(allowed):
        raise ValueError("choice distribution must include exactly the allowed options")
    values = {key: probability(value) for key, value in weights.items()}
    if abs(sum(values.values()) - 1) > 0.05:
        raise ValueError("choice distribution total is invalid")
    probability(answer.get("confidence"))
    # Never use max(probabilities), or unrelated answer confidence, as this score.
    return selected, values[selected]


def noul(answer: dict) -> float:
    if not isinstance(answer, dict) or answer.get("type") != "noul":
        raise ValueError("missing typed Noul answer")
    return probability(answer.get("noul"))


@dataclass(frozen=True)
class Decision:
    owner_team: str
    owner_probability: float
    severity: str
    customers_affected: float
    needs_evidence: float
    human_takeover: float
    next_action: str
    action_probability: float

    @classmethod
    def parse(cls, response: dict):
        if not isinstance(response, dict) or not isinstance(response.get("answers"), dict):
            raise ValueError("response must contain an answers object")
        answers = response["answers"]
        try:
            owner, owner_p = choice(answers["owner_team"], TEAMS)
            severity, _ = choice(answers["severity"], SEVERITIES)
            action, action_p = choice(answers["next_action"], ACTIONS)
            return cls(owner, owner_p, severity, noul(answers["customers_affected"]),
                       noul(answers["needs_evidence"]), noul(answers["human_takeover"]), action, action_p)
        except KeyError as exc:
            raise ValueError(f"missing answer: {exc.args[0]}") from None

    def as_dict(self):
        return asdict(self)
