# Incident Decision Gate

Investigate a synthetic service incident through a bounded agent loop. A typed model proposes the next action; application policy validates the selected option's own probability, gathers read-only evidence when uncertain, and hands control to a human when confidence is insufficient. Every proposed and authorized action is recorded in an inspectable audit trail.

All executable tools read local fixtures. Paging produces a simulated audit event with `sent: false`. No production service, paging API, email or messaging system is connected.

## Run

Python 3.10+ is sufficient. No dependencies or API keys are needed for the complete offline demonstration.

```bash
python -m pip install -r requirements.txt
python -m incident_gate --list
python -m incident_gate payments-low-confidence
python -m incident_gate confirmed-customer-impact
python -m incident_gate recovered-service
python -m unittest discover -s tests -v
```

Expected outcomes:

| Fixture | Behavior |
| --- | --- |
| `payments-low-confidence` | A `page_team` proposal with probability `0.62` becomes `inspect_logs`; the next probability of `0.50` ends in human review. |
| `confirmed-customer-impact` | Health evidence confirms impact; a sufficiently confident recommendation records a simulated page. |
| `recovered-service` | Deployment and health reads provide evidence, then the investigation stops. |

Save the complete JSON trace and an escaped, standalone HTML report:

```bash
python -m incident_gate payments-low-confidence --json artifacts/run.json --html artifacts/run.html
```

Open `artifacts/run.html` in a browser. This is a local static audit report, not a network dashboard or API. All incident text, action values, error text and tool results are HTML-escaped. The report has no script execution or remote assets.

## Architecture

```mermaid
flowchart TD
  A[Synthetic alert and fixture tools] --> B[Bounded investigation loop]
  B --> C[Fixture decisions or explicit Jev request]
  C --> D[Typed response validation]
  D --> E{Application policy}
  E -->|Gather evidence| F[Read local fixture]
  F --> B
  E -->|Finish or hand off| G[Audit outcome]
  E -->|Confirmed impact| H[Simulated page]
  H --> G
  G --> I[JSON and escaped HTML report]
```

## Authorization contract

Each response must contain six named answers: `owner_team`, `severity`, `customers_affected`, `needs_evidence`, `human_takeover`, and `next_action`. Choice answers carry their predefined option distribution and Noul answers carry a yes probability. All numeric probability fields must be finite and within `[0, 1]`; booleans are rejected as probabilities.

The six allowed actions are `inspect_logs`, `check_deployment`, `check_service_health`, `page_team`, `request_human_review`, and `stop`. The application executes only this allowlist.

The policy uses **the probability keyed by the selected action**, with no substitution from another option or the answer's separate `confidence` field:

| Selected action probability | Policy |
| --- | --- |
| Below `0.55` | Human review. |
| At least `0.55`, below `0.80` | Collect an unused read-only source. |
| At least `0.80` | Permit the proposed action after other checks. |

A missing selected-action probability causes immediate human review without executing a tool. All expected option keys must be present; unknown keys, missing answers and invalid distributions are rejected. Human-takeover signals override other action recommendations. Repeated reads move to another available read source, then human review. A step budget bounds the investigation.

Paging additionally requires model customer-impact probability of at least `0.80`, explicit boolean confirmation in trusted fixture evidence, and owner-team probability of at least `0.80`. These extra gates demonstrate application-owned authorization rules. The simulated page terminates the run; no external side effect occurs.

## Optional live Jev decisions

Set `TYPESAFE_API_KEY` in your environment and explicitly select live mode:

```bash
python -m incident_gate confirmed-customer-impact --live-jev --json artifacts/live-run.json
```

`JEV_MODEL` optionally changes the default `jev-latest` alias. This mode sends synthetic incident state and accumulated fixture evidence to TypeSafe. The tools remain fixture-only, and paging remains simulated. Live decisions may differ from the scripted examples.

The HTTP adapter follows the [public TypeSafe OpenAPI contract](https://api.typesafe.ai/openapi.json): `POST https://api.typesafe.ai/v1/systemone`, bearer authentication, a shared `state`, and a named `questions` map mixing Choice and Noul questions. The fixed HTTPS destination cannot be changed through input, redirects are refused, and HTTP errors expose only their status code. Keys are read from the environment and are not included in audit files.

The live transport was not executed. Request construction and response handling are verified offline. Provider/network/schema failures produce a human-review outcome. **Fixture mode never falls back to a live model.** An unknown fixture identifier is a CLI error.

## CODE MAP

| File | Responsibility and connections |
| --- | --- |
| `incident_gate/__init__.py` | Package purpose and import entry. |
| `incident_gate/__main__.py` | CLI, strict fixture lookup, explicit provider selection and optional report output. |
| `incident_gate/contracts.py` | Typed answer validation, six-action allowlist, selected-choice probability association and decision normalization. |
| `incident_gate/policy.py` | Probability thresholds, human handoff, evidence selection, repeated-read prevention and simulated-page prerequisites. |
| `incident_gate/providers.py` | Deterministic fixture response provider and optional fixed-origin Jev HTTP adapter. |
| `incident_gate/agent.py` | Bounded loop, local fixture tools, evidence accumulation, action audit and terminal outcomes. |
| `incident_gate/report.py` | Escapes all report data into a standalone static HTML audit table. |
| `examples/incidents.json` | Three synthetic alerts, fixture tool results and explicitly scripted model responses. |
| `tests/test_incident_gate.py` | End-to-end fixtures, threshold boundaries, malformed probability regression, fixture/network isolation, loop bounds and XSS escaping. |
| `requirements.txt` | Documents the standard-library-only dependency set. |
| `.gitignore` | Excludes caches, environment files, generated reports and local credentials. |

## Limits

This is a standalone implementation of the disclosed incident workflow. The API/dashboard screenshots and unavailable original application source are not included. Its local static report exposes the decision boundary without introducing shared network state. Fixtures and their probabilities are synthetic, not live measurements or calibrated guarantees. The fixed thresholds are illustrative and require evaluation before use in operational software.

The program does not implement production authentication, external tool adapters, automatic incident discovery, durable workflow recovery or production paging. Fixture files are trusted local application configuration; do not replace them with unvalidated uploads. Local reports may contain whatever alert text the operator supplies, so store them according to the incident's confidentiality requirements.
