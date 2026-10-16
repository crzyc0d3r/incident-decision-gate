"""Command-line entry for bounded fixture investigations and local audit reports."""
import argparse
import json
from pathlib import Path
from .agent import run
from .providers import FixtureProvider, JevProvider
from .report import html_report


def main():
    parser = argparse.ArgumentParser(description="Investigate fixture incidents with an explicit decision policy")
    parser.add_argument("incident", nargs="?", default="payments-low-confidence")
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).resolve().parent.parent / "examples" / "incidents.json")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--live-jev", action="store_true", help="Explicitly send synthetic incident state to TypeSafe Jev")
    parser.add_argument("--max-steps", type=int, default=8)
    parser.add_argument("--json", type=Path, help="Save audit JSON")
    parser.add_argument("--html", type=Path, help="Save escaped local HTML audit")
    args = parser.parse_args()
    incidents = json.loads(args.fixtures.read_text(encoding="utf-8"))
    if args.list:
        for incident in incidents:
            print(incident["id"])
        return
    incident = next((item for item in incidents if item["id"] == args.incident), None)
    if incident is None:
        parser.error("unknown fixture incident; no live fallback is permitted")
    provider = JevProvider() if args.live_jev else FixtureProvider(incident["responses"])
    result = run(incident, provider, args.max_steps)
    content = json.dumps(result, indent=2, ensure_ascii=False)
    for path, body in ((args.json, content), (args.html, html_report(result))):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
