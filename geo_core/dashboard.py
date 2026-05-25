"""Single-file static dashboard generation for GEO reports."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Mapping


def generate_dashboard_html(dataset: Mapping[str, Any]) -> str:
    """Render a self-contained HTML dashboard with inline CSS and data."""

    project = dict(dataset.get("project", {}))
    brand = dict(dataset.get("brand", {}))
    metrics = dict(dataset.get("metrics", {}))
    runs = list(dataset.get("sampling_runs", []))
    diagnoses = list(dataset.get("diagnoses", []))
    actions = list(dataset.get("actions", []))
    experiments = list(dataset.get("experiments", []))
    citations = list(dataset.get("citations", []))
    source_snapshots = list(dataset.get("source_snapshots", []))
    claims = list(dataset.get("claims", []))
    claim_source_matches = list(dataset.get("claim_source_matches", []))
    evidence_bundles = list(dataset.get("evidence_bundles", []))
    content_tasks = list(dataset.get("content_tasks", []))
    surface_assets = list(dataset.get("surface_assets", []))

    title = f"{project.get('name', 'GEO Project')} Dashboard"
    data_json = _safe_json(dataset)
    cards = _metric_cards(metrics)
    run_rows = _run_rows(runs)
    action_items = _list_items(actions, _action_text, "No action candidates yet.")
    diagnosis_items = _list_items(diagnoses, _diagnosis_text, "No deterministic diagnoses yet.")
    experiment_items = _list_items(experiments, _experiment_text, "No experiment memory yet.")
    evidence_items = _list_items(evidence_bundles, _evidence_text, "No evidence bundles yet.")
    citation_items = _list_items(citations, _citation_text, "No citations yet.")
    audit_items = _audit_items(claims, claim_source_matches, source_snapshots, citations)
    content_items = _list_items(content_tasks, _content_text, "No content tasks yet.")
    surface_items = _list_items(surface_assets, _surface_text, "No AI-native assets yet.")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      color-scheme: light;
      --ink: #1e2528;
      --muted: #69757c;
      --line: #d9e0e3;
      --panel: #ffffff;
      --bg: #f5f7f4;
      --green: #176f52;
      --blue: #245c8f;
      --gold: #9a6a16;
      --red: #a23b3b;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.45;
    }}
    header {{
      padding: 28px clamp(18px, 4vw, 48px) 20px;
      border-bottom: 1px solid var(--line);
      background: #fbfcfa;
    }}
    main {{
      width: min(1180px, calc(100% - 32px));
      margin: 22px auto 40px;
      display: grid;
      gap: 18px;
    }}
    h1, h2 {{ margin: 0; font-weight: 720; letter-spacing: 0; }}
    h1 {{ font-size: clamp(26px, 3vw, 42px); }}
    h2 {{ font-size: 18px; }}
    .subtitle {{ margin-top: 8px; color: var(--muted); max-width: 900px; }}
    .grid {{ display: grid; gap: 14px; grid-template-columns: repeat(4, minmax(0, 1fr)); }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      overflow: hidden;
    }}
    .metric {{ min-height: 122px; display: flex; flex-direction: column; gap: 8px; }}
    .metric strong {{ font-size: 28px; line-height: 1.1; overflow-wrap: anywhere; }}
    .metric span {{ color: var(--muted); font-size: 13px; }}
    .bar {{ height: 8px; background: #e8eeec; border-radius: 999px; overflow: hidden; margin-top: auto; }}
    .bar i {{ display: block; height: 100%; background: var(--green); width: var(--value); }}
    .cols {{ display: grid; gap: 18px; grid-template-columns: 1.4fr .9fr; align-items: start; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
    th, td {{ padding: 10px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-size: 12px; font-weight: 650; }}
    td {{ font-size: 14px; overflow-wrap: anywhere; }}
    ul {{ margin: 12px 0 0; padding-left: 18px; }}
    li {{ margin: 8px 0; }}
    .stack {{ display: grid; gap: 18px; }}
    .pill {{
      display: inline-block;
      padding: 2px 8px;
      border: 1px solid var(--line);
      border-radius: 999px;
      color: var(--muted);
      font-size: 12px;
      white-space: nowrap;
    }}
    .footer {{ color: var(--muted); font-size: 12px; }}
    @media (max-width: 900px) {{
      .grid, .cols {{ grid-template-columns: 1fr; }}
      header {{ padding-top: 22px; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>{html.escape(str(brand.get("name") or project.get("name") or "GEO Project"))}</h1>
    <div class="subtitle">
      {html.escape(str(project.get("name", "GEO Project")))} · Generated at {html.escape(str(project.get("generated_at", "unknown")))}
    </div>
  </header>
  <main>
    <section class="grid" aria-label="Core metrics">
      {cards}
    </section>
    <section class="cols">
      <div class="panel">
        <h2>Sampling Coverage</h2>
        <table>
          <thead><tr><th>Provider</th><th>Query</th><th>Mode</th><th>Region</th><th>Answers</th></tr></thead>
          <tbody>{run_rows}</tbody>
        </table>
      </div>
      <div class="stack">
        <div class="panel">
          <h2>Diagnoses</h2>
          <ul>{diagnosis_items}</ul>
        </div>
        <div class="panel">
          <h2>Actions</h2>
          <ul>{action_items}</ul>
        </div>
      </div>
    </section>
    <section class="panel">
      <h2>Experiment Memory</h2>
      <ul>{experiment_items}</ul>
    </section>
    <section class="cols">
      <div class="panel">
        <h2>Evidence</h2>
        <ul>{evidence_items}</ul>
      </div>
      <div class="panel">
        <h2>Citations</h2>
        <ul>{citation_items}</ul>
      </div>
    </section>
    <section class="panel">
      <h2>Claim Source Audit Chain</h2>
      <ul>{audit_items}</ul>
    </section>
    <section class="cols">
      <div class="panel">
        <h2>Content Tasks</h2>
        <ul>{content_items}</ul>
      </div>
      <div class="panel">
        <h2>AI Native Surface</h2>
        <ul>{surface_items}</ul>
      </div>
    </section>
    <div class="footer">Single-file static artifact. Embedded dataset schema: {html.escape(str(dataset.get("schema_version", "unknown")))}</div>
  </main>
  <script id="geo-dashboard-data" type="application/json">{data_json}</script>
</body>
</html>
"""


def write_dashboard_html(dataset: Mapping[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(generate_dashboard_html(dataset), encoding="utf-8")
    return target


def _metric_cards(metrics: Mapping[str, Any]) -> str:
    rank = metrics.get("absolute_rank") if isinstance(metrics.get("absolute_rank"), Mapping) else {}
    rows = [
        ("Recommendation Share", _format_percent(metrics.get("recommendation_share")), _bar(metrics.get("recommendation_share"))),
        ("Average Rank", _format_number(rank.get("average_rank")), _inverse_rank_bar(rank.get("average_rank"))),
        ("Missing Rate", _format_percent(rank.get("missing_rate")), _bar(rank.get("missing_rate"))),
        ("Samples", _format_number(metrics.get("sample_count", 0)), "100%"),
    ]
    return "\n".join(
        f"""<article class="panel metric">
  <span>{html.escape(label)}</span>
  <strong>{html.escape(value)}</strong>
  <div class="bar" style="--value: {width};"><i></i></div>
</article>"""
        for label, value, width in rows
    )


def _run_rows(runs: list[Any]) -> str:
    if not runs:
        return '<tr><td colspan="5">No samples loaded.</td></tr>'
    rows = []
    for run in runs:
        data = dict(run)
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(data.get('provider', '')))}</td>"
            f"<td>{html.escape(str(data.get('query', '')))}</td>"
            f"<td><span class=\"pill\">{html.escape(str(data.get('sampling_mode', '')))}</span></td>"
            f"<td>{html.escape(str(data.get('region', '')))}</td>"
            f"<td>{len(data.get('answers', []))}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _list_items(items: list[Any], renderer, empty: str) -> str:
    if not items:
        return f"<li>{html.escape(empty)}</li>"
    return "\n".join(f"<li>{html.escape(renderer(dict(item)))}</li>" for item in items)


def _diagnosis_text(item: Mapping[str, Any]) -> str:
    return f"{item.get('failure_type', 'diagnosis')}: {item.get('message', '')}"


def _action_text(item: Mapping[str, Any]) -> str:
    return f"{item.get('action_type') or item.get('action_id', 'action')} -> {item.get('target_metric', 'metric')}"


def _experiment_text(item: Mapping[str, Any]) -> str:
    return f"{item.get('experiment_id', 'experiment')}: {item.get('attribution_level', 'unknown')}"


def _evidence_text(item: Mapping[str, Any]) -> str:
    types = ",".join(item.get("evidence_types", []))
    return f"{item.get('evidence_id', 'evidence')} types={types} confidence={_format_percent(item.get('confidence'))}"


def _citation_text(item: Mapping[str, Any]) -> str:
    return f"{item.get('url') or 'implicit source'} owner={item.get('source_owner', 'unknown')}"


def _content_text(item: Mapping[str, Any]) -> str:
    return f"{item.get('title', 'content task')} readiness={_format_percent(item.get('citation_readiness_score'))}"


def _surface_text(item: Mapping[str, Any]) -> str:
    return f"{item.get('path', 'asset')} {item.get('media_type', '')}"


def _audit_items(
    claims: list[Any],
    matches: list[Any],
    sources: list[Any],
    citations: list[Any],
) -> str:
    if not claims and not matches and not sources:
        return "<li>No claim-source audit chain yet.</li>"

    source_by_id = {
        str(source.get("source_id")): source
        for source in (dict(item) for item in sources if isinstance(item, Mapping))
        if source.get("source_id")
    }
    source_by_id.update(
        {
            str(citation.get("citation_id")): {
                "url": citation.get("url") or "implicit source",
                "title": citation.get("title", ""),
            }
            for citation in (dict(item) for item in citations if isinstance(item, Mapping))
            if citation.get("citation_id")
        }
    )
    matches_by_claim: dict[str, list[dict[str, Any]]] = {}
    for item in matches:
        if isinstance(item, Mapping):
            match = dict(item)
            matches_by_claim.setdefault(str(match.get("claim_id", "")), []).append(match)

    rows = [
        f"Claims {len(claims)} · Sources {len(sources)} · Matches {len(matches)}"
    ]
    for item in claims[:20]:
        if not isinstance(item, Mapping):
            continue
        claim = dict(item)
        claim_id = str(claim.get("claim_id", "claim"))
        text = _compact_text(str(claim.get("text", "")), 110)
        linked = matches_by_claim.get(claim_id, [])
        if not linked:
            rows.append(f"{claim_id}: {text}; no linked source match")
            continue
        for match in linked[:5]:
            source = source_by_id.get(str(match.get("source_id")), {})
            source_label = source.get("url") or match.get("source_id") or "unknown source"
            rows.append(
                f"{claim_id}: {text}; source={source_label}; confidence={_format_percent(match.get('confidence'))}"
            )
    if len(claims) > 20:
        rows.append(f"{len(claims) - 20} additional claim(s) in embedded JSON.")
    return "\n".join(f"<li>{html.escape(row)}</li>" for row in rows)


def _safe_json(dataset: Mapping[str, Any]) -> str:
    return html.escape(json.dumps(dataset, ensure_ascii=False, sort_keys=True).replace("</", "<\\/"))


def _bar(value: Any) -> str:
    try:
        return f"{max(0.0, min(100.0, float(value) * 100)):.1f}%"
    except (TypeError, ValueError):
        return "0%"


def _inverse_rank_bar(value: Any) -> str:
    try:
        rank = float(value)
    except (TypeError, ValueError):
        return "0%"
    return f"{max(0.0, min(100.0, (11.0 - rank) / 10.0 * 100.0)):.1f}%"


def _format_percent(value: Any) -> str:
    if value is None:
        return "-"
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return str(value)


def _format_number(value: Any) -> str:
    if value is None:
        return "-"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.2f}"


def _compact_text(value: str, limit: int) -> str:
    text = " ".join(value.split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)].rstrip() + "..."
