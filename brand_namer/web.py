"""Minimal FastAPI web interface for the naming pipeline."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .client import create_client
from .generator import run_pipeline
from .models import Brief
from .report import to_markdown

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>brand-namer</title>
<style>
  :root { color-scheme: light; }
  * { box-sizing: border-box; }
  body { margin: 0; background: #f5f4f0; color: #181816;
         font: 15px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
  main { max-width: 1080px; margin: 0 auto; padding: 44px 22px 90px; }
  h1 { font-size: 36px; letter-spacing: -0.03em; margin: 0 0 6px; }
  h2 { font-size: 20px; margin: 36px 0 12px; }
  .muted { color: #6c6a63; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .field { display: flex; flex-direction: column; gap: 5px; }
  .field.full { grid-column: 1 / -1; }
  label { font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; color: #6c6a63; }
  input, textarea, select { width: 100%; border: 1px solid #d8d5cc; border-radius: 8px;
         background: #fff; padding: 10px 12px; font: inherit; color: inherit; }
  textarea { min-height: 90px; resize: vertical; }
  button { border: 0; border-radius: 8px; background: #181816; color: #fff;
           padding: 12px 18px; font: inherit; font-weight: 600; cursor: pointer; }
  button.secondary { background: #e7e4dc; color: #181816; }
  button:disabled { opacity: 0.55; cursor: wait; }
  .actions { display: flex; gap: 10px; align-items: center; margin-top: 16px; flex-wrap: wrap; }
  .panel { background: #fff; border: 1px solid #ddd9d0; border-radius: 10px; padding: 18px; margin-top: 12px; }
  .kpis { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 12px; }
  .kpi { background: #fff; border: 1px solid #ddd9d0; border-radius: 10px; padding: 12px 16px; min-width: 150px; }
  .kpi b { display: block; font-size: 26px; letter-spacing: -0.02em; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 8px 9px; border-bottom: 1px solid #eeece5; vertical-align: top; }
  thead th { color: #6c6a63; font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; }
  .name { font-weight: 650; }
  .bar { height: 7px; background: #ece9e1; border-radius: 99px; overflow: hidden; min-width: 70px; }
  .bar span { display: block; height: 100%; background: #4f46e5; }
  .territory { border-top: 1px solid #eeece5; padding: 12px 0; }
  .territory:first-child { border-top: 0; }
  .tag { display: inline-block; font-size: 11px; padding: 2px 7px; border-radius: 99px;
         background: #f0eee8; color: #55524b; text-transform: uppercase; letter-spacing: 0.04em; }
  .error { background: #fbeceb; border: 1px solid #efc4c0; color: #8a2a20;
           padding: 10px 12px; border-radius: 8px; margin-top: 12px; }
  .hidden { display: none; }
  .downloads { display: flex; gap: 10px; margin-top: 10px; }
  @media (max-width: 720px) { .grid { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<main>
  <h1>brand-namer</h1>
  <p class="muted">Brief in. Four naming territories out. Scores and DNS signals are
  research aids, not trademark clearance.</p>

  <form id="brief-form" class="panel">
    <div class="grid">
      <div class="field full">
        <label for="industry">Industry</label>
        <input id="industry" name="industry" value="B2B analytics software" required>
      </div>
      <div class="field full">
        <label for="positioning">Positioning</label>
        <textarea id="positioning" name="positioning" required>The calm, evidence-first analytics partner for operations teams that are tired of dashboard theatre.</textarea>
      </div>
      <div class="field">
        <label for="archetype">Brand archetype</label>
        <select id="archetype" name="archetype">
          <option>Sage</option><option>Explorer</option><option>Creator</option>
          <option>Hero</option><option>Everyman</option><option>Ruler</option>
          <option>Outlaw</option><option>Magician</option><option>Lover</option>
          <option>Caregiver</option><option>Jester</option><option>Innocent</option>
        </select>
      </div>
      <div class="field">
        <label for="count">Names per territory</label>
        <input id="count" name="count" type="number" min="2" max="20" value="8">
      </div>
      <div class="field">
        <label for="markets">Markets (comma separated)</label>
        <input id="markets" name="markets" value="United States, United Kingdom">
      </div>
      <div class="field">
        <label for="languages">Languages (comma separated)</label>
        <input id="languages" name="languages" value="English">
      </div>
      <div class="field">
        <label for="length_min">Minimum letters</label>
        <input id="length_min" name="length_min" type="number" min="2" max="20" value="5">
      </div>
      <div class="field">
        <label for="length_max">Maximum letters</label>
        <input id="length_max" name="length_max" type="number" min="3" max="24" value="12">
      </div>
      <div class="field full">
        <label for="stop_words">Stop words (comma separated)</label>
        <input id="stop_words" name="stop_words" value="cloud, data, ai, ly">
      </div>
      <div class="field full">
        <label for="notes">Additional notes</label>
        <input id="notes" name="notes" value="Avoid abstract corporate language. Must read well in a spoken introduction.">
      </div>
      <div class="field full">
        <label><input id="domains" type="checkbox" checked style="width:auto"> Check .com / .ai / .io DNS records</label>
      </div>
    </div>
    <div class="actions">
      <button id="submit" type="submit">Generate shortlist</button>
      <span id="status" class="muted">Offline demo runs without an API key.</span>
    </div>
    <div id="error" class="error hidden"></div>
  </form>

  <section id="results" class="hidden">
    <div class="kpis" id="kpis"></div>
    <div class="actions">
      <button class="secondary" id="download-md" type="button">Download Markdown</button>
      <button class="secondary" id="download-json" type="button">Download JSON</button>
    </div>
    <h2>Shortlist</h2>
    <div class="panel"><table>
      <thead><tr><th>#</th><th>Name</th><th>Territory</th><th>Overall</th>
      <th>Pron.</th><th>Mem.</th><th>Rel.</th><th>Dist.</th><th>Safety</th></tr></thead>
      <tbody id="shortlist"></tbody>
    </table></div>

    <h2>By territory</h2>
    <div class="panel" id="territories"></div>

    <h2>Domain signals</h2>
    <div class="panel" id="domains-panel"></div>
  </section>
</main>
<script>
const form = document.querySelector("#brief-form");
const submit = document.querySelector("#submit");
const statusEl = document.querySelector("#status");
const errorEl = document.querySelector("#error");
const results = document.querySelector("#results");
let lastMarkdown = "";
let lastJson = "";

const esc = (value) => {
  const div = document.createElement("div");
  div.textContent = String(value ?? "");
  return div.innerHTML;
};
const splitList = (value) => String(value || "").split(",").map((item) => item.trim()).filter(Boolean);
const territoryLabel = (value) => ({metaphorical: "Metaphorical", compound: "Compound",
  neologism: "Neologism", descriptive: "Descriptive"}[value] || value);
const statusLabel = (value) => ({
  resolves: "DNS resolves - likely in use",
  no_record: "No DNS record - verify at registrar",
  timeout: "Lookup timed out",
  unknown: "Lookup error"
}[value] || value);

function download(filename, content, type) {
  const blob = new Blob([content], {type});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorEl.classList.add("hidden");
  results.classList.add("hidden");
  submit.disabled = true;
  statusEl.textContent = "Generating and scoring...";
  const data = new FormData(form);
  const payload = {
    industry: data.get("industry"),
    positioning: data.get("positioning"),
    archetype: data.get("archetype"),
    markets: splitList(data.get("markets")),
    languages: splitList(data.get("languages")),
    length_min: Number(data.get("length_min")),
    length_max: Number(data.get("length_max")),
    stop_words: splitList(data.get("stop_words")),
    count_per_territory: Number(data.get("count")),
    notes: data.get("notes")
  };
  const domains = document.querySelector("#domains").checked;
  try {
    const response = await fetch(`/api/generate?check_domains=${domains}`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload)
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || "Generation failed");
    render(body.result);
    lastMarkdown = body.markdown;
    lastJson = JSON.stringify(body.result, null, 2);
    statusEl.textContent = "Done. Review the caveats before using a name.";
    results.classList.remove("hidden");
  } catch (error) {
    errorEl.textContent = error.message;
    errorEl.classList.remove("hidden");
    statusEl.textContent = "Nothing generated.";
  } finally {
    submit.disabled = false;
  }
});

function render(result) {
  document.querySelector("#kpis").innerHTML = `
    <div class="kpi"><b>${result.scored.length}</b><span class="muted">scored names</span></div>
    <div class="kpi"><b>${result.candidates.length}</b><span class="muted">candidates</span></div>
    <div class="kpi"><b>${result.scored[0] ? result.scored[0].score.overall.toFixed(2) : "-"}</b><span class="muted">top score</span></div>`;

  document.querySelector("#shortlist").innerHTML = result.scored.slice(0, 16).map((item, index) => `
    <tr>
      <td>${index + 1}</td>
      <td class="name">${esc(item.name)}</td>
      <td>${esc(territoryLabel(item.territory))}</td>
      <td><div class="bar"><span style="width:${item.score.overall * 10}%"></span></div>
          ${item.score.overall.toFixed(2)}</td>
      <td>${item.score.pronounceability}</td><td>${item.score.memorability}</td>
      <td>${item.score.relevance}</td><td>${item.score.distinctiveness}</td>
      <td>${item.score.linguistic_safety}</td>
    </tr>`).join("");

  const groups = {};
  result.scored.forEach((item) => (groups[item.territory] ||= []).push(item));
  document.querySelector("#territories").innerHTML = Object.entries(groups).map(([key, items]) => `
    <div class="territory">
      <span class="tag">${esc(territoryLabel(key))}</span>
      ${items.map((item) => `<p><b>${esc(item.name)}</b> - ${esc(item.rationale)}</p>`).join("")}
    </div>`).join("");

  const availability = result.availability || {};
  const names = Object.keys(availability);
  document.querySelector("#domains-panel").innerHTML = names.length ? `
    <table><thead><tr><th>Name</th><th>.com</th><th>.ai</th><th>.io</th></tr></thead>
    <tbody>${names.map((name) => `<tr><td class="name">${esc(name)}</td>
      ${["com", "ai", "io"].map((tld) => `<td>${esc(statusLabel(availability[name][tld]))}</td>`).join("")}
    </tr>`).join("")}</tbody></table>
    <p class="muted">DNS is a signal, not a purchase check. Verify with a registrar and trademark counsel.</p>` :
    '<p class="muted">Domain checks were disabled for this run.</p>';
}

document.querySelector("#download-md").addEventListener("click", () => download("naming-report.md", lastMarkdown, "text/markdown"));
document.querySelector("#download-json").addEventListener("click", () => download("naming-report.json", lastJson, "application/json"));
</script>
</body>
</html>
"""


def create_app(offline: bool = False) -> FastAPI:
    app = FastAPI(
        title="brand-namer",
        description="Brief-driven naming with an OpenAI-compatible model.",
        version="0.1.0",
    )
    app.state.client = create_client(offline=offline)

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return INDEX_HTML

    @app.get("/api/health")
    async def health() -> dict[str, object]:
        return {"status": "ok", "offline": offline}

    @app.post("/api/generate")
    async def generate(brief: Brief, check_domains: bool = True):
        try:
            result = await run_pipeline(
                brief, app.state.client, check_domains=check_domains
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error))
        except Exception as error:
            raise HTTPException(status_code=502, detail=str(error))
        return {"result": result.model_dump(), "markdown": to_markdown(result)}

    return app
