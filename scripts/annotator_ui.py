#!/usr/bin/env python3
"""
Zero-dependency local browser UI for annotating chem-rlhf-eval-suite.
Features Blind A/B scoring mode, auto-loaded API candidates + thinking traces,
and live RUBRIC v1.0/v1.1 validation via scripts/validate_dataset.py.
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
CANDIDATES_FILE = ROOT_DIR / "data" / "candidates_raw.jsonl"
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
<title>Chem-RLHF Local Annotator (RUBRIC v1.1 · Blind A/B)</title>
<style>
  :root { --bg: #0f172a; --card: #1e293b; --border: #334155; --text: #e2e8f0; --muted: #94a3b8; --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444; }
  * { box-sizing: border-box; font-family: system-ui, -apple-system, Segoe UI, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--text); padding: 20px; max-width: 1280px; margin-inline: auto; }
  h1 { margin: 0 0 6px; font-size: 1.4rem; }
  .top-bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; background: var(--card); border: 1px solid var(--border); padding: 14px 18px; border-radius: 10px; margin-bottom: 16px; }
  .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; background: #0ea5e922; color: var(--accent); border: 1px solid #0ea5e955; }
  .badge.done { background: #22c55e22; color: var(--ok); border-color: #22c55e55; }
  .badge.fetched { background: #a855f722; color: #c084fc; border-color: #a855f755; }
  .badge.blind { background: #f59e0b22; color: var(--warn); border-color: #f59e0b66; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }
  label { display: block; font-size: 0.85rem; color: var(--muted); margin-bottom: 5px; font-weight: 600; }
  select, input[type="text"], input[type="number"], textarea {
    width: 100%; background: #0f172a; color: var(--text); border: 1px solid var(--border);
    border-radius: 7px; padding: 9px 11px; font-size: 0.92rem;
  }
  textarea { min-height: 190px; resize: vertical; line-height: 1.45; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  @media (max-width: 900px) { .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; } }
  .prompt-box { background: #0b1220; border: 1px solid var(--border); padding: 12px; border-radius: 8px; white-space: pre-wrap; line-height: 1.5; margin-top: 8px; }
  .btn { cursor: pointer; border: none; border-radius: 7px; padding: 9px 14px; font-weight: 600; font-size: 0.88rem; }
  .btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .btn-primary { background: var(--accent); color: #0f172a; }
  .btn-secondary { background: #334155; color: var(--text); }
  .btn-warn { background: #f59e0b33; color: var(--warn); border: 1px solid #f59e0b66; }
  .btn-purple { background: #a855f733; color: #d8b4fe; border: 1px solid #a855f766; }
  .row-actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 10px; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }
  .chip { display: flex; align-items: center; gap: 6px; background: #0f172a; border: 1px solid var(--border); padding: 6px 10px; border-radius: 7px; font-size: 0.82rem; cursor: pointer; }
  .chip input { width: auto; margin: 0; }
  .status { padding: 12px 14px; border-radius: 8px; margin-top: 12px; font-size: 0.9rem; display: none; white-space: pre-wrap; }
  .status.ok { display: block; background: #22c55e22; border: 1px solid var(--ok); color: #bbf7d0; }
  .status.err { display: block; background: #ef444422; border: 1px solid var(--err); color: #fecaca; }
  .status.info { display: block; background: #0ea5e922; border: 1px solid var(--accent); color: #bae6fd; }
  .score-summary { font-size: 0.88rem; color: var(--muted); margin-top: 8px; }
  details { background: #0b1220; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin-top: 12px; }
  summary { cursor: pointer; font-weight: 600; font-size: 0.88rem; color: #c084fc; }
  .trace-pre { white-space: pre-wrap; font-family: ui-monospace, Consolas, monospace; font-size: 0.8rem; color: #cbd5e1; max-height: 220px; overflow-y: auto; background: #0f172a; padding: 10px; border-radius: 6px; border: 1px solid var(--border); margin: 6px 0 0; }
</style>
</head>
<body>

<div class="top-bar">
  <div>
    <h1>chem-rlhf-eval-suite — Local Annotator</h1>
    <div style="font-size:0.85rem;color:var(--muted);">RUBRIC v1.1 · Blind A/B Mode · API Candidates &amp; Thinking Traces · Live QA Gates</div>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
    <label class="chip" style="margin:0;border-color:#f59e0b66;">
      <input id="blindToggle" type="checkbox" onchange="toggleBlindMode()" />
      <span style="color:var(--warn);font-weight:600;">Blind A/B Mode</span>
    </label>
    <span id="fetchedCountBadge" class="badge fetched">Loading...</span>
    <span id="progressBadge" class="badge">Loading...</span>
  </div>
</div>

<div class="card">
  <div class="grid-2">
    <div>
      <label for="taskSelect">Select Prompt (Task ID)</label>
      <select id="taskSelect"></select>
    </div>
    <div style="display:flex;align-items:flex-end;gap:8px;flex-wrap:wrap;">
      <button class="btn btn-secondary" type="button" onclick="copyPrompt()">Copy Prompt</button>
      <button id="reloadCandBtn" class="btn btn-purple" type="button" onclick="applyFetchedCandidates(true)">Reload Fetched Pair</button>
      <button id="revealBtn" class="btn btn-warn" type="button" style="display:none;" onclick="revealBlind()">Reveal &amp; Auto-Assign Winner</button>
      <button id="swapBtn" class="btn btn-warn" type="button" onclick="swapSides()">Swap Chosen ↔ Rejected</button>
      <span id="metaBadge" class="badge"></span>
      <span id="doneBadge" class="badge done" style="display:none;">Annotated</span>
    </div>
  </div>
  <div id="promptText" class="prompt-box"></div>

  <details id="tracePanel" style="display:none;">
    <summary id="traceSummary">View Fetched Model Thinking Traces &amp; Metadata</summary>
    <div class="grid-2" style="margin-top:10px;">
      <div>
        <div id="traceLabelLeft" style="font-size:0.82rem;color:var(--ok);font-weight:600;"></div>
        <pre id="traceBodyLeft" class="trace-pre"></pre>
      </div>
      <div>
        <div id="traceLabelRight" style="font-size:0.82rem;color:var(--warn);font-weight:600;"></div>
        <pre id="traceBodyRight" class="trace-pre"></pre>
      </div>
    </div>
  </details>
</div>

<div class="grid-2">
  <div class="card">
    <h3 id="leftHeader" style="margin-top:0;color:var(--ok);">Chosen Response (Must score Scientific Accuracy ≥ 4)</h3>
    <label for="modelChosen">Model Name (or use "human_gold_rewrite")</label>
    <div style="display:flex;gap:8px;margin-bottom:10px;">
      <input id="modelChosen" type="text" placeholder="e.g. gemini-3.8-flash (thinking=high) or human_gold_rewrite" />
      <button class="btn btn-secondary" type="button" style="white-space:nowrap;" onclick="setGoldRewrite()">Set Gold Rewrite</button>
    </div>
    <label for="chosenText">Response Output</label>
    <textarea id="chosenText" placeholder="Auto-populated from candidates_raw.jsonl, or paste from AI Studio Compare Mode..."></textarea>

    <div class="grid-4" style="margin-top:12px;">
      <div><label>Sci. Acc (1–5)</label><input id="c_sci" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
      <div><label>Logic (1–5)</label><input id="c_log" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
      <div><label>Stereo/IUPAC</label><input id="c_ste" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
      <div><label>Instr. Follow</label><input id="c_ins" type="number" min="1" max="5" value="5" oninput="updateSummary()" /></div>
    </div>
  </div>

  <div class="card">
    <h3 id="rightHeader" style="margin-top:0;color:var(--err);">Rejected Response</h3>
    <label for="modelRejected">Model Name</label>
    <input id="modelRejected" type="text" placeholder="e.g. gemini-3.5-flash-lite (thinking=minimal)" style="margin-bottom:10px;" />
    <label for="rejectedText">Response Output</label>
    <textarea id="rejectedText" placeholder="Auto-populated from candidates_raw.jsonl, or paste from AI Studio Compare Mode..."></textarea>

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

  <div class="grid-3" style="margin-top:14px;">
    <div>
      <label for="rubricVersion">Rubric Version</label>
      <select id="rubricVersion">
        <option value="v1.1">v1.1</option>
        <option value="v1.0">v1.0</option>
      </select>
    </div>
    <div>
      <label for="negativeSource">Negative Source</label>
      <select id="negativeSource">
        <option value="model_output">model_output</option>
        <option value="synthetic_hard_negative">synthetic_hard_negative</option>
      </select>
    </div>
    <div>
      <label for="escalation">Escalation Status</label>
      <select id="escalation">
        <option value="passed">passed</option>
        <option value="escalated_for_qa">escalated_for_qa</option>
      </select>
    </div>
  </div>

  <div style="margin-top:12px;">
    <label for="confidence">Confidence Score (0.00 – 1.00; &lt; 0.85 auto-escalates)</label>
    <input id="confidence" type="number" step="0.01" min="0" max="1" value="0.95" oninput="syncEscalation()" />
  </div>

  <div style="margin-top:14px;">
    <label for="justification">Human Chemistry Justification (concise audit note explaining the exact error)</label>
    <textarea id="justification" style="min-height:95px;" placeholder="Explain why Chosen beats Rejected and cite the specific chemical/math error..."></textarea>
  </div>

  <div id="scoreSummary" class="score-summary"></div>

  <div class="row-actions">
    <button class="btn btn-primary" type="button" onclick="saveRecord()">Validate &amp; Save to chem_preferences.jsonl</button>
    <button class="btn btn-secondary" type="button" onclick="nextUnannotated()">Jump to Next Unannotated →</button>
  </div>
  <div id="statusBox" class="status"></div>
</div>

<script>
let STATE = { prompts: [], prefsById: {}, candidatesById: {}, failureModes: [] };
let BLIND = { active: false, revealed: true, leftModel: '', rightModel: '' };

async function loadState(preserveId = null) {
  const res = await fetch('/api/state');
  STATE = await res.json();
  renderFailureChips();
  renderTaskDropdown(preserveId);
  const doneCount = Object.keys(STATE.prefsById).length;
  const fetchedCount = Object.keys(STATE.candidatesById).length;
  document.getElementById('progressBadge').textContent = `${doneCount} / ${STATE.prompts.length} Annotated`;
  document.getElementById('fetchedCountBadge').textContent = `${fetchedCount} / ${STATE.prompts.length} API Pairs Ready`;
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
    const hasCand = Boolean(STATE.candidatesById[p.task_id]);
    const prefix = isDone ? '✓ ' : (hasCand ? '⚡ ' : '○ ');
    const tag = !isDone && hasCand ? ' · API ready' : (!isDone ? ' · web paste' : '');
    opt.value = p.task_id;
    opt.textContent = `${prefix}${p.task_id} [${p.subdomain} · ${p.difficulty}${tag}]`;
    sel.appendChild(opt);
  });
  sel.onchange = () => loadTask(sel.value);
  if (preserveId && STATE.prompts.some(p => p.task_id === preserveId)) {
    sel.value = preserveId;
  }
  loadTask(sel.value);
}

function setBlindChrome(masked) {
  const leftHdr = document.getElementById('leftHeader');
  const rightHdr = document.getElementById('rightHeader');
  const revealBtn = document.getElementById('revealBtn');
  const swapBtn = document.getElementById('swapBtn');
  const mLeft = document.getElementById('modelChosen');
  const mRight = document.getElementById('modelRejected');

  if (masked) {
    leftHdr.textContent = 'Candidate A (Blind Mode — Score Independently)';
    leftHdr.style.color = 'var(--accent)';
    rightHdr.textContent = 'Candidate B (Blind Mode — Score Independently)';
    rightHdr.style.color = 'var(--accent)';
    revealBtn.style.display = 'inline-block';
    swapBtn.style.display = 'none';
    mLeft.readOnly = true;
    mRight.readOnly = true;
    mLeft.value = 'Hidden (Candidate A)';
    mRight.value = 'Hidden (Candidate B)';
  } else {
    leftHdr.textContent = 'Chosen Response (Must score Scientific Accuracy ≥ 4)';
    leftHdr.style.color = 'var(--ok)';
    rightHdr.textContent = 'Rejected Response';
    rightHdr.style.color = 'var(--err)';
    revealBtn.style.display = 'none';
    swapBtn.style.display = 'inline-block';
    mLeft.readOnly = false;
    mRight.readOnly = false;
  }
}

function toggleBlindMode() {
  BLIND.active = document.getElementById('blindToggle').checked;
  loadTask(document.getElementById('taskSelect').value);
}

function renderTracePanel(leftCand, rightCand, masked) {
  const panel = document.getElementById('tracePanel');
  const btn = document.getElementById('reloadCandBtn');
  if (!leftCand || !rightCand) {
    panel.style.display = 'none';
    btn.disabled = true;
    return;
  }
  btn.disabled = false;
  panel.style.display = 'block';
  panel.open = false;

  document.getElementById('traceLabelLeft').textContent = masked
    ? `Candidate A Trace · ${leftCand.latency_sec ?? '?'}s`
    : `Left: ${leftCand.label} · ${leftCand.latency_sec ?? '?'}s · thinking tokens: ${leftCand.thinking_tokens ?? 'n/a'}`;
  document.getElementById('traceBodyLeft').textContent = leftCand.thought_summary || '(No thought summary returned)';

  document.getElementById('traceLabelRight').textContent = masked
    ? `Candidate B Trace · ${rightCand.latency_sec ?? '?'}s`
    : `Right: ${rightCand.label} · ${rightCand.latency_sec ?? '?'}s · thinking tokens: ${rightCand.thinking_tokens ?? 'n/a'}`;
  document.getElementById('traceBodyRight').textContent = rightCand.thought_summary || '(No thought summary returned)';
}

function applyFetchedCandidates(showNotice = false) {
  const taskId = document.getElementById('taskSelect').value;
  const cand = STATE.candidatesById[taskId];
  if (!cand || !cand.candidates || !cand.candidates.model_a || !cand.candidates.model_b) {
    showStatus('No fetched API pair in candidates_raw.jsonl for this task. Paste from AI Studio Compare Mode.', 'info');
    return;
  }
  const a = cand.candidates.model_a;
  const b = cand.candidates.model_b;

  if (BLIND.active) {
    const flip = Math.random() < 0.5;
    const leftC = flip ? a : b;
    const rightC = flip ? b : a;
    BLIND.revealed = false;
    BLIND.leftModel = leftC.label || leftC.model_id;
    BLIND.rightModel = rightC.label || rightC.model_id;
    document.getElementById('chosenText').value = leftC.response_text || '';
    document.getElementById('rejectedText').value = rightC.response_text || '';
    setBlindChrome(true);
    renderTracePanel(leftC, rightC, true);
    if (showNotice) {
      showStatus(`Blind A/B active for ${taskId}: models randomized and hidden. Score both panes, then click "Reveal & Auto-Assign Winner".`, 'info');
    }
  } else {
    BLIND.revealed = true;
    BLIND.leftModel = b.label || b.model_id;
    BLIND.rightModel = a.label || a.model_id;
    setBlindChrome(false);
    document.getElementById('modelChosen').value = BLIND.leftModel;
    document.getElementById('chosenText').value = b.response_text || '';
    document.getElementById('modelRejected').value = BLIND.rightModel;
    document.getElementById('rejectedText').value = a.response_text || '';
    renderTracePanel(b, a, false);
    if (showNotice) {
      showStatus(`Loaded fetched API pair for ${taskId}. Verify chemistry, then swap or use human_gold_rewrite if needed.`, 'info');
    }
  }
}

function revealBlind() {
  if (BLIND.revealed) return;
  BLIND.revealed = true;
  setBlindChrome(false);
  document.getElementById('modelChosen').value = BLIND.leftModel;
  document.getElementById('modelRejected').value = BLIND.rightModel;

  const c = ['c_sci','c_log','c_ste','c_ins'].map(id => parseInt(document.getElementById(id).value || '0', 10));
  const r = ['r_sci','r_log','r_ste','r_ins'].map(id => parseInt(document.getElementById(id).value || '0', 10));
  const cSum = c.reduce((x,y) => x+y, 0);
  const rSum = r.reduce((x,y) => x+y, 0);

  if (rSum > cSum || (rSum === cSum && r[0] > c[0])) {
    swapSides();
    showStatus('Models revealed! Candidate B scored higher and was auto-assigned to Chosen.', 'ok');
  } else {
    showStatus('Models revealed! Candidate A remains in Chosen.', 'ok');
  }
  updateSummary();
}

function setGoldRewrite() {
  if (!BLIND.revealed) revealBlind();
  document.getElementById('modelChosen').value = 'human_gold_rewrite';
}

function loadTask(taskId) {
  const p = STATE.prompts.find(x => x.task_id === taskId);
  if (!p) return;
  document.getElementById('promptText').textContent = p.prompt;
  document.getElementById('metaBadge').textContent = `${p.subdomain} | ${p.difficulty}`;
  const existing = STATE.prefsById[taskId];
  const cand = STATE.candidatesById[taskId];

  document.getElementById('doneBadge').style.display = existing ? 'inline-block' : 'none';
  document.getElementById('statusBox').className = 'status';

  if (existing) {
    BLIND.revealed = true;
    setBlindChrome(false);
    document.getElementById('modelChosen').value = existing.model_chosen;
    document.getElementById('chosenText').value = existing.chosen;
    document.getElementById('modelRejected').value = existing.model_rejected;
    document.getElementById('rejectedText').value = existing.rejected;
    renderTracePanel(cand?.candidates?.model_b, cand?.candidates?.model_a, false);
  } else if (cand && cand.candidates && cand.candidates.model_a && cand.candidates.model_b) {
    applyFetchedCandidates(true);
  } else {
    BLIND.revealed = true;
    setBlindChrome(false);
    renderTracePanel(null, null, false);
    document.getElementById('modelChosen').value = 'gemini-3.8-flash (thinking=high)';
    document.getElementById('chosenText').value = '';
    document.getElementById('modelRejected').value = 'gemini-3.5-flash-lite (thinking=minimal)';
    document.getElementById('rejectedText').value = '';
    showStatus('Not in candidates_raw.jsonl yet — paste from AI Studio Compare Mode.', 'info');
  }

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

  document.getElementById('rubricVersion').value = existing?.rubric_version || 'v1.1';
  document.getElementById('negativeSource').value = existing?.negative_source || 'model_output';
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
  const margin = cSum - rSum;
  let warn = '';
  if (BLIND.revealed && c[0] < 4) warn += ' | ⚠ Chosen sci_accuracy < 4 (use human_gold_rewrite!)';
  if (BLIND.revealed && margin < 2 && c[0] <= r[0]) warn += ' | ⚠ Margin < 2 (Zero-Margin Tie Protocol applies)';
  const labelL = BLIND.revealed ? 'Chosen' : 'Candidate A';
  const labelR = BLIND.revealed ? 'Rejected' : 'Candidate B';
  document.getElementById('scoreSummary').textContent = `Score Preview — ${labelL}: ${cSum}/20 | ${labelR}: ${rSum}/20 | Margin: ${margin}${warn}`;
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
  await navigator.clipboard.writeText(document.getElementById('promptText').textContent);
  showStatus('Prompt copied to clipboard.', 'ok');
}

function nextUnannotated() {
  const next = STATE.prompts.find(p => !STATE.prefsById[p.task_id]);
  if (!next) { showStatus('All prompts are annotated!', 'ok'); return; }
  document.getElementById('taskSelect').value = next.task_id;
  loadTask(next.task_id);
}

function showStatus(msg, level) {
  const box = document.getElementById('statusBox');
  box.textContent = msg;
  box.className = 'status ' + level;
}

async function saveRecord() {
  if (!BLIND.revealed) {
    revealBlind();
    showStatus('Revealed Blind A/B winners — double-check Failure Modes and Justification, then click Save again.', 'info');
    return;
  }
  const taskId = document.getElementById('taskSelect').value;
  const p = STATE.prompts.find(x => x.task_id === taskId);
  const failureModes = Array.from(document.querySelectorAll('input[name="fm"]:checked')).map(cb => cb.value);

  const payload = {
    task_id: p.task_id,
    subdomain: p.subdomain,
    difficulty: p.difficulty,
    rubric_version: document.getElementById('rubricVersion').value,
    prompt: p.prompt,
    chosen: document.getElementById('chosenText').value.trim(),
    rejected: document.getElementById('rejectedText').value.trim(),
    model_chosen: document.getElementById('modelChosen').value.trim(),
    model_rejected: document.getElementById('modelRejected').value.trim(),
    negative_source: document.getElementById('negativeSource').value,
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
    showStatus('Validation failed:\n- ' + data.errors.join('\n- '), 'err');
    return;
  }
  await loadState(taskId);
  showStatus(`[PASS] Saved ${taskId} to data/chem_preferences.jsonl (${data.total} total records).`, 'ok');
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
            candidates = load_jsonl(CANDIDATES_FILE)
            prefs_by_id = {r["task_id"]: r for r in prefs}
            candidates_by_id = {
                r["task_id"]: r
                for r in candidates
                if "model_a" in r.get("candidates", {}) and "model_b" in r.get("candidates", {})
            }
            self._send_json(
                {
                    "prompts": prompts,
                    "prefsById": prefs_by_id,
                    "candidatesById": candidates_by_id,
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
        return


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