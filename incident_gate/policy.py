"""Bounded action authorization, independent from the decision provider."""
from dataclasses import dataclass
from .contracts import Decision, READ_ACTIONS


@dataclass(frozen=True)
class Authorization:
    action: str
    reason: str


def next_read(executed: set[str], preferred: str | None = None) -> str:
    ordered = ((preferred,) if preferred in READ_ACTIONS else ()) + READ_ACTIONS
    return next((action for action in ordered if action not in executed), "request_human_review")


def authorize(decision: Decision, evidence: list[dict], executed: set[str]) -> Authorization:
    if decision.human_takeover >= 0.5 or decision.next_action == "request_human_review":
        return Authorization("request_human_review", "human_review_requested")
    if decision.action_probability < 0.55:
        return Authorization("request_human_review", "selected_probability_below_0.55")
    if decision.action_probability < 0.80:
        return Authorization(next_read(executed), "selected_probability_requires_evidence")
    if decision.needs_evidence >= 0.5:
        return Authorization(next_read(executed), "more_evidence_requested")
    if decision.next_action == "page_team":
        confirmed = any(item.get("customers_affected") is True for item in evidence)
        if decision.customers_affected < 0.80 or not confirmed:
            return Authorization(next_read(executed, "check_service_health"), "customer_impact_not_confirmed")
        if decision.owner_probability < 0.80:
            return Authorization("request_human_review", "owner_team_uncertain")
    if decision.next_action in executed and decision.next_action in READ_ACTIONS:
        return Authorization(next_read(executed), "repeated_read_avoided")
    return Authorization(decision.next_action, "policy_passed")
