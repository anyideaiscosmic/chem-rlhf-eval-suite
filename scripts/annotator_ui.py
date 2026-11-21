#!/usr/bin/env python3
"""
Zero-dependency local browser UI for annotating chem-rlhf-eval-suite.
Runs live RUBRIC v1.0 validation via scripts/validate_dataset.py before saving.
"""

import json
import sys
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
PROMPTS_FILE = ROOT_DIR / "data" / "prompts_raw.jsonl"
PREFS_FILE = ROOT_DIR / "data" / "chem_preferences.jsonl"

sys.path.insert(0, str(SCRIPT_DIR))
from validate_dataset import VALID_FAILURE_MODES, validate_record  # noqa: E402


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def save_jsonl(path: Path, rows: list[dict]) -> None:
    content = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    path.write_text(content, encoding="utf-8")


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Chem-RLHF Local Annotator (RUBRIC v1.0)</title>
<style>
  :root { --bg: #0f172a; --card: #1e293b; --border: #334155; --text: #e2e8f0; --muted: #94a3b8; --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444; }
  * { box-sizing: border-box; font-family: system-ui, -apple-system, Segoe UI, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--text); padding: 20px; max-width: 1280px; margin-inline: auto; }
  h1 { margin: 0 0 6px; font-size: 1.4rem; }
  .top-bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; background: var(--card); border: 1px solid var(--border); padding: 14px 18px; border-radius: 10px; margin-bottom: 16px; }
  .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; background: #0ea5e922; color: var(--accent); border: 1px solid #0ea5e955; }
  .badge.done { background: #22c55e22; color: var(--ok); border-color: #22c55e55; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }
  label { display: block; font-size: 0.85rem; color: var(--muted); margin-bottom: 5px; font-weight: 600; }
  select, input[type="text"], input[type="number"], textarea {
    width: 100%; background: #0f172a; color: var(--text); border: 1px solid var(--border);
    border-radius: 7px; padding: 9px 11px; font-size: 0.92rem;
  }
  textarea { min-height: 160px; resize: vertical; line-height: 1.45; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  @media (max-width: 900px) { .grid-2, .grid-4 { grid-template-columns: 1fr; } }
  .prompt-box { background: #0b1220; border: 1px solid var(--border); padding: 12px; border-radius: 8px; white-space: pre-wrap; line-height: 1.5; margin-top: 8px; }
  .btn { cursor: pointer; border: none; border-radius: 7px; padding: 9px 14px; font-weight: 600; font-size: 0.88rem; }
  .btn-primary { background: var(--accent); color: #0f172a; }
  .btn-secondary { background: #334155; color: var(--text); }
  .btn-warn { background: #f59e0b33; color: var(--warn); border: 1px solid #f59e0b66; }
  .row-actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 10px; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }
  .chip { display: flex; align-items: center; gap: 6px; background: #0f172a; border: 1px solid var(--border); padding: 6px 10px; border-radius: 7px; font-size: 0.82rem; cursor: pointer; }
  .chip input { width: auto; margin: 0; }
  .status { padding: 12px 14px; border-radius: 8px; margin-top: 12px; font-size: 0.9rem; display: none; white-space: pre-wrap; }
  .status.ok { display: block; background: #22c55e22; border: 1px solid var(--ok); color: #bbf7d0; }
  .status.err { display: block; background: #ef444422; border: 1px solid var(--err); color: #fecaca; }
  .score-summary { font-size: 0.88rem; color: var(--muted); margin-top: 8px; }
</style>
</head>
<body>

<div class="top-bar">
  <div>
    <h1>chem-rlhf-eval-suite — Local Annotator</h1>
    <div style="font-size:0.85rem;color:var(--muted);">RUBRIC v1.0 · Live QA Gate Enforcement · Zero-Dependency JSONL Writer</div>
  </div>
  <div>
    <span id="progressBadge" class="badge">Loading...</span>
  </div>
</div>

<div class="card">
  <div class="grid-2">
    <div>
      <label for="taskSelect">Select Prompt (Task ID)</label>
      <select id="taskSelect"></select>
    </div>
    <div style="display:flex;align-items:flex-end;gap:10px;flex-wrap:wrap;">
      <button class="btn btn-secondary" type="button" onclick="copyPrompt()">Copy Prompt</button>
      <button class="btn btn-warn" type="button" onclick="swapSides()">Swap Chosen ↔ Rejected</button>
      <span id="metaBadge" class="badge"></span>
      <span id="doneBadge" class="badge done" style="display:none;">Annotated</span>
    </div>
  </div>
  <div id="promptText" class="prompt-box"></div>
</div>

<div class="grid-2">
  <div class="card">
    <h3 style="margin-top:0;color:var(--ok);">Chosen Response (Must score Scientific Accuracy ≥ 4)</h3>
    <label for="modelChosen">Model Name (or use "human_gold_rewrite")</label>
    <div style="display:flex;gap:8px;margin-bottom:10px;">
      <input id="modelChosen" type="text" placeholder="e.g. deepseek-v3 or human_gold_rewrite" />
      <button class="btn btn-secondary" type="button" style="white-space:nowrap;" onclick="document.getElementById('modelChosen').value='human_gold_rewrite'">Set Gold Rewrite</button>
    </div>
    <label for="chosenText">Chosen Output</label>
    <textarea id="chosenText" placeholder="Paste the stronger/verified response here..."></textarea>

    <div class="grid-4" style="margin-top:12px;">
      <div><label>Sci. Acc (1–5)</label><input id="c_sci" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
      <div><label>Logic (1–5)</label><input id="c_log" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
      <div><label>Stereo/IUPAC</label><input id="c_ste" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
      <div><label>Instr. Follow</label><input id="c_ins" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
    </div>
  </div>

  <div class="card">
    <h3 style="margin-top:0;color:var(--err);">Rejected Response</h3>
    <label for="modelRejected">Model Name</label>
    <input id="modelRejected" type="text" placeholder="e.g. llama-3.1-8b-instant" style="margin-bottom:10px;" />
    <label for="rejectedText">Rejected Output</label>
    <textarea id="rejectedText" placeholder="Paste the flawed model response here..."></textarea>

    <div class="grid-4" style="margin-top:12px;">
      <div><label>Sci. Acc (1–5)</label><input id="r_sci" type="number" min="1" max="5" value="2" oninput="updateSummary()" /></div>
      <div><label>Logic (1–5)</label><input id="r_log" type="number" min="1" max="5" value="3" oninput="updateSummary()" /></div>
      <div><label>Stereo/IUPAC</label><input id="r_ste" type="number" min="1" max="5" value="2" oninput="updateSummary()" /></div>
      <div><label>Instr. Follow</label><input id="r_ins" type="number" min="1" max="5" value="4" oninput="updateSummary()" /></div>
    </div>
  </div>
</div>

<div class="card">
  <label>Failure Modes Observed in Rejected Response (select ≥ 1)</label>
  <div id="failureChips" class="chips"></div>

  <div class="grid-2" style="margin-top:14px;">
    <div>
      <label for="confidence">Confidence Score (0.00 – 1.00; &lt; 0.85 auto-escalates)</label>
      <input id="confidence" type="number" step="0.01" min="0" max="1" value="0.95" oninput="syncEscalation()" />
    </div>
    <div>
      <label for="escalation">Escalation Status</label>
      <select id="escalation">
        <option value="passed">passed</option>
        <option value="escalated_for_qa">escalated_for_qa</option>
      </select>
    </div>
  </div>

  <div style="margin-top:14px;">
    <label for="justification">Human Chemistry Justification (concise audit note explaining the exact error)</label>
    <textarea id="justification" style="min-height:90px;" placeholder="Explain why Chosen beats Rejected and cite the specific chemical/math error..."></textarea>
  </div>

  <div id="scoreSummary" class="score-summary"></div>

  <div class="row-actions">
    <button class="btn btn-primary" type="button" onclick="saveRecord()">Validate & Save to chem_preferences.jsonl</button>
    <button class="btn btn-secondary" type="button" onclick="nextUnannotated()">Jump to Next Unannotated →</button>
  </div>
  <div id="statusBox" class="status"></div>
</div>

<script>
let STATE = { prompts: [], prefsById: {}, failureModes: [] };

async function loadState(preserveId = null) {
  const res = await fetch('/api/state');
  STATE = await res.json();
  renderFailureChips();
  renderTaskDropdown(preserveId);
  const doneCount = Object.keys(STATE.prefsById).length;
  document.getElementById('progressBadge').textContent = `${doneCount} / ${STATE.prompts.length} Annotated`;
}

function renderFailureChips() {
  const box = document.getElementById('failureChips');
  box.innerHTML = '';
  STATE.failureModes.forEach(tag => {
    const lbl = document.createElement('label');
    lbl.className = 'chip';
    lbl.innerHTML = `<input type="checkbox" name="fm" value="${tag}" /> <span>${tag}</span>`;
    box.appendChild(lbl);
  });
}

function renderTaskDropdown(preserveId) {
  const sel = document.getElementById('taskSelect');
  sel.innerHTML = '';
  STATE.prompts.forEach(p => {
    const opt = document.createElement('option');
    const isDone = Boolean(STATE.prefsById[p.task_id]);
    opt.value = p.task_id;
    opt.textContent = `${isDone ? '✓ ' : '○ '}${p.task_id} [${p.subdomain} · ${p.difficulty}]`;
    sel.appendChild(opt);
  });
  sel.onchange = () => loadTask(sel.value);
  if (preserveId && STATE.prompts.some(p => p.task_id === preserveId)) {
    sel.value = preserveId;
  }
  loadTask(sel.value);
}

function loadTask(taskId) {
  const p = STATE.prompts.find(x => x.task_id === taskId);
  if (!p) return;
  document.getElementById('promptText').textContent = p.prompt;
  document.getElementById('metaBadge').textContent = `${p.subdomain} | ${p.difficulty}`;
  const existing = STATE.prefsById[taskId];
  document.getElementById('doneBadge').style.display = existing ? 'inline-block' : 'none';
  document.getElementById('statusBox').className = 'status';

  document.getElementById('modelChosen').value = existing ? existing.model_chosen : '';
  document.getElementById('chosenText').value = existing ? existing.chosen : '';
  document.getElementById('modelRejected').value = existing ? existing.model_rejected : '';
  document.getElementById('rejectedText').value = existing ? existing.rejected : '';

  const cs = existing ? existing.rubric_scores : { scientific_accuracy: 5, stepwise_logic: 5, stereochem_iupac_precision: 5, instruction_following: 5 };
  const rs = existing ? existing.rejected_scores : { scientific_accuracy: 2, stepwise_logic: 3, stereochem_iupac_precision: 2, instruction_following: 4 };
  document.getElementById('c_sci').value = cs.scientific_accuracy;
  document.getElementById('c_log').value = cs.stepwise_logic;
  document.getElementById('c_ste').value = cs.stereochem_iupac_precision;
  document.getElementById('c_ins').value = cs.instruction_following;
  document.getElementById('r_sci').value = rs.scientific_accuracy;
  document.getElementById('r_log').value = rs.stepwise_logic;
  document.getElementById('r_ste').value = rs.stereochem_iupac_precision;
  document.getElementById('r_ins').value = rs.instruction_following;

  const fms = new Set(existing ? existing.failure_modes : []);
  document.querySelectorAll('input[name="fm"]').forEach(cb => { cb.checked = fms.has(cb.value); });

  document.getElementById('confidence').value = existing ? existing.confidence_score : 0.95;
  document.getElementById('escalation').value = existing ? existing.escalation_status : 'passed';
  document.getElementById('justification').value = existing ? existing.human_justification : '';
  updateSummary();
}

function syncEscalation() {
  const conf = parseFloat(document.getElementById('confidence').value);
  if (!isNaN(conf) && conf < 0.85) {
    document.getElementById('escalation').value = 'escalated_for_qa';
  }
}

function updateSummary() {
  const c = ['c_sci','c_log','c_ste','c_ins'].map(id => parseInt(document.getElementById(id).value || '0', 10));
  const r = ['r_sci','r_log','r_ste','r_ins'].map(id => parseInt(document.getElementById(id).value || '0', 10));
  const cSum = c.reduce((a,b) => a+b, 0);
  const rSum = r.reduce((a,b) => a+b, 0);
  const warn = c[0] < 4 ? ' | ⚠ Chosen sci_accuracy < 4 (use human_gold_rewrite!)' : '';
  document.getElementById('scoreSummary').textContent = `Score Preview — Chosen: ${cSum}/20 | Rejected: ${rSum}/20 | Margin: ${cSum - rSum}${warn}`;
}

function swapSides() {
  const pairs = [['modelChosen','modelRejected'], ['chosenText','rejectedText'], ['c_sci','r_sci'], ['c_log','r_log'], ['c_ste','r_ste'], ['c_ins','r_ins']];
  pairs.forEach(([a,b]) => {
    const elA = document.getElementById(a), elB = document.getElementById(b);
    [elA.value, elB.value] = [elB.value, elA.value];
  });
  updateSummary();
}

async function copyPrompt() {
  const text = document.getElementById('promptText').textContent;
  await navigator.clipboard.writeText(text);
  showStatus('Prompt copied to clipboard.', true);
}

function nextUnannotated() {
  const next = STATE.prompts.find(p => !STATE.prefsById[p.task_id]);
  if (!next) { showStatus('All Batch 1 prompts are annotated!', true); return; }
  document.getElementById('taskSelect').value = next.task_id;
  loadTask(next.task_id);
}

function showStatus(msg, ok) {
  const box = document.getElementById('statusBox');
  box.textContent = msg;
  box.className = 'status ' + (ok ? 'ok' : 'err');
}

async function saveRecord() {
  const taskId = document.getElementById('taskSelect').value;
  const p = STATE.prompts.find(x => x.task_id === taskId);
  const failureModes = Array.from(document.querySelectorAll('input[name="fm"]:checked')).map(cb => cb.value);

  const payload = {
    task_id: p.task_id,
    subdomain: p.subdomain,
    difficulty: p.difficulty,
    rubric_version: 'v1.0',
    prompt: p.prompt,
    chosen: document.getElementById('chosenText').value.trim(),
    rejected: document.getElementById('rejectedText').value.trim(),
    model_chosen: document.getElementById('modelChosen').value.trim(),
    model_rejected: document.getElementById('modelRejected').value.trim(),
    rubric_scores: {
      scientific_accuracy: parseInt(document.getElementById('c_sci').value, 10),
      stepwise_logic: parseInt(document.getElementById('c_log').value, 10),
      stereochem_iupac_precision: parseInt(document.getElementById('c_ste').value, 10),
      instruction_following: parseInt(document.getElementById('c_ins').value, 10),
    },
    rejected_scores: {
      scientific_accuracy: parseInt(document.getElementById('r_sci').value, 10),
      stepwise_logic: parseInt(document.getElementById('r_log').value, 10),
      stereochem_iupac_precision: parseInt(document.getElementById('r_ste').value, 10),
      instruction_following: parseInt(document.getElementById('r_ins').value, 10),
    },
    failure_modes: failureModes,
    confidence_score: parseFloat(document.getElementById('confidence').value),
    escalation_status: document.getElementById('escalation').value,
    human_justification: document.getElementById('justification').value.trim(),
  };

  const res = await fetch('/api/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    showStatus('Validation failed:\n- ' + data.errors.join('\n- '), false);
    return;
  }
  await loadState(taskId);
  showStatus(`[PASS] Saved ${taskId} to data/chem_preferences.jsonl (${data.total} total records).`, true);
}

loadState();
</script>
</body>
</html>
"""


class AnnotatorHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/":
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if self.path == "/api/state":
            prompts = load_jsonl(PROMPTS_FILE)
            prefs = load_jsonl(PREFS_FILE)
            prefs_by_id = {r["task_id"]: r for r in prefs}
            self._send_json(
                {
                    "prompts": prompts,
                    "prefsById": prefs_by_id,
                    "failureModes": sorted(VALID_FAILURE_MODES),
                }
            )
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path != "/api/save":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")
        try:
            record = json.loads(body)
        except json.JSONDecodeError as exc:
            self._send_json({"errors": [f"Invalid JSON: {exc}"]}, status=400)
            return

        errors = validate_record(record, line_num=1, seen_ids=set())
        if errors:
            self._send_json({"errors": errors}, status=400)
            return

        prefs = load_jsonl(PREFS_FILE)
        updated = False
        for i, row in enumerate(prefs):
            if row["task_id"] == record["task_id"]:
                prefs[i] = record
                updated = True
                break
        if not updated:
            prefs.append(record)

        save_jsonl(PREFS_FILE, prefs)
        self._send_json({"ok": True, "total": len(prefs)})

    def log_message(self, format: str, *args) -> None:
        return  # Keep terminal output clean


def main() -> None:
    host, port = "127.0.0.1", 8000
    server = HTTPServer((host, port), AnnotatorHandler)
    url = f"http://{host}:{port}"
    print(f"Chem-RLHF Local Annotator running at {url} (Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down annotator server.")
        server.server_close()


if __name__ == "__main__":
    main()