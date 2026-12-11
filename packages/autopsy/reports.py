"""Self-contained, print-friendly HTML reports from observed analysis only."""
from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any


def render_html(analysis: dict[str, Any], experiment: dict[str, Any], analysis_href: str = "analysis.json") -> str:
    model = (experiment.get("config") or {}).get("model", {}).get("repo_id", "Unspecified model")
    env = (experiment.get("config") or {}).get("environment", {}).get("id") or "Unverified environment"
    provenance = analysis.get("provenance", {}).get("kind", "unknown")
    if not analysis.get("results_available"):
        return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>VLA Autopsy report</title><body><h1>No observed results</h1><p>A report cannot be generated from an experiment plan alone.</p></body></html>"""
    rows = []
    for item in analysis.get("robustness_metrics", []):
        baseline = item.get("baseline") or {}
        perturbed = item.get("perturbed") or {}
        rows.append("<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            item["perturbation"], item["severity"], _percent(baseline.get("rate")), _percent(perturbed.get("rate")),
            item.get("paired_n"), _percent(item.get("paired_breakage_rate")), _interval(item.get("paired_bootstrap_95")),
        )) + "</tr>")
    if not rows:
        rows.append('<tr><td colspan="7">No matched perturbation pairs were observed.</td></tr>')
    verdict = analysis.get("engineering_verdict") or {}
    reasons = "".join(f"<li>{html.escape(reason)}</li>" for reason in verdict.get("reasons", [])) or "<li>No verdict rules applied.</li>"
    recommendations = "".join(f"<li><b>{html.escape(item['title'])}</b><p>{html.escape(item['suggested_remediation'])}</p><small>Observed breakages: {item['affected_rollout_count']} · {html.escape(item['follow_up_experiment'])}</small></li>" for item in analysis.get("remediation_recommendations", [])) or "<li>No evidence-supported recommendations yet.</li>"
    failures = analysis.get("failure_class_counts") or {}
    failure_html = "".join(f"<li>{html.escape(name.replace('_', ' ').title())}: {count}</li>" for name, count in sorted(failures.items())) or "<li>No classified policy failures.</li>"
    case_html = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            item["rollout_id"], item["task_id"], item["perturbation"] or "nominal",
            item["primary_class"], item["onset_s"] if item["onset_s"] is not None else "Unknown",
            "; ".join(map(str, item["evidence"])) or "No supporting event evidence",
        )) + "</tr>" for item in analysis.get("failure_cases", [])[:100]
    ) or '<tr><td colspan="6">No policy failure observations.</td></tr>'
    outcome = analysis.get("valid_policy_outcomes", 0)
    infra = sum((analysis.get("infrastructure_outcomes") or {}).values())
    baseline_stats = analysis.get("baseline_metrics") or {}
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>VLA Autopsy · {html.escape(analysis['experiment_id'])}</title>
<style>
:root{{color-scheme:dark;--bg:#0b1015;--panel:#131b22;--line:#2a3640;--text:#e4edf1;--muted:#9cabb3;--mint:#8de0c3;--amber:#e9b36f}}*{{box-sizing:border-box}}body{{margin:0 auto;padding:36px 22px 72px;max-width:1100px;background:var(--bg);color:var(--text);font:15px/1.6 system-ui,sans-serif}}h1,h2{{font-family:system-ui,sans-serif;line-height:1.2}}h1{{font-size:clamp(30px,5vw,48px);letter-spacing:-.04em}}h2{{font-size:20px;margin:0 0 14px}}p,small{{color:var(--muted)}}.eyebrow,code{{font:12px ui-monospace,monospace;color:var(--mint)}}.hero,.panel{{border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:22px;margin:18px 0}}.chips{{display:flex;gap:8px;flex-wrap:wrap}}.chip{{border:1px solid var(--line);border-radius:99px;padding:4px 10px;color:var(--muted);font-size:12px}}.verdict{{border-left:3px solid var(--amber);padding-left:14px}}.metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}}.metric{{background:#0d1419;border:1px solid var(--line);padding:15px;border-radius:9px}}.metric b{{display:block;font-size:23px;color:var(--mint)}}.table-wrap{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{text-align:left;padding:10px;border-bottom:1px solid var(--line);white-space:nowrap}}th{{color:var(--muted);font:11px ui-monospace,monospace}}li{{margin:.55em 0}}button{{background:#24342f;border:1px solid #537967;color:var(--mint);border-radius:7px;padding:8px 12px;cursor:pointer}}footer{{color:var(--muted);font-size:12px;margin-top:28px}}@media(max-width:600px){{body{{padding:20px 13px 40px}}.metrics{{grid-template-columns:1fr}}.hero,.panel{{padding:16px}}}}@media print{{:root{{color-scheme:light;--bg:#fff;--panel:#fff;--line:#bbb;--text:#111;--muted:#444;--mint:#17634b;--amber:#81500e}}body{{background:white;color:#111;padding:0}}.hero,.panel{{break-inside:avoid}}button{{display:none}}}}
</style></head><body>
<header class="hero"><div class="eyebrow">VLA AUTOPSY · ROBOTICS EVALUATION REPORT</div><h1>Failure evidence, not just outcomes.</h1><p>Experiment <code>{html.escape(analysis['experiment_id'])}</code></p><div class="chips"><span class="chip">{html.escape(provenance.replace('_',' ').upper())}</span><span class="chip">{html.escape(str(model))}</span><span class="chip">{html.escape(str(env))}</span></div></header>
<section class="panel"><h2>Evidence snapshot</h2><div class="metrics"><div class="metric"><b>{outcome}</b>Valid policy outcomes</div><div class="metric"><b>{analysis['source_rollout_count']}</b>Observed records</div><div class="metric"><b>{infra}</b>Infrastructure / incomplete outcomes</div></div><p>Nominal success: {_percent(baseline_stats.get('rate'))} · 95% Wilson interval: {_interval(baseline_stats.get('wilson_95'))}</p></section>
<section class="panel"><h2>Paired robustness comparison</h2><div class="table-wrap"><table><thead><tr><th>PERTURBATION</th><th>SEVERITY</th><th>NOMINAL</th><th>PERTURBED</th><th>PAIRS</th><th>BREAKAGE</th><th>PAIRED 95% CI</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div><p>Each pair shares task and seed. Infrastructure outcomes are reported separately and excluded from policy success denominators.</p></section>
<section class="panel verdict"><h2>Engineering verdict · {html.escape(verdict.get('verdict','insufficient_evidence').replace('_',' ').title())}</h2><ul>{reasons}</ul><p>Simulation research evidence is not physical deployment certification.</p></section>
<section class="panel"><h2>Failure classifications</h2><ul>{failure_html}</ul><h3>Failure evidence · up to 100 observed episodes</h3><div class="table-wrap"><table><thead><tr><th>ROLLOUT</th><th>TASK</th><th>CONDITION</th><th>CLASS</th><th>ONSET (S)</th><th>SUPPORTING EVIDENCE</th></tr></thead><tbody>{case_html}</tbody></table></div></section>
<section class="panel"><h2>Engineering hypotheses to investigate</h2><ul>{recommendations}</ul><p>Recommendations are follow-up hypotheses. The proposed remediation has not been proven by these observations.</p></section>
<section class="panel"><h2>Method and provenance</h2><p>Manifest hash: <code>{html.escape(experiment.get('manifest_hash',''))}</code>. Rollout identities and outcomes were validated against the experiment plan before analysis.</p><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in analysis.get('limitations', []))}</ul><button onclick="window.print()">Print / save PDF</button><a download href="{html.escape(analysis_href, quote=True)}">Download analysis JSON</a> · <a download href="{html.escape(Path(analysis_href).with_suffix('.csv').name, quote=True)}">Download robustness CSV</a></section>
<footer>Generated by VLA Autopsy. Preserve the source experiment manifest and rollout artifacts with this report.</footer></body></html>"""


def write_html(path: str | Path, analysis: dict[str, Any], experiment: dict[str, Any]) -> Path:
    output = Path(path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    json_path = output.with_suffix(".json")
    json_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_robustness_csv(output.with_suffix(".csv"), analysis)
    output.write_text(render_html(analysis, experiment, json_path.name), encoding="utf-8")
    return output


def write_robustness_csv(path: str | Path, analysis: dict[str, Any]) -> Path:
    output = Path(path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    columns = ["experiment_id", "perturbation", "severity", "paired_n", "baseline_successes", "baseline_rate", "baseline_wilson_95", "perturbed_successes", "perturbed_rate", "perturbed_wilson_95", "absolute_degradation", "robustness_retention", "baseline_success_to_perturbed_failure", "baseline_failure_to_perturbed_success", "paired_breakage_rate", "paired_breakage_denominator", "paired_breakage_wilson_95", "paired_bootstrap_95", "mcnemar_exact_p"]
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for metric in analysis.get("robustness_metrics", []):
            baseline = metric.get("baseline") or {}
            perturbed = metric.get("perturbed") or {}
            writer.writerow({
                "experiment_id": analysis.get("experiment_id"),
                "perturbation": metric.get("perturbation"), "severity": metric.get("severity"), "paired_n": metric.get("paired_n"),
                "baseline_successes": baseline.get("successes"), "baseline_rate": baseline.get("rate"),
                "baseline_wilson_95": json.dumps(baseline.get("wilson_95")),
                "perturbed_successes": perturbed.get("successes"), "perturbed_rate": perturbed.get("rate"),
                "perturbed_wilson_95": json.dumps(perturbed.get("wilson_95")),
                **{key: metric.get(key) if not isinstance(metric.get(key), (dict, list)) else json.dumps(metric.get(key), sort_keys=True) for key in columns[10:]},
            })
    return output


def _percent(value):
    return "Unavailable" if value is None else f"{100 * value:.1f}%"


def _interval(value):
    if not value:
        return "Unavailable"
    if isinstance(value, dict):
        return f"[{100*value['low']:.1f}, {100*value['high']:.1f}]%"
    return f"[{100*value[0]:.1f}, {100*value[1]:.1f}]%"
