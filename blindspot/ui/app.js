/* Blindspot / Data Journal — Integrated with Blindspot Backend */
const CASE_TITLES = {
  C1_RPM_BRANCH_106129_HNGX: ['C1', 'Accounting discrepancies across releases'],
  C2_CALLENDAR_SQUARE_160868: ['C2', 'Callendar Square recurring discrepancies'],
  C3_DALMELLINGTON_OUTREACH_2248433: ['C3', 'Dalmellington outreach discrepancies'],
  C4_PHANTOM_TRANSACTIONS_111025: ['C4', 'Phantom transactions & hardware swaps'],
  C5_REMMING_OUT_PC0052526: ['C5', 'Remming out & cheque discrepancy'],
  C6_NEG_CTRL_EPOSS_TIP_RECONCILIATION: ['C6', 'EPOSS/TIP reconciliation controls'],
  C7_NEG_CTRL_TPS_TC_PROCEDURE: ['C7', 'TPS reconciliation procedure'],
  C8_INSUFFICIENT_CORPUS_MARINE_DRIVE: ['C8', 'Marine Drive evidence coverage'],
};

let RECORDED = null;
let LIVE_DATA = null;
let ACTIVE_MODE = 'recorded'; // 'recorded' | 'live'
let selectedCase = 0;
let workspaceTab = 'narrative'; // 'narrative' | 'certificate' | 'adversarial'
let activeDocId = 'POL00001313';
let activeDocData = null;
let activeSpanIdx = 0;
let docSearchQuery = '';
let benchView = 'v2'; // 'v2' | 'v1' | 'heldout' | 'scaling'
let liveController = null;
let liveStatusMsg = '';

const app = document.querySelector('#app');

function esc(s) {
  return String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function activeDataset() {
  return ACTIVE_MODE === 'live' && LIVE_DATA ? LIVE_DATA : RECORDED;
}

function caseTitle(c, idx) {
  const mapped = CASE_TITLES[c.case_id];
  if (mapped) return { code: mapped[0], title: mapped[1] };
  return { code: `Case ${idx + 1}`, title: c.entity_and_software_version_scope || c.case_id };
}

function statusTagClass(st) {
  const s = String(st || '').toUpperCase();
  if (s === 'CONTRADICTED' || s === 'UNRESOLVED') return 'tag warn';
  if (s === 'SUPPORTED' || s === 'SATISFIED') return 'tag verified';
  if (s === 'UNKNOWN') return 'tag amber';
  return 'tag';
}

function updateModeChrome() {
  const badge = document.querySelector('#mode-badge');
  const foot = document.querySelector('#footer-mode');
  if (ACTIVE_MODE === 'live' && LIVE_DATA) {
    badge.textContent = 'Live Investigation';
    badge.classList.add('live');
    foot.textContent = `Live Savant investigation · ${LIVE_DATA.ingest_summary.accepted_count} imported records · ${LIVE_DATA.elapsed_s}s`;
  } else {
    badge.textContent = 'Recorded Horizon';
    badge.classList.remove('live');
    const cs = RECORDED ? RECORDED.corpus_summary : {};
    foot.textContent = `Recorded Horizon research corpus · ${cs.frozen_doc_count || 434} pre-2016 records · not legal adjudication`;
  }
}

const timeline = () => `
  <div class="timeline">
    <div class="event"><b>2008</b><div>Legacy Horizon (T80)</div><small>POL00001313 · Known software problem PC0153498</small></div>
    <div class="event"><b>2010</b><div>Horizon Online (HNG-X 01.00)</div><small>POL00028898 · Rollover defect KEL wrightm33145J</small></div>
    <div class="event"><b>Review</b><div>Evidence assessment</div><small>Individual financial causation remains unverified</small></div>
  </div>`;

const graphC1 = () => `
  <div class="graph">
    <svg viewBox="0 0 640 230" role="img" aria-label="Two independent incident records connected by similar accounting symptoms">
      <g fill="none" stroke="#477e9d" stroke-width="2">
        <path d="M175 83 C250 83 250 115 310 115M465 83 C390 83 390 115 330 115"/>
        <path d="M320 144V186" stroke-dasharray="5 5"/>
      </g>
      <g fill="#fff" stroke="#b5c9d4">
        <rect x="10" y="45" width="165" height="77" rx="5"/>
        <rect x="465" y="45" width="165" height="77" rx="5"/>
        <rect x="237" y="91" width="166" height="53" rx="5" fill="#f8efe6" stroke="#c94d16"/>
      </g>
      <g font-family="system-ui,sans-serif" font-size="12" text-anchor="middle" fill="#17283b">
        <text x="92" y="69">2008 · T80</text>
        <text x="92" y="90" font-weight="bold">POL00001313</text>
        <text x="547" y="69">2010 · HNG-X</text>
        <text x="547" y="90" font-weight="bold">POL00028898</text>
        <text x="320" y="113" font-weight="bold">Similar accounting</text>
        <text x="320" y="130">symptoms</text>
        <text x="320" y="207">Hypothesis only: same underlying code defect not established</text>
      </g>
    </svg>
  </div>`;

function overview() {
  const d = activeDataset();
  const cs = d.corpus_summary || d.ingest_summary || {};
  const u = d.run_usage || d.usage || {};
  const docCount = cs.frozen_doc_count || cs.accepted_count || 434;
  const inTok = u.input_tokens ? `${(u.input_tokens / 1e6).toFixed(2)}M` : `${((cs.total_o200k_tokens || 0) / 1e3).toFixed(1)}K`;
  return `
    <div class="eyebrow">${ACTIVE_MODE === 'live' ? 'Live Investigation' : 'Horizon investigation / Recorded research case'}</div>
    <div class="hero">
      <div>
        <h1>How the evidence connects across 2008 and 2010.</h1>
        <p>Investigate the relationships between contemporaneous operational records, accounting discrepancies and software defects. Examine what the evidence supports — and what remains unknown.</p>
        <div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:20px">
          <button class="primary" data-view="workspace">Explore the investigation →</button>
          <button class="outline" data-view="new">+ New live investigation</button>
        </div>
      </div>
      <aside class="stats">
        <div class="stat"><b>${docCount}</b><small>Operational records (screened pre-2016)</small></div>
        <div class="stat"><b>${inTok}</b><small>Provider-reported input tokens</small></div>
        <div class="stat"><b>${(d.certificates || []).length}</b><small>Investigated claims</small></div>
      </aside>
    </div>
    <div class="section"><h2>Investigation timeline</h2>${timeline()}</div>
    <div class="section">
      <h2>What the records don't establish</h2>
      <p>Two separate technical incidents document accounting-related defects across Legacy Horizon (2008) and Horizon Online (2010). Similar symptoms alone do not establish the same underlying code defect or individual financial causation.</p>
    </div>`;
}

function workspace() {
  const d = activeDataset();
  const certs = d.certificates || [];
  if (selectedCase >= certs.length) selectedCase = 0;
  const c = certs[selectedCase];
  if (!c) return `<p class="muted">No certificates available.</p>`;
  const meta = caseTitle(c, selectedCase);
  const gt = c.v2_ground_truth || {};
  const scd = c.stage_cd_review || null;
  const dims = (scd && scd.dimensions) || c.dimensions || gt.dimensions || {};
  const aud = c.v2_audit || {};
  const quotes = (scd && scd.quotations_audit && scd.quotations_audit.length)
    ? scd.quotations_audit
    : (aud.quotations_audit || c.quotations_audit || c.exact_source_quotations_and_locations || []);

  let centerBody = '';
  if (workspaceTab === 'narrative') {
    centerBody = `
      ${selectedCase === 0 && ACTIVE_MODE === 'recorded' ? graphC1() : ''}
      <h3>Supporting &amp; contradictory evidence</h3>
      <div class="record">
        <small>Supporting evidence (${(c.supporting_evidence || []).length})</small>
        <ul class="clean">${(c.supporting_evidence || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None recorded</li>'}</ul>
      </div>
      <div class="record">
        <small>Contradictory evidence (${(c.contradictory_evidence || []).length})</small>
        <ul class="clean">${(c.contradictory_evidence || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None recorded</li>'}</ul>
      </div>
      <div class="record">
        <small>Missing evidence (${(c.missing_evidence || []).length})</small>
        <ul class="clean">${(c.missing_evidence || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None recorded</li>'}</ul>
      </div>
      <h3>Source quotations (${quotes.filter(q => q.verified).length}/${quotes.length} verbatim verified)</h3>
      ${quotes.map(q => {
        const text = q.matched_text || q.quote || '';
        const off = q.offset_norm ?? -1;
        return `
          <div class="record">
            <small>${esc(q.doc_id)}${off >= 0 ? ` · offset ${off}` : ''}</small>
            <span class="${q.verified ? 'tag verified' : 'tag warn'}" style="margin-left:8px">${q.verified ? 'Verified verbatim span' : esc(q.kind || 'Unverified paraphrase')}</span>
            <p style="margin:8px 0">"${esc(text)}"</p>
            ${q.doc_id && q.kind !== 'invalid_doc_id' ? `<button class="outline" data-docid="${esc(q.doc_id)}" data-offset="${off}" data-len="${q.length || 0}">Inspect source →</button>` : ''}
          </div>`;
      }).join('')}
      ${selectedCase === 0 ? `<div class="notice">Similar accounting symptoms across releases are not proof of identical defect continuity, and PEAK attribution is not independent ledger causation.</div>` : ''}`;
  } else if (workspaceTab === 'certificate') {
    centerBody = `
      <h3>Seven epistemic dimensions (${scd ? 'Stage C/D Adjudicated' : 'Reference Schema'})</h3>
      <div class="dim-grid">
        ${Object.entries(dims).map(([k, v]) => `
          <div class="dim-box">
            <div class="dim-k">${esc(k.replace(/_/g, ' '))}</div>
            <span class="${statusTagClass(v)}">${esc(v)}</span>
          </div>`).join('')}
      </div>
      <h3>Alternative explanations</h3>
      <ul class="clean">${(c.alternative_explanations || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None listed</li>'}</ul>
      <div class="notice">Source verification proves textual presence in the frozen archive. It does not independently establish semantic entailment or legal causation.</div>`;
  } else {
    centerBody = scd ? `
      <h3>Stage C Adversarial Review &amp; Stage D Adjudication</h3>
      <div class="notice"><strong>Revised / Rejected Notes:</strong> ${esc(scd.revised_or_rejected_notes)}</div>
      <h3>Adversarial challenges</h3>
      <ul class="clean">${(scd.adversarial_challenges || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None</li>'}</ul>
    ` : `<p class="muted">No Stage C adversarial review record attached to this case.</p>`;
  }

  const predStatus = (scd && scd.derived_status) || c.derived_status || c.final_epistemic_status || 'UNKNOWN';
  const gtStatus = gt.derived_status || 'N/A';

  return `
    <div class="eyebrow">${ACTIVE_MODE === 'live' ? 'Live Investigation' : 'Horizon / Evidence narrative / Recorded'}</div>
    <div class="workspace">
      <aside class="rail">
        <small>INVESTIGATED CLAIMS</small>
        ${certs.map((item, i) => {
          const t = caseTitle(item, i);
          return `<button data-case="${i}" class="${i === selectedCase ? 'active' : ''}"><small>${esc(t.code)}</small><br>${esc(t.title)}</button>`;
        }).join('')}
      </aside>
      <article>
        <small>${esc(meta.code)} · ${esc(c.entity_and_software_version_scope)} · ${esc(c.relevant_time_interval)}</small>
        <h2 style="margin-top:6px">${esc(meta.title)}</h2>
        <p class="muted">${esc(c.claim_under_investigation)}</p>
        <div class="subtabs">
          <button class="${workspaceTab === 'narrative' ? 'active' : ''}" data-wtab="narrative">Narrative &amp; Evidence</button>
          <button class="${workspaceTab === 'certificate' ? 'active' : ''}" data-wtab="certificate">Epistemic Certificate (7D)</button>
          <button class="${workspaceTab === 'adversarial' ? 'active' : ''}" data-wtab="adversarial">Adversarial Review</button>
        </div>
        ${centerBody}
      </article>
      <aside class="inspector">
        <small>MODEL PREDICTION</small>
        <div style="margin:8px 0 12px"><span class="${statusTagClass(predStatus)}">${esc(predStatus)}</span></div>
        <p class="muted" style="font-size:13px">${scd ? 'Stage A + Stage B + Stage C/D adjudicated' : 'Stage A single-pass model output'}</p>
        ${ACTIVE_MODE === 'recorded' ? `<hr><small>REFERENCE GROUND TRUTH (V2)</small><div style="margin:8px 0"><span class="${statusTagClass(gtStatus)}">${esc(gtStatus)}</span></div><p class="muted" style="font-size:12.5px">Held-out benchmark annotation; not a live model verdict.</p>` : ''}
        <hr>
        <h3>Evidence integrity</h3>
        <p style="font-size:13px">Source verification and semantic interpretation are tracked separately.</p>
        <div class="notice" style="font-size:12.5px">Human review required for consequential causal conclusions (${esc(dims.individual_causation_established || 'UNKNOWN')} causation).</div>
        <button class="outline" style="width:100%" data-view="report">Open report →</button>
      </aside>
    </div>`;
}

function getCitedDocsForActiveDataset() {
  const d = activeDataset();
  const seen = new Map();
  for (const c of (d.certificates || [])) {
    const scd = c.stage_cd_review;
    const aud = c.v2_audit;
    const qs = (scd && scd.quotations_audit) || (aud && aud.quotations_audit) || c.quotations_audit || c.exact_source_quotations_and_locations || [];
    for (const q of qs) {
      if (!q.doc_id || q.kind === 'invalid_doc_id') continue;
      if (!seen.has(q.doc_id)) seen.set(q.doc_id, { id: q.doc_id, spans: [] });
      if (q.verified && q.offset_norm >= 0) seen.get(q.doc_id).spans.push(q);
    }
  }
  if (ACTIVE_MODE === 'recorded' && RECORDED.corpus_summary.documents_sample) {
    for (const doc of RECORDED.corpus_summary.documents_sample.slice(0, 20)) {
      if (!seen.has(doc.id)) seen.set(doc.id, { id: doc.id, spans: [], title: doc.title });
    }
  }
  return Array.from(seen.values());
}

async function ensureDocLoaded(docId, jumpOffset = -1, jumpLen = 0) {
  if (ACTIVE_MODE === 'live' && LIVE_DATA) {
    const found = (LIVE_DATA.ingest_summary.documents || []).find(x => x.id === docId);
    activeDocData = found ? { id: docId, meta: found, norm: found.text } : null;
    render('documents');
    return;
  }
  const resp = await fetch('/api/doc?id=' + encodeURIComponent(docId));
  if (resp.ok) {
    activeDocData = await resp.json();
    activeDocData._jumpOffset = jumpOffset;
    activeDocData._jumpLen = jumpLen;
    render('documents');
    const mk = document.querySelector('#source-sheet mark');
    if (mk) mk.scrollIntoView({ block: 'center' });
  }
}

function documents() {
  const docList = getCitedDocsForActiveDataset();
  if (!activeDocId && docList.length) activeDocId = docList[0].id;
  if ((!activeDocData || activeDocData.id !== activeDocId) && activeDocId) {
    setTimeout(() => ensureDocLoaded(activeDocId), 0);
  }

  const entry = docList.find(x => x.id === activeDocId) || { id: activeDocId, spans: [] };
  const spans = entry.spans || [];
  let renderedText = 'Loading exact original source document...';
  if (activeDocData && activeDocData.id === activeDocId) {
    const norm = activeDocData.norm || '';
    const off = (activeDocData._jumpOffset >= 0) ? activeDocData._jumpOffset : (spans[activeSpanIdx]?.offset_norm ?? -1);
    const len = (activeDocData._jumpLen > 0) ? activeDocData._jumpLen : (spans[activeSpanIdx]?.length ?? 0);
    if (docSearchQuery.trim()) {
      const rx = new RegExp(docSearchQuery.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
      renderedText = esc(norm).replace(rx, m => `<mark>${m}</mark>`);
    } else if (off >= 0 && len > 0) {
      renderedText = `${esc(norm.slice(0, off))}<mark>${esc(norm.slice(off, off + len))}</mark>${esc(norm.slice(off + len))}`;
    } else {
      renderedText = esc(norm);
    }
  }

  const meta = (activeDocData && activeDocData.meta) || {};
  return `
    <div class="eyebrow">Horizon / Source index</div>
    <h2>Original evidence viewer</h2>
    <div class="workspace">
      <aside class="rail">
        <small>CITED &amp; SAMPLED DOCUMENTS</small>
        ${docList.map(doc => `<button data-docid="${esc(doc.id)}" class="${doc.id === activeDocId ? 'active' : ''}">${esc(doc.id)}<br><small>${doc.spans.length} verified span(s)</small></button>`).join('')}
      </aside>
      <article>
        <div class="toolbar">
          <input id="doc-search" type="text" placeholder="Search within ${esc(activeDocId)}..." value="${esc(docSearchQuery)}">
          <button class="outline" id="prev-span" ${spans.length < 2 ? 'disabled' : ''}>← Prev span</button>
          <button class="outline" id="next-span" ${spans.length < 2 ? 'disabled' : ''}>Next span (${spans.length ? `${activeSpanIdx + 1}/${spans.length}` : '0'}) →</button>
        </div>
        <div id="source-sheet" class="source-sheet">${renderedText}</div>
      </article>
      <aside class="inspector">
        <small>DOCUMENT METADATA</small>
        <h3 style="margin-top:6px">${esc(activeDocId)}</h3>
        <p style="font-size:13px"><strong>Years:</strong> ${esc((meta.detected_years || meta.years || []).join(', ') || 'Recorded')}</p>
        <p style="font-size:12px;word-break:break-all"><strong>SHA-256:</strong><br>${esc(meta.sha256 || 'N/A')}</p>
        ${meta.source_url ? `<p style="font-size:12px;word-break:break-all"><a href="${esc(meta.source_url)}" target="_blank" rel="noopener">Original archive link ↗</a></p>` : ''}
        <hr>
        <span class="${spans.length ? 'tag verified' : 'tag'}">${spans.length ? `${spans.length} exact verbatim span(s)` : 'Source inspected'}</span>
      </aside>
    </div>`;
}

function parseRatio(s) {
  const m = String(s || '').match(/(\d+)\s*\/\s*(\d+)/);
  return m ? [Number(m[1]), Number(m[2])] : [0, 1];
}

function benchmark() {
  const v2 = RECORDED.v2_benchmark || [];
  const v1 = RECORDED.v1_benchmark || [];
  const held = RECORDED.heldout_results;
  const scale = RECORDED.scaling_results;

  let body = '';
  if (benchView === 'v2') {
    body = `
      <p>Recorded v2 rescore (8 cases, 44 applicable dimensions) preserving mixed results. Cumulative seconds reflect serial sum across calls, not optimized parallel wall-clock time.</p>
      <h3>Exact status accuracy (/8)</h3>
      <div class="bars">${v2.map(r => { const [a, b] = parseRatio(r.derived_status_match); return `<div class="barrow"><span>${esc(r.arm)}</span><div class="bar"><i style="width:${(a / b) * 100}%"></i></div><b>${a}/${b}</b></div>`; }).join('')}</div>
      <h3>Epistemic dimension accuracy (/44)</h3>
      <div class="bars">${v2.map(r => { const [a, b] = parseRatio(r.dimension_matches_where_available); return `<div class="barrow"><span>${esc(r.arm)}</span><div class="bar"><i style="width:${(a / b) * 100}%"></i></div><b>${a}/${b}</b></div>`; }).join('')}</div>
      <div class="scroll"><table><thead><tr><th>Arm</th><th>Status /8</th><th>Dimensions /44</th><th>False contradictions</th><th>Causal overclaims</th><th>Valid citations</th><th>Verified spans</th></tr></thead><tbody>
      ${v2.map(r => `<tr><td>${esc(r.arm)}</td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_matches_where_available)}</td><td>${esc(r.false_contradictions_on_controls)}</td><td>${esc(r.individual_causation_overclaims)}</td><td>${esc(r.citation_valid)}</td><td>${esc(r.quote_verified_exact_span)}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'v1') {
    body = `
      <p>Original frozen v1 benchmark prior to the v2 epistemic audit.</p>
      <div class="scroll"><table><thead><tr><th>Arm</th><th>Calls</th><th>Input tokens</th><th>Output tokens</th><th>Cumulative (s)</th><th>Status /8</th><th>Positive recall /5</th><th>False accusations</th><th>Verified quotes</th></tr></thead><tbody>
      ${v1.map(r => `<tr><td>${esc(r.arm)}</td><td>${r.calls}</td><td>${r.input_tokens.toLocaleString('en-US')}</td><td>${r.output_tokens.toLocaleString('en-US')}</td><td>${r.elapsed_s}</td><td>${esc(r.status_exact_match)}</td><td>${esc(r.positive_finding_recall)}</td><td>${r.false_accusations}</td><td>${esc(r.quote_verified)}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'heldout' && held) {
    const rows = [held.heldout_fullctx_ABCD, held.heldout_retrieval_BCD].filter(Boolean);
    body = `
      <p>Independent 8-case held-out benchmark (439 docs, 2.10M tokens, frozen prior to inference).</p>
      <div class="scroll"><table><thead><tr><th>Arm</th><th>Status /8</th><th>Dimensions</th><th>False contradictions</th><th>Causal overclaims</th><th>Valid citations</th><th>Verified spans</th></tr></thead><tbody>
      ${rows.map(r => `<tr><td>${esc(r.arm)}</td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_accuracy)}</td><td>${r.false_contradictions}</td><td>${r.causation_overclaims}</td><td>${esc(r.citation_valid)}</td><td>${esc(r.quote_verified)}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'scaling' && scale) {
    body = `
      <p>Nested context scaling (500K → 1M → 2M → 3.09M provider-reported input tokens) holding the 17 required dev docs fixed.</p>
      <div class="scroll"><table><thead><tr><th>Tier</th><th>Docs</th><th>Stage A Input Tokens</th><th>Stage A + C/D (s)</th><th>Status /8</th><th>Dimensions</th><th>False contradictions</th><th>Verified spans</th></tr></thead><tbody>
      ${scale.map(r => `<tr><td>${esc(r.scale)}</td><td>${r.docs}</td><td>${(r.stageA_usage?.input_tokens || 0).toLocaleString('en-US')}</td><td>${r.stageA_elapsed_s} + ${r.stageCD_elapsed_s}</td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_accuracy)}</td><td>${r.false_contradictions}</td><td>${esc(r.quote_verified)}</td></tr>`).join('')}
      </tbody></table></div>`;
  }

  return `
    <div class="eyebrow">Methods / Benchmark laboratory</div>
    <h1>Reasoning benchmark.</h1>
    <div class="subtabs">
      <button class="${benchView === 'v2' ? 'active' : ''}" data-bview="v2">v2 Epistemic Rescore</button>
      <button class="${benchView === 'v1' ? 'active' : ''}" data-bview="v1">v1 Original</button>
      ${held ? `<button class="${benchView === 'heldout' ? 'active' : ''}" data-bview="heldout">Held-Out (2.10M)</button>` : ''}
      ${scale ? `<button class="${benchView === 'scaling' ? 'active' : ''}" data-bview="scaling">Scaling (500K–3.09M)</button>` : ''}
    </div>
    ${body}
    <p class="notice">All figures come directly from persisted backend run artifacts. Mixed results and scaling diminishing returns are preserved without selective filtering.</p>`;
}

function report() {
  const d = activeDataset();
  const cs = d.corpus_summary || d.ingest_summary || {};
  const u = d.run_usage || d.usage || {};
  const certs = d.certificates || [];
  return `
    <div class="eyebrow">${ACTIVE_MODE === 'live' ? 'Live Investigation Report' : 'Horizon / Investigation report'}</div>
    <h1>Investigation report.</h1>
    <p class="muted">${cs.frozen_doc_count || cs.accepted_count || 0} operational records · ${(u.input_tokens || 0).toLocaleString('en-US')} provider input tokens · ${d.elapsed_s || 0}s</p>
    <div class="section">
      <h2>Executive finding</h2>
      <p>Contemporaneous operational records document software-related accounting discrepancies across Legacy Horizon (2008) and Horizon Online (2010). Similar symptoms do not prove identical underlying defects, and individual financial causation remains unverified across the closed corpus.</p>
    </div>
    ${ACTIVE_MODE === 'recorded' ? timeline() : ''}
    <div class="section">
      <h2>Case summary (${certs.length} certificates)</h2>
      <div class="scroll"><table><thead><tr><th>Case</th><th>Scope</th><th>Model Status</th><th>Stage C/D</th><th>Individual Causation</th></tr></thead><tbody>
      ${certs.map((c, i) => {
        const t = caseTitle(c, i);
        const scd = c.stage_cd_review;
        const caus = (scd && scd.dimensions?.individual_causation_established) || (c.individual_causation_proven ? 'SUPPORTED' : 'UNKNOWN');
        return `<tr><td><strong>${esc(t.code)}</strong> — ${esc(t.title)}</td><td>${esc(c.entity_and_software_version_scope)}</td><td>${esc(c.final_epistemic_status)}</td><td>${esc(scd ? scd.derived_status : '—')}</td><td>${esc(caus)}</td></tr>`;
      }).join('')}
      </tbody></table></div>
    </div>
    <div class="section no-print">
      <h2>Methodology &amp; limitations</h2>
      <p>Deterministic verification checks document identifiers, SHA-256 hashes, and exact verbatim spans separately from model semantic entailment. Absence from a closed corpus does not prove an event never occurred. This is not a legal determination.</p>
      <div style="display:flex;gap:12px;flex-wrap:wrap">
        <button class="primary" id="export-md">Export Markdown report</button>
        <button class="outline" onclick="window.print()">Print / Save via browser</button>
      </div>
    </div>`;
}

function newView() {
  return `
    <div class="eyebrow">Live investigation</div>
    <h1>Start with the evidence.</h1>
    <p>Import operational text records, normalize and deduplicate locally, and run Stage A–D Savant verification with your private API key (kept strictly in memory, never stored).</p>
    <label>Private SubQ API Key<input id="live-key" type="password" placeholder="sk-proj-..." autocomplete="off"></label>
    <label>Evidence files (.txt, .md, .rst, .json, .csv)<input id="files" type="file" multiple accept=".txt,.md,.rst,.json,.csv,.log"></label>
    <p id="files-info" class="muted" aria-live="polite"></p>
    <label>Or paste operational record text<textarea id="live-paste" rows="5" placeholder="Paste contemporaneous incident, PEAK, or reconciliation text..."></textarea></label>
    <label>Investigation objective<textarea id="live-obj" rows="3">Audit whether the reported operational conclusion or discrepancy is independently supported, contradicted, unresolved, or lacks sufficient evidence across the supplied records.</textarea></label>
    <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
      <button class="primary" id="live-start">Start live investigation</button>
      <button class="outline" id="live-cancel" style="display:none">Cancel request</button>
      ${LIVE_DATA ? `<button class="outline" id="switch-recorded">Return to Recorded Horizon</button>` : ''}
      <span id="live-status" class="muted">${esc(liveStatusMsg)}</span>
    </div>`;
}

const views = { overview, workspace, documents, benchmark, report, new: newView };

function render(v) {
  if (!RECORDED) return;
  if (!views[v]) v = 'overview';
  updateModeChrome();
  app.innerHTML = views[v]();
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.view === v));

  const fileEl = document.querySelector('#files');
  const pasteEl = document.querySelector('#live-paste');
  const updateEst = async () => {
    let chars = (pasteEl?.value || '').length;
    if (fileEl?.files?.length) {
      for (const f of fileEl.files) chars += f.size;
    }
    const info = document.querySelector('#files-info');
    if (info) info.textContent = chars ? `${fileEl?.files?.length || 0} file(s) · ~${Math.round(chars / 4).toLocaleString('en-US')} estimated tokens` : '';
  };
  if (fileEl) fileEl.onchange = updateEst;
  if (pasteEl) pasteEl.oninput = updateEst;

  const expBtn = document.querySelector('#export-md');
  if (expBtn) {
    expBtn.onclick = () => {
      if (ACTIVE_MODE === 'recorded') {
        window.location.href = '/api/export';
      } else {
        const blob = new Blob([JSON.stringify(LIVE_DATA, null, 2)], { type: 'application/json' });
        const u = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = u; a.download = 'blindspot-live-investigation.json'; a.click();
        URL.revokeObjectURL(u);
      }
    };
  }

  const startBtn = document.querySelector('#live-start');
  const cancelBtn = document.querySelector('#live-cancel');
  if (startBtn) {
    startBtn.onclick = async () => {
      const api_key = document.querySelector('#live-key').value.trim();
      const objective = document.querySelector('#live-obj').value.trim();
      const st = document.querySelector('#live-status');
      const docs = [];
      for (const f of (fileEl?.files || [])) docs.push({ id: f.name, title: f.name, text: await f.text() });
      const pasted = (pasteEl?.value || '').trim();
      if (pasted) docs.push({ id: 'PASTED_RECORD_01', title: 'Pasted Operational Record', text: pasted });
      if (!api_key || !objective || !docs.length) {
        st.textContent = 'API key, objective, and at least one document are required.';
        return;
      }
      liveController = new AbortController();
      startBtn.disabled = true;
      cancelBtn.style.display = 'inline-block';
      st.textContent = 'Running Stage A–D Savant investigation...';
      try {
        const resp = await fetch('/api/investigate/live', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ api_key, objective, documents: docs }),
          signal: liveController.signal,
        });
        const out = await resp.json();
        if (!resp.ok) { st.textContent = `Error: ${out.error || resp.status}`; return; }
        LIVE_DATA = out;
        ACTIVE_MODE = 'live';
        selectedCase = 0;
        liveStatusMsg = `Completed (${out.status}) · Stage A: ${out.elapsed_s}s · Stage C/D: ${out.stage_cd_elapsed_s}s`;
        navigate('workspace');
      } catch (err) {
        st.textContent = err.name === 'AbortError' ? 'Cancelled by user.' : `Request failed: ${err.message}`;
      } finally {
        startBtn.disabled = false;
        cancelBtn.style.display = 'none';
        liveController = null;
      }
    };
  }
  if (cancelBtn) cancelBtn.onclick = () => { if (liveController) liveController.abort(); };
  const swBtn = document.querySelector('#switch-recorded');
  if (swBtn) swBtn.onclick = () => { ACTIVE_MODE = 'recorded'; selectedCase = 0; navigate('overview'); };

  const searchEl = document.querySelector('#doc-search');
  if (searchEl) searchEl.oninput = e => { docSearchQuery = e.target.value; render('documents'); };
  const prevBtn = document.querySelector('#prev-span');
  const nextBtn = document.querySelector('#next-span');
  const spans = (getCitedDocsForActiveDataset().find(x => x.id === activeDocId)?.spans) || [];
  if (prevBtn) prevBtn.onclick = () => { activeSpanIdx = (activeSpanIdx - 1 + spans.length) % spans.length; activeDocData._jumpOffset = -1; render('documents'); };
  if (nextBtn) nextBtn.onclick = () => { activeSpanIdx = (activeSpanIdx + 1) % spans.length; activeDocData._jumpOffset = -1; render('documents'); };
}

function navigate(v) {
  if (location.hash.slice(1) === v) render(v);
  else location.hash = v;
  window.scrollTo(0, 0);
}

document.addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.view) navigate(b.dataset.view);
  if (b.dataset.case !== undefined) { selectedCase = Number(b.dataset.case); workspaceTab = 'narrative'; render('workspace'); }
  if (b.dataset.wtab) { workspaceTab = b.dataset.wtab; render('workspace'); }
  if (b.dataset.bview) { benchView = b.dataset.bview; render('benchmark'); }
  if (b.dataset.docid) {
    activeDocId = b.dataset.docid;
    activeSpanIdx = 0;
    const off = b.dataset.offset !== undefined ? Number(b.dataset.offset) : -1;
    const len = b.dataset.len !== undefined ? Number(b.dataset.len) : 0;
    ensureDocLoaded(activeDocId, off, len);
  }
});

window.addEventListener('hashchange', () => render(location.hash.slice(1)));

(async () => {
  const resp = await fetch('/api/recorded');
  RECORDED = await resp.json();
  render(location.hash.slice(1) || 'overview');
})();
