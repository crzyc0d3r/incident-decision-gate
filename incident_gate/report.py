"""Render a local static audit report with all untrusted text HTML-escaped."""
from html import escape
import json


def html_report(result: dict) -> str:
    rows = []
    for item in result["audit"]:
        decision = item.get("decision", {})
        cells = [str(item["step"]), str(decision.get("next_action", "invalid")),
                 str(decision.get("action_probability", "n/a")), item["authorized_action"], item["reason"],
                 json.dumps(item.get("tool_result", item.get("error", "")), ensure_ascii=False)]
        rows.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in cells) + "</tr>")
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Incident audit</title><style>body{font:16px system-ui;margin:3rem;max-width:1200px;color:#182332;background:#fafbfc}h1{font-size:2rem}table{border-collapse:collapse;width:100%;background:white}td,th{border:1px solid #d7dfe8;padding:.8rem;text-align:left;vertical-align:top}td:last-child{overflow-wrap:anywhere}p{line-height:1.6}.status{font-weight:bold}</style>
<h1>Incident decision audit</h1>""" + f"<p>{escape(result['alert'])}</p><p class='status'>Outcome: {escape(result['status'])}</p>" + "<p>All tools use synthetic local fixtures. No production actions were sent.</p><table><thead><tr><th>Step</th><th>Proposed action</th><th>Selected probability</th><th>Authorized action</th><th>Policy reason</th><th>Result</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></html>"
