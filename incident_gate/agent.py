"""Run a finite investigation using synthetic fixture tools only."""
from copy import deepcopy
from .contracts import Decision, READ_ACTIONS
from .policy import authorize


def run(incident: dict, provider, max_steps: int = 8) -> dict:
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or not 1 <= max_steps <= 100:
        raise ValueError("max_steps must be an integer between 1 and 100")
    state = {"incident_id": incident["id"], "alert": incident["alert"], "evidence": [], "executed_reads": []}
    audit = []
    status = "budget_exhausted"
    for step in range(max_steps):
        event = {"step": step + 1}
        try:
            response = provider.evaluate(deepcopy(state))
            decision = Decision.parse(response)
            event["response"] = response
            event["decision"] = decision.as_dict()
            authorization = authorize(decision, state["evidence"], set(state["executed_reads"]))
            action = authorization.action
            event["authorized_action"] = action
            event["reason"] = authorization.reason
            if action in READ_ACTIONS:
                value = incident.get("tools", {}).get(action)
                if not isinstance(value, dict):
                    raise ValueError(f"fixture tool unavailable: {action}")
                evidence = {"tool": action, **deepcopy(value)}
                state["evidence"].append(evidence)
                state["executed_reads"].append(action)
                event["tool_result"] = evidence
            elif action == "page_team":
                event["tool_result"] = {"simulated": True, "team": decision.owner_team, "sent": False}
                status = "simulated_page"
            elif action == "request_human_review":
                status = "human_review"
            elif action == "stop":
                status = "completed"
            else:
                raise ValueError("action outside executable allowlist")
        except (ValueError, TypeError, KeyError, RuntimeError) as exc:
            event["authorized_action"] = "request_human_review"
            event["reason"] = "invalid_or_unavailable_decision"
            event["error"] = str(exc)
            status = "human_review"
        audit.append(event)
        if status != "budget_exhausted":
            break
    return {"incident_id": state["incident_id"], "alert": state["alert"], "status": status,
            "evidence": state["evidence"], "audit": audit, "production_actions_sent": 0}
