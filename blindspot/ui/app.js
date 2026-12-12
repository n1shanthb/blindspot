/* Blindspot / Data Journal — Refined Investigative Intelligence Platform */
const CASE_META = {
  C1_RPM_BRANCH_106129_HNGX: { code: 'C1', title: 'Accounting discrepancies across releases', ver: 'Both', year: '2008–2010' },
  C2_CALLENDAR_SQUARE_160868: { code: 'C2', title: 'Callendar Square recurring discrepancies', ver: 'Legacy Horizon', year: '2005–2010' },
  C3_DALMELLINGTON_OUTREACH_2248433: { code: 'C3', title: 'Dalmellington outreach discrepancies', ver: 'Horizon Online', year: '2010–2015' },
  C4_PHANTOM_TRANSACTIONS_111025: { code: 'C4', title: 'Phantom transactions & hardware swaps', ver: 'Legacy Horizon', year: '2001' },
  C5_REMMING_OUT_PC0052526: { code: 'C5', title: 'Remming out & cheque discrepancy', ver: 'Legacy Horizon', year: '2000' },
  C6_NEG_CTRL_EPOSS_TIP_RECONCILIATION: { code: 'C6', title: 'EPOSS/TIP reconciliation controls', ver: 'Legacy Horizon', year: '1999–2001' },
  C7_NEG_CTRL_TPS_TC_PROCEDURE: { code: 'C7', title: 'TPS reconciliation procedure', ver: 'Legacy Horizon', year: '2005' },
  C8_INSUFFICIENT_CORPUS_MARINE_DRIVE: { code: 'C8', title: 'Marine Drive evidence coverage', ver: 'Legacy Horizon', year: '2004' },
};

const ARM_LABELS = {
  A_full_context: { name: 'Full-Context Savant (Stage A)', savant: true, blind: true },
  C_fullctx_compact_CD: { name: 'Full-Context + Adversarial Review (Stage A–D)', savant: true, blind: true },
  B_adaptive_retrieval: { name: 'Adaptive Retrieval (BM25 + Expansion)', savant: false, blind: true },
  C_map_reduce_v1: { name: 'Map-Reduce (v1 Baseline)', savant: false, blind: true },
  C2_strong_map_reduce: { name: 'Strong Map-Reduce (C2)', savant: false, blind: true },
  D_blind_deterministic: { name: 'Blind Deterministic Heuristic', savant: false, blind: true },
  D_deterministic_v1_artifact: { name: 'Ground-Truth-Assisted Deterministic (Non-Blind)', savant: false, blind: false },
  E_oracle: { name: 'Oracle Evidence Control (17 Docs)', savant: false, blind: false },
  F_no_context: { name: 'No-Context Memorization Control', savant: false, blind: true },
};

let RECORDED = null;
let LIVE_DATA = null;
let ACTIVE_MODE = 'recorded';
let atlasCaseFilter = 0; // index into certificates for highlighting on Overview Evidence Atlas
let selectedCase = 0;
let workspaceTab = 'graph'; // 'graph' | 'walkthrough' | 'narrative' | 'certificate' | 'adversarial'
let wtStep = 0; // 0..6 for C1 guided walkthrough
let graphState = { zoom: 1, panX: 0, panY: 0, relFilter: 'all', verFilter: 'all', showContext: true, selectedNode: null };
let activeDocId = 'POL00001313';
let activeDocData = null;
let docReadingMode = 'formatted'; // 'formatted' | 'raw'
let activeSpanIdx = 0;
let docSearchQuery = '';
let copyFeedback = '';
let benchView = 'v2'; // 'v2' | 'v1' | 'heldout' | 'scaling' | 'matrix'
let liveFilesList = [];
let liveTitle = 'Operational Evidence Audit';
let liveObjective = 'Audit whether the reported operational conclusion or discrepancy is independently supported, contradicted, unresolved, or lacks sufficient evidence across the supplied records.';
let livePaste = '';
let liveKey = '';
let liveController = null;
let liveRunning = false;
let liveElapsed = 0;
let liveTimerId = null;
let liveErrorMsg = '';

const app = document.querySelector('#app');

function esc(s) {
  return String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function activeDataset() {
  return ACTIVE_MODE === 'live' && LIVE_DATA ? LIVE_DATA : RECORDED;
}

function caseMeta(c, idx) {
  const m = CASE_META[c.case_id];
  if (m) return m;
  return { code: `Case ${idx + 1}`, title: c.entity_and_software_version_scope || c.case_id, ver: 'Operational', year: c.relevant_time_interval || 'Recorded' };
}

function armDisplay(armKey) {
  return ARM_LABELS[armKey] || { name: armKey, savant: false, blind: true };
}

function statusTagClass(st) {
  const s = String(st || '').toUpperCase();
  if (s === 'CONTRADICTED' || s === 'UNRESOLVED') return 'tag warn';
  if (s === 'SUPPORTED' || s === 'SATISFIED') return 'tag verified';
  if (s === 'UNKNOWN') return 'tag amber';
  return 'tag';
}

function getQuotesForCase(c) {
  const scd = c.stage_cd_review;
  const aud = c.v2_audit;
  return (scd && scd.quotations_audit && scd.quotations_audit.length)
    ? scd.quotations_audit
    : ((aud && aud.quotations_audit) || c.quotations_audit || c.exact_source_quotations_and_locations || []);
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

/* ---------------- 1. OVERVIEW + 434-DOC EVIDENCE ATLAS ---------------- */
function buildOverviewAtlas() {
  const d = activeDataset();
  const docs = d.corpus_summary?.documents_all || d.corpus_summary?.documents_sample || [];
  const certs = d.certificates || [];
  const activeCert = certs[atlasCaseFilter] || certs[0];
  const highlightedIds = new Set();
  if (activeCert) {
    for (const q of getQuotesForCase(activeCert)) {
      if (q.doc_id && q.kind !== 'invalid_doc_id') highlightedIds.add(q.doc_id);
    }
    for (const r of (activeCert.v2_ground_truth?.required_doc_ids || [])) highlightedIds.add(r);
  }

  const fuj = docs.filter(x => x.prefix === 'FUJ' || String(x.id).startsWith('FUJ'));
  const pol = docs.filter(x => x.prefix === 'POL' || String(x.id).startsWith('POL'));
  const W = 1120, H = 250;
  const sortYear = a => Number((a.detected_years && a.detected_years[0]) || 2005);
  fuj.sort((a, b) => sortYear(a) - sortYear(b));
  pol.sort((a, b) => sortYear(a) - sortYear(b));

  const rects = [];
  const hiPoints = [];
  const placeBand = (arr, yBase, fillBase, label) => {
    const cols = 74;
    arr.forEach((doc, idx) => {
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      const x = 110 + col * 13.2;
      const y = yBase + row * 18;
      const isHi = highlightedIds.has(doc.id);
      const fill = isHi ? '#c94d16' : fillBase;
      const op = highlightedIds.size ? (isHi ? '1' : '0.32') : '0.82';
      if (isHi) hiPoints.push({ x: x + 4.5, y: y + 6, id: doc.id });
      rects.push(`<rect class="atlas-rect" x="${x.toFixed(1)}" y="${y}" width="9" height="13" rx="1.5" fill="${fill}" opacity="${op}" data-atlas-id="${esc(doc.id)}" data-atlas-title="${esc(doc.title)}" data-atlas-years="${esc((doc.detected_years || []).join(', '))}" data-atlas-tok="${doc.o200k_tokens || 0}" data-atlas-type="${label}"/>`);
    });
  };
  placeBand(fuj, 26, '#477e9d', 'Fujitsu Technical (FUJ)');
  placeBand(pol, 134, '#7a8f9e', 'Post Office Operational (POL)');

  const arcs = [];
  for (let i = 0; i < hiPoints.length - 1; i++) {
    const a = hiPoints[i], b = hiPoints[i + 1];
    const mx = (a.x + b.x) / 2;
    const my = Math.min(a.y, b.y) - 24;
    arcs.push(`<path d="M${a.x},${a.y} Q${mx},${my} ${b.x},${b.y}" fill="none" stroke="#c94d16" stroke-width="1.3" stroke-opacity="0.65" stroke-dasharray="3 2"/>`);
  }

  return `
    <div class="atlas-wrap">
      <div class="atlas-head">
        <div>
          <strong style="font-family:var(--serif);font-size:18px">Evidence Atlas — ${docs.length} Pre-2016 Operational Records</strong>
          <div class="muted" style="font-size:12.5px">Select a finding to highlight its cited records and cross-document provenance links. Click any mark to open the source reader.</div>
        </div>
        <select id="atlas-case-select" aria-label="Highlight finding in Evidence Atlas" style="width:auto;margin:0;padding:6px 10px;font-size:13px">
          ${certs.map((c, i) => `<option value="${i}" ${i === atlasCaseFilter ? 'selected' : ''}>${esc(caseMeta(c, i).code)}: ${esc(caseMeta(c, i).title)}</option>`).join('')}
        </select>
      </div>
      <div class="atlas-legend">
        <span><i class="swatch" style="background:#477e9d"></i>Fujitsu technical (${fuj.length})</span>
        <span><i class="swatch" style="background:#7a8f9e"></i>Post Office operational (${pol.length})</span>
        <span><i class="swatch" style="background:#c94d16"></i>Cited in selected finding (${highlightedIds.size})</span>
        <span class="muted">Ordered left-to-right by earliest detected year (1999–2015)</span>
      </div>
      <svg class="atlas-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Interactive 434-document Evidence Atlas">
        <text x="10" y="56" font-size="11" font-weight="700" fill="#17283b">FUJ (${fuj.length})</text>
        <text x="10" y="72" font-size="10" fill="#596975">PEAK / KEL / Specs</text>
        <text x="10" y="164" font-size="11" font-weight="700" fill="#17283b">POL (${pol.length})</text>
        <text x="10" y="180" font-size="10" fill="#596975">Branch / Correspondence</text>
        <line x1="108" y1="118" x2="${W - 10}" y2="118" stroke="#d9dfe1" stroke-dasharray="4 4"/>
        ${arcs.join('')}
        ${rects.join('')}
      </svg>
      <div class="fig-caption">
        <span>Figure 1. Real corpus manifest distribution (${docs.length} deduplicated pre-2016 records; 155 post-2015/litigation files excluded).</span>
        <span>Hover a mark for title &amp; date · Click to inspect original source</span>
      </div>
    </div>
    <div id="atlas-tooltip" class="atlas-tooltip"></div>`;
}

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
        <p>Blindspot audits large operational archives in one global context pass, verifying every claim against exact source spans and separating documented defects from unproven individual causation.</p>
        <div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:16px">
          <button class="primary" data-view="workspace">Explore the investigation →</button>
          <button class="outline" id="open-flagship-wt">Launch C1 guided walkthrough</button>
        </div>
      </div>
      <aside class="stats">
        <div class="stat"><b>${docCount}</b><small>Screened pre-2016 records</small></div>
        <div class="stat"><b>${inTok}</b><small>Provider-reported input tokens</small></div>
        <div class="stat"><b>${(d.certificates || []).length}</b><small>Investigated claims</small></div>
      </aside>
    </div>
    ${ACTIVE_MODE === 'recorded' ? buildOverviewAtlas() : ''}
    <div class="section">
      <h2>Chronological framing</h2>
      <div class="timeline">
        <div class="event"><b>2008</b><div>Legacy Horizon (T80)</div><small>POL00001313 · Known software problem PC0153498 (+186.73)</small></div>
        <div class="event"><b>2010</b><div>Horizon Online (HNG-X 01.00)</div><small>POL00028898 · Rollover defect KEL wrightm33145J (23.97)</small></div>
        <div class="event"><b>Review</b><div>Adversarial adjudication</div><small>Recurring symptoms verified; individual causation remains unknown</small></div>
      </div>
    </div>`;
}

/* ---------------- 2. WORKSPACE: GRAPH CANVAS + WALKTHROUGH + 7D CERT ---------------- */
function buildGraphDataForCase(c, idx) {
  const meta = caseMeta(c, idx);
  const quotes = getQuotesForCase(c);
  const scd = c.stage_cd_review;
  const predStatus = (scd && scd.derived_status) || c.final_epistemic_status || 'UNKNOWN';
  const nodes = [
    { id: 'CLAIM', x: 340, y: 185, type: 'Investigated Claim', ver: meta.ver, title: meta.title, excerpt: c.claim_under_investigation, rel: 'claim', docId: null },
  ];
  const edges = [];

  // Build real provenance nodes from cited docs + supporting/contradictory entries
  const seenDocs = new Set();
  const docEntries = [];
  for (const q of quotes) {
    if (q.doc_id && q.kind !== 'invalid_doc_id' && !seenDocs.has(q.doc_id)) {
      seenDocs.add(q.doc_id);
      docEntries.push(q);
    }
  }
  const docsToPlace = docEntries.slice(0, 6);
  docsToPlace.forEach((q, i) => {
    let x, y;
    if (docsToPlace.length === 1) {
      x = 145; y = 90;
    } else if (docsToPlace.length === 2) {
      x = i === 0 ? 135 : 545;
      y = 85;
    } else {
      const angle = -Math.PI * 0.85 + (i / (docsToPlace.length - 1)) * (Math.PI * 0.7);
      x = Math.round(340 + Math.cos(angle) * 235);
      y = Math.round(185 + Math.sin(angle) * 125);
    }
    const isFuj = String(q.doc_id).startsWith('FUJ');
    const isContra = predStatus === 'CONTRADICTED';
    nodes.push({
      id: q.doc_id,
      x,
      y,
      type: isFuj ? 'Technical Incident' : 'Operational Record',
      ver: String(q.quote || q.matched_text || '').includes('HNG-X') ? 'Horizon Online' : 'Legacy Horizon',
      title: q.doc_id,
      excerpt: q.matched_text || q.quote || 'Cited contemporaneous record',
      rel: isContra ? 'contradictory' : 'documented',
      docId: q.doc_id,
      offset: q.offset_norm ?? -1,
      len: q.length || 0,
    });
    edges.push({
      from: q.doc_id,
      to: 'CLAIM',
      kind: isContra ? 'contradictory' : 'documented',
      label: q.verified ? 'Verified verbatim span' : 'Model citation',
    });
  });

  // Add hypothesis / unresolved node for C1 or UNRESOLVED/INSUFFICIENT_CORPUS
  if (idx === 0) {
    nodes.push({
      id: 'HYP_CONTINUITY',
      x: 340,
      y: 325,
      type: 'Unresolved Relationship',
      ver: 'Both',
      title: 'Same underlying defect?',
      excerpt: 'Shared rollover & RPM symptoms across T80 (2008) and HNG-X (2010) do not prove identical code defect or individual causation.',
      rel: 'hypothesis',
      docId: null,
    });
    edges.push({ from: 'CLAIM', to: 'HYP_CONTINUITY', kind: 'hypothesis', label: 'Unproven continuity' });
  }
  if (graphState.showContext) {
    nodes.push({
      id: 'CTX_SCOPE',
      x: 110,
      y: 325,
      type: 'Software Version',
      ver: meta.ver,
      title: meta.ver,
      excerpt: c.entity_and_software_version_scope || meta.year,
      rel: 'contextual',
      docId: null,
    });
    edges.push({ from: 'CTX_SCOPE', to: 'CLAIM', kind: 'contextual', label: 'Version & period scope' });
  }
  return { nodes, edges };
}

function renderEvidenceCanvas(c, idx) {
  const { nodes, edges } = buildGraphDataForCase(c, idx);
  const filteredNodes = nodes.filter(n => {
    if (n.id === 'CLAIM') return true;
    if (graphState.relFilter !== 'all' && n.rel !== graphState.relFilter) return false;
    if (graphState.verFilter !== 'all' && n.ver !== 'Both' && n.ver !== graphState.verFilter) return false;
    return true;
  });
  const keepIds = new Set(filteredNodes.map(n => n.id));
  const filteredEdges = edges.filter(e => keepIds.has(e.from) && keepIds.has(e.to));

  const edgeStyle = k => {
    if (k === 'contradictory') return 'stroke="#c94d16" stroke-width="2"';
    if (k === 'documented') return 'stroke="#477e9d" stroke-width="2"';
    if (k === 'hypothesis') return 'stroke="#c94d16" stroke-width="1.8" stroke-dasharray="5 4"';
    return 'stroke="#9aa8b4" stroke-width="1.4"';
  };
  const nodeColor = t => {
    if (t === 'Investigated Claim') return { fill: '#f8efe6', stroke: '#c94d16' };
    if (t === 'Technical Incident') return { fill: '#e4edf2', stroke: '#477e9d' };
    if (t === 'Unresolved Relationship') return { fill: '#fbf0d9', stroke: '#c94d16' };
    if (t === 'Software Version') return { fill: '#f3f5f6', stroke: '#596975' };
    return { fill: '#ffffff', stroke: '#b5c9d4' };
  };

  const nodeById = Object.fromEntries(filteredNodes.map(n => [n.id, n]));
  return `
    <div class="canvas-shell">
      <div class="canvas-toolbar">
        <select id="rel-filter" aria-label="Filter by relationship type">
          <option value="all" ${graphState.relFilter === 'all' ? 'selected' : ''}>All relationships</option>
          <option value="documented" ${graphState.relFilter === 'documented' ? 'selected' : ''}>Documented (solid blue)</option>
          <option value="contradictory" ${graphState.relFilter === 'contradictory' ? 'selected' : ''}>Contradictory (orange)</option>
          <option value="hypothesis" ${graphState.relFilter === 'hypothesis' ? 'selected' : ''}>Hypothesis (dashed)</option>
          <option value="contextual" ${graphState.relFilter === 'contextual' ? 'selected' : ''}>Contextual (neutral)</option>
        </select>
        <select id="ver-filter" aria-label="Filter by software version">
          <option value="all" ${graphState.verFilter === 'all' ? 'selected' : ''}>All versions</option>
          <option value="Legacy Horizon" ${graphState.verFilter === 'Legacy Horizon' ? 'selected' : ''}>Legacy Horizon</option>
          <option value="Horizon Online" ${graphState.verFilter === 'Horizon Online' ? 'selected' : ''}>Horizon Online</option>
        </select>
        <button class="outline" id="g-ctx">${graphState.showContext ? 'Collapse context' : 'Expand context'}</button>
        <button class="outline" id="g-zoom-in">+</button>
        <button class="outline" id="g-zoom-out">−</button>
        <button class="outline" id="g-fit">Fit</button>
      </div>
      <div class="canvas-stage" id="canvas-stage">
        <svg viewBox="0 0 680 380" style="width:100%;height:100%">
          <g id="graph-viewport" transform="translate(${graphState.panX},${graphState.panY}) scale(${graphState.zoom})">
            ${filteredEdges.map(e => {
              const a = nodeById[e.from], b = nodeById[e.to];
              return `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" ${edgeStyle(e.kind)} />`;
            }).join('')}
            ${filteredNodes.map(n => {
              const st = nodeColor(n.type);
              const sel = graphState.selectedNode?.id === n.id;
              const label = n.title.length > 22 ? `${n.title.slice(0, 20).trim()}…` : n.title;
              return `
                <g class="canvas-node" data-gnode="${esc(n.id)}" transform="translate(${n.x - 88},${n.y - 26})">
                  <rect width="176" height="52" rx="5" fill="${st.fill}" stroke="${sel ? '#17283b' : st.stroke}" stroke-width="${sel ? '2.4' : '1.3'}"/>
                  <text x="88" y="18" text-anchor="middle" font-size="9.5" font-weight="700" fill="#596975">${esc(n.type.toUpperCase())}</text>
                  <text x="88" y="36" text-anchor="middle" font-size="11.5" font-weight="700" fill="#17283b">${esc(label)}</text>
                </g>`;
            }).join('')}
          </g>
        </svg>
      </div>
    </div>`;
}

const C1_WALKTHROUGH_STEPS = [
  { label: '1. Discrepancy', title: 'Reported non-zero trading positions across two branches', body: 'Operational records document unexplained non-zero trading positions at Branch 106129 (+186.73 in Feb 2008) and FAD 138824 (23.97 in Sep 2010), triggering the question of user error versus software defect.', doc: 'POL00001313', quote: 'Trading position: +186.73' },
  { label: '2. 2008 T80', title: '2008 Legacy Horizon T80 incident (POL00001313)', body: 'PEAK PC0154358 attributes Branch 106129 to known software problem PC0153498, updates defect cause to 14: Development - Code, and closes as Advice after Investigation.', doc: 'POL00001313', quote: 'known software problem (PC0153498)' },
  { label: '3. 2010 HNG-X', title: '2010 Horizon Online HNG-X 01.00 incident (POL00028898)', body: 'PEAK PC0204765 records MSG31318 on office rollover, notes prior call PC0204537 was closed without investigation, and cites KEL wrightm33145J (Cancel button during stock unit rollover).', doc: 'POL00028898', quote: 'there is a known problem with the use of the Cancel button during stock unit rollover.' },
  { label: '4. Symptoms', title: 'Software-related accounting symptoms & correction required', body: 'Both technical records link the non-zero trading positions to software defects and explicitly note that branch accounts required correction.', doc: 'POL00028898', quote: 'the branch accounts will need to be corrected.' },
  { label: '5. Map-Reduce Loss', title: 'What original chunk-wise Map-Reduce (Arm C) lost', body: 'Chunk 0 omitted +186.73; Chunk 4 omitted 23.97 and the account-correction directive; five other chunks emitted NONE absence statements, causing the reducer to falsely output INSUFFICIENT_CORPUS.', doc: null, quote: null },
  { label: '6. Assessment', title: 'Full-Context Savant evidence assessment', body: 'Full-context Savant connected both releases in one 2.26M-token pass, establishing that a user-error-only explanation is CONTRADICTED by contemporaneous PEAK records.', doc: 'POL00001313', quote: 'Category 95 -- Final -- Advice after Investigation' },
  { label: '7. Unproven', title: 'What remains unproven (strict epistemic boundary)', body: 'Shared accounting symptoms do NOT prove identical underlying code defects between T80 and HNG-X, and PEAK attribution does NOT establish independent branch-ledger causation (INDIVIDUAL_CAUSATION_ESTABLISHED = UNKNOWN).', doc: null, quote: null },
];

function renderC1Walkthrough() {
  const st = C1_WALKTHROUGH_STEPS[wtStep];
  return `
    <div class="walkthrough">
      <div class="wt-steps">
        ${C1_WALKTHROUGH_STEPS.map((s, i) => `<button class="wt-step-btn ${i === wtStep ? 'active' : ''}" data-wt="${i}">${esc(s.label)}</button>`).join('')}
      </div>
      <div class="wt-stage">
        <small>STEP ${wtStep + 1} OF ${C1_WALKTHROUGH_STEPS.length} · FLAGSHIP GUIDED INVESTIGATION</small>
        <h3 style="margin-top:6px">${esc(st.title)}</h3>
        <p>${esc(st.body)}</p>
        ${st.quote ? `<div class="notice"><strong>Verified Excerpt (${esc(st.doc)}):</strong> "${esc(st.quote)}" <button class="outline" style="margin-left:8px;padding:4px 8px" data-docid="${esc(st.doc)}">Open in reader →</button></div>` : ''}
        <div style="display:flex;justify-content:space-between;margin-top:14px">
          <button class="outline" id="wt-prev" ${wtStep === 0 ? 'disabled' : ''}>← Previous</button>
          <button class="primary" id="wt-next" ${wtStep === C1_WALKTHROUGH_STEPS.length - 1 ? 'disabled' : ''}>Next step →</button>
        </div>
      </div>
    </div>`;
}

function renderCertificateGroups(c) {
  const scd = c.stage_cd_review;
  const gt = c.v2_ground_truth || {};
  const dims = (scd && scd.dimensions) || c.dimensions || gt.dimensions || {};
  const groups = [
    ['Technical evidence', ['software_defect_established', 'potential_accounting_impact', 'actual_accounting_impact']],
    ['Operational evidence', ['control_documented', 'control_operation_verified']],
    ['Conclusion integrity', ['individual_causation_established', 'evidence_sufficiency']],
  ];
  const supp = (c.supporting_evidence || []).slice(0, 2).join(' · ') || 'None recorded';
  const miss = (c.missing_evidence || []).slice(0, 2).join(' · ') || 'None recorded';

  return `
    <div class="notice">
      <strong>Deterministic status derivation:</strong> <code>CONTRADICTED</code> requires both defect and actual accounting impact supported; <code>INSUFFICIENT_CORPUS</code> applies when a control is documented without runtime operation logs or when evidence is insufficient; <code>individual_causation_established</code> remains <code>UNKNOWN</code> without independent ledger/ARQ reconstruction.
    </div>
    ${groups.map(([gTitle, keys]) => `
      <div class="cert-group">
        <div class="cert-group-title">${esc(gTitle)}</div>
        ${keys.map(k => {
          const val = dims[k] || 'UNKNOWN';
          return `
            <details class="dim-acc">
              <summary><span>${esc(k.replace(/_/g, ' '))}</span><span class="${statusTagClass(val)}">${esc(val)}</span></summary>
              <div class="dim-body">
                <div><strong>Supporting:</strong> ${esc(supp)}</div>
                <div style="margin-top:4px"><strong>Missing / Unresolved:</strong> ${esc(miss)}</div>
              </div>
            </details>`;
        }).join('')}
      </div>`).join('')}`;
}

function workspace() {
  const d = activeDataset();
  const certs = d.certificates || [];
  if (selectedCase >= certs.length) selectedCase = 0;
  const c = certs[selectedCase];
  if (!c) return `<p class="muted">No certificates available.</p>`;
  const meta = caseMeta(c, selectedCase);
  const gt = c.v2_ground_truth || {};
  const scd = c.stage_cd_review || null;
  const quotes = getQuotesForCase(c);

  let center = '';
  if (workspaceTab === 'graph') {
    center = renderEvidenceCanvas(c, selectedCase);
  } else if (workspaceTab === 'walkthrough') {
    center = selectedCase === 0 ? renderC1Walkthrough() : `<p class="muted">Guided walkthrough is curated for C1 (Accounting discrepancies across releases). <button class="outline" data-case="0">Switch to C1 →</button></p>`;
  } else if (workspaceTab === 'narrative') {
    center = `
      <h3>Supporting &amp; contradictory evidence</h3>
      <div class="record"><small>Supporting (${(c.supporting_evidence || []).length})</small><ul class="clean">${(c.supporting_evidence || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None</li>'}</ul></div>
      <div class="record"><small>Contradictory (${(c.contradictory_evidence || []).length})</small><ul class="clean">${(c.contradictory_evidence || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None</li>'}</ul></div>
      <div class="record"><small>Missing (${(c.missing_evidence || []).length})</small><ul class="clean">${(c.missing_evidence || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None</li>'}</ul></div>
      <h3>Verified source quotations (${quotes.filter(q => q.verified).length}/${quotes.length})</h3>
      ${quotes.map(q => `
        <div class="record">
          <small>${esc(q.doc_id)}${q.offset_norm >= 0 ? ` · offset ${q.offset_norm}` : ''}</small>
          <span class="${q.verified ? 'tag verified' : 'tag warn'}" style="margin-left:6px">${q.verified ? 'Verified verbatim span' : esc(q.kind || 'Unverified')}</span>
          <p style="margin:6px 0">"${esc(q.matched_text || q.quote || '')}"</p>
          ${q.doc_id && q.kind !== 'invalid_doc_id' ? `<button class="outline" data-docid="${esc(q.doc_id)}" data-offset="${q.offset_norm ?? -1}" data-len="${q.length || 0}">Inspect in archival reader →</button>` : ''}
        </div>`).join('')}`;
  } else if (workspaceTab === 'certificate') {
    center = renderCertificateGroups(c);
  } else {
    center = scd ? `
      <h3>Stage C Adversarial Review &amp; Stage D Adjudication</h3>
      <div class="notice"><strong>Adjudication Summary:</strong> ${esc(scd.revised_or_rejected_notes)}</div>
      <ul class="clean">${(scd.adversarial_challenges || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>None</li>'}</ul>` : `<p class="muted">No Stage C adversarial review attached.</p>`;
  }

  const predStatus = (scd && scd.derived_status) || c.derived_status || c.final_epistemic_status || 'UNKNOWN';
  const gtStatus = gt.derived_status || 'N/A';
  const selNode = graphState.selectedNode;

  return `
    <div class="eyebrow">${ACTIVE_MODE === 'live' ? 'Live Investigation' : 'Horizon / Evidence atlas / Recorded'}</div>
    <div class="workspace">
      <aside class="rail">
        <small>INVESTIGATED CLAIMS</small>
        ${certs.map((item, i) => {
          const t = caseMeta(item, i);
          return `<button data-case="${i}" class="${i === selectedCase ? 'active' : ''}"><small>${esc(t.code)} · ${esc(t.year)}</small><br>${esc(t.title)}</button>`;
        }).join('')}
      </aside>
      <article>
        <small>${esc(meta.code)} · ${esc(c.entity_and_software_version_scope)} · ${esc(c.relevant_time_interval)}</small>
        <h2 style="margin-top:4px">${esc(meta.title)}</h2>
        <p class="muted">${esc(c.claim_under_investigation)}</p>
        <div class="subtabs">
          <button class="${workspaceTab === 'graph' ? 'active' : ''}" data-wtab="graph">Evidence Graph</button>
          ${selectedCase === 0 && ACTIVE_MODE === 'recorded' ? `<button class="${workspaceTab === 'walkthrough' ? 'active' : ''}" data-wtab="walkthrough">Flagship Walkthrough</button>` : ''}
          <button class="${workspaceTab === 'narrative' ? 'active' : ''}" data-wtab="narrative">Narrative &amp; Quotes</button>
          <button class="${workspaceTab === 'certificate' ? 'active' : ''}" data-wtab="certificate">Assessment (7D)</button>
          <button class="${workspaceTab === 'adversarial' ? 'active' : ''}" data-wtab="adversarial">Adversarial Review</button>
        </div>
        ${center}
      </article>
      <aside class="inspector">
        ${selNode ? `
          <small>SELECTED GRAPH NODE</small>
          <h3 style="margin-top:4px">${esc(selNode.title)}</h3>
          <span class="tag blue-tag">${esc(selNode.type)}</span>
          <p style="font-size:13px;margin-top:10px">${esc(selNode.excerpt)}</p>
          ${selNode.docId ? `<button class="primary" style="width:100%;margin-bottom:8px" data-docid="${esc(selNode.docId)}" data-offset="${selNode.offset ?? -1}" data-len="${selNode.len || 0}">Open original source →</button>` : ''}
          <button class="outline" style="width:100%" id="clear-gnode">Clear selection</button>
          <hr>` : ''}
        <small>MODEL PREDICTION</small>
        <div style="margin:6px 0 10px"><span class="${statusTagClass(predStatus)}">${esc(predStatus)}</span></div>
        <p class="muted" style="font-size:12.5px">${scd ? 'Stage A + Stage B + Stage C/D adjudicated' : 'Stage A single-pass'}</p>
        ${ACTIVE_MODE === 'recorded' ? `<hr><small>REFERENCE GROUND TRUTH (V2)</small><div style="margin:6px 0"><span class="${statusTagClass(gtStatus)}">${esc(gtStatus)}</span></div>` : ''}
        <hr>
        <div class="notice" style="font-size:12px">Human review required for individual financial causation.</div>
        <button class="outline" style="width:100%" data-view="report">Open report →</button>
      </aside>
    </div>`;
}

/* ---------------- 3. ARCHIVAL DOCUMENT READER ---------------- */
function getCitedDocsForActiveDataset() {
  const d = activeDataset();
  const seen = new Map();
  for (const c of (d.certificates || [])) {
    for (const q of getQuotesForCase(c)) {
      if (!q.doc_id || q.kind === 'invalid_doc_id') continue;
      if (!seen.has(q.doc_id)) seen.set(q.doc_id, { id: q.doc_id, spans: [] });
      if (q.verified && q.offset_norm >= 0) seen.get(q.doc_id).spans.push(q);
    }
  }
  if (ACTIVE_MODE === 'recorded' && RECORDED.corpus_summary.documents_sample) {
    for (const doc of RECORDED.corpus_summary.documents_sample.slice(0, 18)) {
      if (!seen.has(doc.id)) seen.set(doc.id, { id: doc.id, spans: [], title: doc.title });
    }
  }
  return Array.from(seen.values());
}

async function ensureDocLoaded(docId, jumpOffset = -1, jumpLen = 0) {
  if (ACTIVE_MODE === 'live' && LIVE_DATA) {
    const found = (LIVE_DATA.ingest_summary.documents || []).find(x => x.id === docId);
    activeDocData = found ? { id: docId, meta: found, norm: found.text, raw: found.text } : null;
    render('documents');
    return;
  }
  const resp = await fetch('/api/doc?id=' + encodeURIComponent(docId));
  if (resp.ok) {
    activeDocData = await resp.json();
    activeDocData._jumpOffset = jumpOffset;
    activeDocData._jumpLen = jumpLen;
    render('documents');
    const mk = document.querySelector('#reader-body mark');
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
  const meta = (activeDocData && activeDocData.meta) || {};
  let bodyHtml = '<p class="muted">Loading exact original source document...</p>';

  if (activeDocData && activeDocData.id === activeDocId) {
    const srcText = docReadingMode === 'raw' ? (activeDocData.raw || activeDocData.norm || '') : (activeDocData.norm || '');
    const off = (activeDocData._jumpOffset >= 0) ? activeDocData._jumpOffset : (spans[activeSpanIdx]?.offset_norm ?? -1);
    const len = (activeDocData._jumpLen > 0) ? activeDocData._jumpLen : (spans[activeSpanIdx]?.length ?? 0);
    let highlighted = '';
    if (docSearchQuery.trim()) {
      const rx = new RegExp(docSearchQuery.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
      highlighted = esc(srcText).replace(rx, m => `<mark>${m}</mark>`);
    } else if (docReadingMode === 'formatted' && off >= 0 && len > 0) {
      highlighted = `${esc(srcText.slice(0, off))}<mark>${esc(srcText.slice(off, off + len))}</mark>${esc(srcText.slice(off + len))}`;
    } else {
      highlighted = esc(srcText);
    }
    bodyHtml = docReadingMode === 'formatted'
      ? `<div class="reader-prose">${highlighted}</div>`
      : `<div class="reader-raw">${highlighted}</div>`;
  }

  return `
    <div class="eyebrow">Horizon / Archival source reader</div>
    <div class="workspace">
      <aside class="rail">
        <small>CITED &amp; RELATED RECORDS</small>
        ${docList.map(doc => `<button data-docid="${esc(doc.id)}" class="${doc.id === activeDocId ? 'active' : ''}">${esc(doc.id)}<br><small>${doc.spans.length} verified span(s)</small></button>`).join('')}
      </aside>
      <article class="reader-shell">
        <small>${esc((meta.detected_years || meta.years || []).join(', ') || 'Pre-2016')} · ${meta.o200k_tokens ? `${meta.o200k_tokens.toLocaleString('en-US')} tokens` : 'Original source'}</small>
        <h2 style="margin-top:4px">${esc(meta.title || activeDocId)}</h2>
        <div class="toolbar">
          <input id="doc-search" type="text" placeholder="Search within ${esc(activeDocId)}..." value="${esc(docSearchQuery)}">
          <button class="${docReadingMode === 'formatted' ? 'primary' : 'outline'}" id="mode-formatted">Formatted</button>
          <button class="${docReadingMode === 'raw' ? 'primary' : 'outline'}" id="mode-raw">Untouched source</button>
          <button class="outline" id="prev-span" ${spans.length < 2 ? 'disabled' : ''}>← Prev</button>
          <button class="outline" id="next-span" ${spans.length < 2 ? 'disabled' : ''}>Next (${spans.length ? `${activeSpanIdx + 1}/${spans.length}` : '0'}) →</button>
        </div>
        <div id="reader-body">${bodyHtml}</div>
      </article>
      <aside class="inspector">
        <small>SOURCE VERIFICATION</small>
        <h3 style="margin-top:4px">${esc(activeDocId)}</h3>
        <span class="${spans.length ? 'tag verified' : 'tag'}">${spans.length ? `${spans.length} exact verbatim span(s)` : 'Unannotated record'}</span>
        <p style="font-size:12px;word-break:break-all;margin-top:10px"><strong>SHA-256:</strong><br>${esc(meta.sha256 || 'N/A')}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin:10px 0">
          <button class="outline" id="copy-cit">Copy citation</button>
          ${meta.source_url ? `<a class="outline" style="padding:8px 12px;text-decoration:none;border-radius:6px" href="${esc(meta.source_url)}" target="_blank" rel="noopener">Archive ↗</a>` : ''}
        </div>
        ${copyFeedback ? `<small style="color:var(--green)">${esc(copyFeedback)}</small>` : ''}
        <hr>
        <small>MARGIN ANNOTATIONS</small>
        ${spans.map((s, i) => `<div class="margin-note"><strong>Span ${i + 1} (offset ${s.offset_norm}):</strong> "${esc((s.matched_text || '').slice(0, 90))}..."</div>`).join('') || '<p class="muted" style="font-size:12.5px">No verified model quotes attached to this record.</p>'}
      </aside>
    </div>`;
}

/* ---------------- 4. BENCHMARK LAB ---------------- */
function parseRatio(s) {
  const m = String(s || '').match(/(\d+)\s*\/\s*(\d+)/);
  return m ? [Number(m[1]), Number(m[2])] : [0, 1];
}

function buildScatterSvg(v2, v1Map) {
  const W = 520, H = 240, pad = 42;
  const pts = v2.map(r => {
    const v1r = v1Map[r.arm] || {};
    const tok = v1r.input_tokens || (r.arm === 'C_fullctx_compact_CD' ? 2387396 : 0);
    const [a, b] = parseRatio(r.dimension_matches_where_available);
    const acc = (a / b) * 100;
    const meta = armDisplay(r.arm);
    return { name: meta.name, savant: meta.savant, tok, acc };
  });
  const maxTok = 3000000;
  return `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto" role="img" aria-label="Dimension accuracy versus provider input tokens">
      <line x1="${pad}" y1="${H - pad}" x2="${W - 16}" y2="${H - pad}" stroke="#d9dfe1"/>
      <line x1="${pad}" y1="16" x2="${pad}" y2="${H - pad}" stroke="#d9dfe1"/>
      <text x="${W / 2}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#596975">Provider Input Tokens (0 → 3.0M)</text>
      <text x="14" y="${H / 2}" text-anchor="middle" font-size="10" fill="#596975" transform="rotate(-90 14 ${H / 2})">Dim Accuracy (%)</text>
      ${pts.map(p => {
        const cx = pad + (p.tok / maxTok) * (W - pad - 24);
        const cy = (H - pad) - ((p.acc - 40) / 50) * (H - pad - 24);
        return `<circle cx="${cx.toFixed(1)}" cy="${Math.max(22, Math.min(H - pad - 6, cy)).toFixed(1)}" r="6" fill="${p.savant ? '#c94d16' : '#477e9d'}" opacity="0.88"><title>${esc(p.name)}: ${p.acc.toFixed(1)}% @ ${p.tok.toLocaleString()} tokens</title></circle>`;
      }).join('')}
    </svg>`;
}

function benchmark() {
  const v2 = RECORDED.v2_benchmark || [];
  const v1 = RECORDED.v1_benchmark || [];
  const v1Map = Object.fromEntries(v1.map(r => [r.arm, r]));
  const held = RECORDED.heldout_results;
  const scale = RECORDED.scaling_results;
  const matrix = RECORDED.v2_per_case_matrix || [];

  let body = '';
  if (benchView === 'v2') {
    const blindV2 = v2.filter(r => armDisplay(r.arm).blind);
    const assistedV2 = v2.filter(r => !armDisplay(r.arm).blind);
    body = `
      <div class="chart-grid">
        <div class="chart-box">
          <h4>Epistemic Dimension Accuracy (/44)</h4>
          <div class="bars">${blindV2.map(r => { const [a, b] = parseRatio(r.dimension_matches_where_available); const d = armDisplay(r.arm); return `<div class="barrow"><span>${esc(d.name)}</span><div class="bar ${d.savant ? 'savant' : ''}"><i style="width:${(a / b) * 100}%"></i></div><b>${a}/${b}</b></div>`; }).join('')}</div>
          <small>Orange = Savant global-context approaches. Blues = competing baselines.</small>
        </div>
        <div class="chart-box">
          <h4>Accuracy vs. Inference Consumption</h4>
          ${buildScatterSvg(blindV2, v1Map)}
          <small>Hover points to inspect token consumption vs. 44-dimension accuracy.</small>
        </div>
      </div>
      <div class="scroll"><table><thead><tr><th>Approach</th><th>Status /8</th><th>Dimensions /44</th><th>False contradictions</th><th>Causal overclaims</th><th>Exact spans</th></tr></thead><tbody>
      ${blindV2.map(r => `<tr><td><strong>${esc(armDisplay(r.arm).name)}</strong></td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_matches_where_available)}</td><td>${r.false_contradictions_on_controls}</td><td>${r.individual_causation_overclaims}</td><td>${esc(r.quote_verified_exact_span)}</td></tr>`).join('')}
      </tbody></table></div>
      ${assistedV2.length ? `<h3>Non-Blind / Ground-Truth-Assisted Controls</h3><div class="scroll"><table><thead><tr><th>Control</th><th>Status /8</th><th>Dimensions /44</th><th>False contradictions</th><th>Causal overclaims</th><th>Exact spans</th></tr></thead><tbody>${assistedV2.map(r => `<tr><td>${esc(armDisplay(r.arm).name)}</td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_matches_where_available)}</td><td>${r.false_contradictions_on_controls}</td><td>${r.individual_causation_overclaims}</td><td>${esc(r.quote_verified_exact_span)}</td></tr>`).join('')}</tbody></table></div>` : ''}
      <details style="margin-top:12px"><summary style="cursor:pointer;font-size:13px;color:var(--muted)">Technical details &amp; raw experiment identifiers</summary><pre style="font-size:12px;overflow:auto">${esc(JSON.stringify(v2, null, 2))}</pre></details>`;
  } else if (benchView === 'v1') {
    body = `
      <p>Original v1 run metrics. Cumulative seconds reflect serial sum across chunk calls, not parallel wall-clock time.</p>
      <div class="scroll"><table><thead><tr><th>Approach</th><th>Calls</th><th>Input tokens</th><th>Output tokens</th><th>Cumulative (s)</th><th>Status /8</th><th>Verified quotes</th></tr></thead><tbody>
      ${v1.map(r => `<tr><td>${esc(armDisplay(r.arm).name)}</td><td>${r.calls}</td><td>${r.input_tokens.toLocaleString('en-US')}</td><td>${r.output_tokens.toLocaleString('en-US')}</td><td>${r.elapsed_s}</td><td>${esc(r.status_exact_match)}</td><td>${esc(r.quote_verified)}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'heldout' && held) {
    const rows = [held.heldout_fullctx_ABCD, held.heldout_retrieval_BCD].filter(Boolean);
    body = `
      <p>Independent 8-case held-out benchmark (439 docs, 2.10M tokens). On held-out cases, Full-Context Savant tied Retrieval on status (3/8) and trailed on dimensions (41.3% vs 52.2%), with 0 false contradictions and 100% verified spans.</p>
      <div class="scroll"><table><thead><tr><th>Approach</th><th>Status /8</th><th>Dimensions</th><th>False contradictions</th><th>Causal overclaims</th><th>Verified spans</th></tr></thead><tbody>
      ${rows.map(r => `<tr><td>${esc(r.arm)}</td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_accuracy)}</td><td>${r.false_contradictions}</td><td>${r.causation_overclaims}</td><td>${esc(r.quote_verified)}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'scaling' && scale) {
    body = `
      <p>Nested context scaling (500K → 3.09M provider input tokens) holding the 17 required dev docs fixed. Savant processed up to 3.09M tokens cleanly, with mild distraction above 1M when core evidence was already present.</p>
      <div class="bars">${scale.map(r => { const [a, b] = parseRatio(r.dimension_accuracy); return `<div class="barrow"><span>${esc(r.scale.toUpperCase())} (${(r.stageA_usage?.input_tokens / 1e6).toFixed(2)}M)</span><div class="bar savant"><i style="width:${(a / b) * 100}%"></i></div><b>${a}/${b}</b></div>`; }).join('')}</div>
      <div class="scroll"><table><thead><tr><th>Tier</th><th>Docs</th><th>Stage A Input Tokens</th><th>Stage A + C/D (s)</th><th>Status /8</th><th>Dimensions</th><th>Verified spans</th></tr></thead><tbody>
      ${scale.map(r => `<tr><td>${esc(r.scale)}</td><td>${r.docs}</td><td>${(r.stageA_usage?.input_tokens || 0).toLocaleString('en-US')}</td><td>${r.stageA_elapsed_s} + ${r.stageCD_elapsed_s}</td><td>${esc(r.derived_status_match)}</td><td>${esc(r.dimension_accuracy)}</td><td>${esc(r.quote_verified)}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'matrix') {
    const cids = Object.keys(CASE_META);
    body = `
      <p>Per-case v2 epistemic status matrix across evaluated arms.</p>
      <div class="scroll"><table><thead><tr><th>Approach</th>${cids.map(id => `<th>${CASE_META[id].code}</th>`).join('')}</tr></thead><tbody>
      ${matrix.map(m => `<tr><td>${esc(armDisplay(m.arm).name)}</td>${cids.map(id => { const c = m.cases[id]; return `<td><span class="${c?.ok ? 'tag verified' : 'tag'}">${esc(c?.predicted || '—')}</span></td>`; }).join('')}</tr>`).join('')}
      </tbody></table></div>`;
  }

  return `
    <div class="eyebrow">Methods / Benchmark laboratory</div>
    <h1>Reasoning benchmark.</h1>
    <div class="subtabs">
      <button class="${benchView === 'v2' ? 'active' : ''}" data-bview="v2">v2 Epistemic Rescore</button>
      <button class="${benchView === 'v1' ? 'active' : ''}" data-bview="v1">v1 Latency &amp; Tokens</button>
      <button class="${benchView === 'matrix' ? 'active' : ''}" data-bview="matrix">Per-Case Matrix</button>
      ${held ? `<button class="${benchView === 'heldout' ? 'active' : ''}" data-bview="heldout">Held-Out (2.10M)</button>` : ''}
      ${scale ? `<button class="${benchView === 'scaling' ? 'active' : ''}" data-bview="scaling">Scaling (500K–3.09M)</button>` : ''}
    </div>
    ${body}`;
}

/* ---------------- 5. PUBLICATION REPORT ---------------- */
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
      <h2>Executive findings</h2>
      <p>Contemporaneous operational records document software-related accounting discrepancies across Legacy Horizon (2008) and Horizon Online (2010). Similar symptoms do not prove identical underlying code defects, and individual financial causation remains unverified across the closed corpus.</p>
    </div>
    <div class="section">
      <h2>Findings by case</h2>
      <div class="scroll"><table><thead><tr><th>Case</th><th>Scope</th><th>Stage A</th><th>Stage C/D</th><th>Individual Causation</th></tr></thead><tbody>
      ${certs.map((c, i) => {
        const t = caseMeta(c, i);
        const scd = c.stage_cd_review;
        const caus = (scd && scd.dimensions?.individual_causation_established) || (c.individual_causation_proven ? 'SUPPORTED' : 'UNKNOWN');
        return `<tr><td><strong>${esc(t.code)}</strong> — ${esc(t.title)}</td><td>${esc(c.entity_and_software_version_scope)}</td><td>${esc(c.final_epistemic_status)}</td><td>${esc(scd ? scd.derived_status : '—')}</td><td>${esc(caus)}</td></tr>`;
      }).join('')}
      </tbody></table></div>
    </div>
    <div class="section">
      <h2>Methodology &amp; limitations</h2>
      <p>Deterministic verification checks document IDs, SHA-256 hashes, and exact verbatim span offsets separately from model semantic entailment. Absence from a closed corpus does not prove an event never occurred. This is a retrospective research demonstration, not a legal determination.</p>
      <div class="no-print" style="display:flex;gap:12px;flex-wrap:wrap">
        <button class="primary" id="export-md">Export Markdown report</button>
        <button class="outline" onclick="window.print()">Print report</button>
      </div>
    </div>`;
}

/* ---------------- 6. TWO-COLUMN NEW / LIVE INVESTIGATION ---------------- */
function newView() {
  let totalBytes = livePaste.length;
  for (const f of liveFilesList) totalBytes += f.size;
  const estTokens = Math.round(totalBytes / 4);
  const capPct = Math.min(100, (estTokens / 2500000) * 100);
  const ready = Boolean(liveKey.trim() && liveObjective.trim() && (liveFilesList.length > 0 || livePaste.trim()));

  return `
    <div class="eyebrow">Live investigation workspace</div>
    <h1>Start with the evidence.</h1>
    <div class="setup-grid">
      <div>
        <label>Investigation title<input id="live-title" type="text" value="${esc(liveTitle)}"></label>
        <label>Investigation objective<textarea id="live-obj" rows="3">${esc(liveObjective)}</textarea></label>
        <label>Import operational records (.txt, .md, .rst, .json, .csv)</label>
        <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="Drop files or click to select">
          <strong>Drag &amp; drop operational documents here</strong> or click to browse
          <input id="files" type="file" multiple accept=".txt,.md,.rst,.json,.csv,.log" style="display:none">
        </div>
        <div id="file-list">
          ${liveFilesList.map((f, i) => `<div class="file-pill"><span>${esc(f.name)} <small class="muted">(${(f.size / 1024).toFixed(1)} KB)</small></span><button class="outline" style="padding:3px 8px;font-size:12px" data-rmfile="${i}">Remove</button></div>`).join('')}
        </div>
        <label>Or paste operational record text<textarea id="live-paste" rows="5" placeholder="Paste contemporaneous incident, PEAK, or reconciliation text...">${esc(livePaste)}</textarea></label>
      </div>
      <aside class="inspector">
        <small>PIPELINE CONFIGURATION</small>
        <h3 style="margin-top:4px">Savant Stage A–D</h3>
        <p style="font-size:12.5px">Model: <code>subq-savant-1.4</code><br>Stages: Discovery → Span Verify → Adversarial Review → Adjudication</p>
        <hr>
        <small>CONTEXT ESTIMATE</small>
        <div style="font:22px var(--serif);margin:4px 0">${estTokens.toLocaleString('en-US')} <small>est. tokens</small></div>
        <div class="cap-bar"><i style="width:${capPct.toFixed(1)}%"></i></div>
        <small class="muted">${liveFilesList.length + (livePaste.trim() ? 1 : 0)} record(s) · 2.5M context capacity</small>
        <hr>
        <label style="font-size:12px">Private SubQ API Key (memory-only)<input id="live-key" type="password" value="${esc(liveKey)}" placeholder="sk-proj-..." autocomplete="off"></label>
        <div style="margin-bottom:10px"><span class="${ready ? 'tag verified' : 'tag amber'}">${ready ? 'Ready to investigate' : 'Awaiting key & evidence'}</span></div>
        <button class="primary" style="width:100%" id="live-start" ${ready && !liveRunning ? '' : 'disabled'}>${liveRunning ? `Running (${liveElapsed.toFixed(1)}s)...` : 'Start investigation'}</button>
        ${liveRunning ? `<button class="outline" style="width:100%;margin-top:8px" id="live-cancel">Cancel investigation</button>` : ''}
        ${LIVE_DATA ? `<button class="outline" style="width:100%;margin-top:8px" id="switch-recorded">Return to Recorded Horizon</button>` : ''}
        ${liveErrorMsg ? `<div class="notice" style="margin-top:10px">${esc(liveErrorMsg)}</div>` : ''}
        ${liveRunning ? `
          <ul class="stage-list">
            <li class="done">1. Document ingestion &amp; dedup</li>
            <li class="active">2. Global Savant reasoning (streaming...)</li>
            <li>3. Deterministic span verification</li>
            <li>4. Adversarial review &amp; adjudication</li>
          </ul>` : ''}
      </aside>
    </div>`;
}

const views = { overview, workspace, documents, benchmark, report, new: newView };

function render(v) {
  if (!RECORDED) return;
  if (!views[v]) v = 'overview';
  updateModeChrome();
  app.innerHTML = views[v]();
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.view === v));

  // Overview Atlas events
  const atlasSel = document.querySelector('#atlas-case-select');
  if (atlasSel) atlasSel.onchange = e => { atlasCaseFilter = Number(e.target.value); render('overview'); };
  const openWt = document.querySelector('#open-flagship-wt');
  if (openWt) openWt.onclick = () => { selectedCase = 0; workspaceTab = 'walkthrough'; navigate('workspace'); };

  const tip = document.querySelector('#atlas-tooltip');
  document.querySelectorAll('.atlas-rect').forEach(r => {
    r.onmouseenter = ev => {
      if (!tip) return;
      tip.style.display = 'block';
      tip.innerHTML = `<strong>${esc(r.dataset.atlasId)}</strong> · ${esc(r.dataset.atlasYears)}<br>${esc(r.dataset.atlasTitle)}<br><small>${esc(r.dataset.atlasType)} · ${Number(r.dataset.atlasTok).toLocaleString()} tokens</small>`;
    };
    r.onmousemove = ev => { if (tip) { tip.style.left = (ev.clientX + 12) + 'px'; tip.style.top = (ev.clientY + 12) + 'px'; } };
    r.onmouseleave = () => { if (tip) tip.style.display = 'none'; };
    r.onclick = () => { activeDocId = r.dataset.atlasId; activeSpanIdx = 0; ensureDocLoaded(activeDocId); };
  });

  // Workspace Canvas pan/zoom/filters
  const relF = document.querySelector('#rel-filter');
  if (relF) relF.onchange = e => { graphState.relFilter = e.target.value; render('workspace'); };
  const verF = document.querySelector('#ver-filter');
  if (verF) verF.onchange = e => { graphState.verFilter = e.target.value; render('workspace'); };
  const ctxB = document.querySelector('#g-ctx');
  if (ctxB) ctxB.onclick = () => { graphState.showContext = !graphState.showContext; render('workspace'); };
  const zIn = document.querySelector('#g-zoom-in');
  if (zIn) zIn.onclick = () => { graphState.zoom = Math.min(1.8, graphState.zoom + 0.15); render('workspace'); };
  const zOut = document.querySelector('#g-zoom-out');
  if (zOut) zOut.onclick = () => { graphState.zoom = Math.max(0.65, graphState.zoom - 0.15); render('workspace'); };
  const fitB = document.querySelector('#g-fit');
  if (fitB) fitB.onclick = () => { graphState.zoom = 1; graphState.panX = 0; graphState.panY = 0; render('workspace'); };
  const clrN = document.querySelector('#clear-gnode');
  if (clrN) clrN.onclick = () => { graphState.selectedNode = null; render('workspace'); };

  const stage = document.querySelector('#canvas-stage');
  if (stage) {
    let dragging = false, sx = 0, sy = 0;
    stage.onmousedown = e => { if (e.target.closest('.canvas-node')) return; dragging = true; sx = e.clientX - graphState.panX; sy = e.clientY - graphState.panY; };
    window.onmousemove = e => { if (!dragging) return; graphState.panX = e.clientX - sx; graphState.panY = e.clientY - sy; const vp = document.querySelector('#graph-viewport'); if (vp) vp.setAttribute('transform', `translate(${graphState.panX},${graphState.panY}) scale(${graphState.zoom})`); };
    window.onmouseup = () => { dragging = false; };
  }
  document.querySelectorAll('.canvas-node').forEach(g => {
    g.onclick = () => {
      const certs = activeDataset().certificates || [];
      const { nodes } = buildGraphDataForCase(certs[selectedCase], selectedCase);
      graphState.selectedNode = nodes.find(n => n.id === g.dataset.gnode) || null;
      render('workspace');
    };
  });

  // Walkthrough controls
  const wtPrev = document.querySelector('#wt-prev');
  const wtNext = document.querySelector('#wt-next');
  if (wtPrev) wtPrev.onclick = () => { wtStep = Math.max(0, wtStep - 1); render('workspace'); };
  if (wtNext) wtNext.onclick = () => { wtStep = Math.min(C1_WALKTHROUGH_STEPS.length - 1, wtStep + 1); render('workspace'); };

  // Document reader controls
  const mFmt = document.querySelector('#mode-formatted');
  const mRaw = document.querySelector('#mode-raw');
  if (mFmt) mFmt.onclick = () => { docReadingMode = 'formatted'; render('documents'); };
  if (mRaw) mRaw.onclick = () => { docReadingMode = 'raw'; render('documents'); };
  const copyB = document.querySelector('#copy-cit');
  if (copyB) copyB.onclick = () => { navigator.clipboard?.writeText(`${activeDocId} (SHA-256: ${activeDocData?.meta?.sha256 || 'N/A'})`); copyFeedback = 'Citation copied'; render('documents'); };
  const searchEl = document.querySelector('#doc-search');
  if (searchEl) searchEl.oninput = e => { docSearchQuery = e.target.value; render('documents'); };
  const prevSp = document.querySelector('#prev-span');
  const nextSp = document.querySelector('#next-span');
  const spans = (getCitedDocsForActiveDataset().find(x => x.id === activeDocId)?.spans) || [];
  if (prevSp) prevSp.onclick = () => { activeSpanIdx = (activeSpanIdx - 1 + spans.length) % spans.length; activeDocData._jumpOffset = -1; render('documents'); };
  if (nextSp) nextSp.onclick = () => { activeSpanIdx = (activeSpanIdx + 1) % spans.length; activeDocData._jumpOffset = -1; render('documents'); };

  // Report export
  const expBtn = document.querySelector('#export-md');
  if (expBtn) expBtn.onclick = () => {
    if (ACTIVE_MODE === 'recorded') window.location.href = '/api/export';
    else {
      const u = URL.createObjectURL(new Blob([JSON.stringify(LIVE_DATA, null, 2)], { type: 'application/json' }));
      const a = document.createElement('a'); a.href = u; a.download = 'blindspot-live-investigation.json'; a.click(); URL.revokeObjectURL(u);
    }
  };

  // New / Live investigation setup
  const dz = document.querySelector('#dropzone');
  const fIn = document.querySelector('#files');
  if (dz && fIn) {
    dz.onclick = () => fIn.click();
    dz.ondragover = e => { e.preventDefault(); dz.classList.add('drag'); };
    dz.ondragleave = () => dz.classList.remove('drag');
    dz.ondrop = e => { e.preventDefault(); dz.classList.remove('drag'); liveFilesList.push(...Array.from(e.dataTransfer.files)); render('new'); };
    fIn.onchange = () => { liveFilesList.push(...Array.from(fIn.files)); render('new'); };
  }
  const tIn = document.querySelector('#live-title');
  const oIn = document.querySelector('#live-obj');
  const pIn = document.querySelector('#live-paste');
  const kIn = document.querySelector('#live-key');
  if (tIn) tIn.oninput = e => { liveTitle = e.target.value; };
  if (oIn) oIn.oninput = e => { liveObjective = e.target.value; };
  if (pIn) pIn.oninput = e => { livePaste = e.target.value; render('new'); };
  if (kIn) kIn.oninput = e => { liveKey = e.target.value; const btn = document.querySelector('#live-start'); if (btn) btn.disabled = !(liveKey.trim() && liveObjective.trim() && (liveFilesList.length || livePaste.trim())); };

  const startBtn = document.querySelector('#live-start');
  const cancelBtn = document.querySelector('#live-cancel');
  if (startBtn) startBtn.onclick = async () => {
    liveErrorMsg = '';
    const docs = [];
    for (const f of liveFilesList) docs.push({ id: f.name, title: f.name, text: await f.text() });
    if (livePaste.trim()) docs.push({ id: 'PASTED_RECORD_01', title: liveTitle || 'Pasted Record', text: livePaste.trim() });
    liveController = new AbortController();
    liveRunning = true;
    liveElapsed = 0;
    const t0 = performance.now();
    liveTimerId = setInterval(() => { liveElapsed = (performance.now() - t0) / 1000; const b = document.querySelector('#live-start'); if (b) b.textContent = `Running (${liveElapsed.toFixed(1)}s)...`; }, 200);
    render('new');
    try {
      const resp = await fetch('/api/investigate/live', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: liveKey.trim(), objective: liveObjective.trim(), documents: docs }),
        signal: liveController.signal,
      });
      const out = await resp.json();
      if (!resp.ok) { liveErrorMsg = `Error: ${out.error || resp.status}`; return; }
      LIVE_DATA = out;
      ACTIVE_MODE = 'live';
      selectedCase = 0;
      workspaceTab = 'narrative';
      navigate('workspace');
    } catch (err) {
      liveErrorMsg = err.name === 'AbortError' ? 'Investigation cancelled by user.' : `Request failed: ${err.message}`;
    } finally {
      clearInterval(liveTimerId);
      liveRunning = false;
      liveController = null;
      if (ACTIVE_MODE !== 'live') render('new');
    }
  };
  if (cancelBtn) cancelBtn.onclick = () => { if (liveController) liveController.abort(); };
  const swBtn = document.querySelector('#switch-recorded');
  if (swBtn) swBtn.onclick = () => { ACTIVE_MODE = 'recorded'; selectedCase = 0; navigate('overview'); };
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
  if (b.dataset.case !== undefined) { selectedCase = Number(b.dataset.case); graphState.selectedNode = null; render('workspace'); }
  if (b.dataset.wtab) { workspaceTab = b.dataset.wtab; render('workspace'); }
  if (b.dataset.wt !== undefined) { wtStep = Number(b.dataset.wt); render('workspace'); }
  if (b.dataset.bview) { benchView = b.dataset.bview; render('benchmark'); }
  if (b.dataset.rmfile !== undefined) { liveFilesList.splice(Number(b.dataset.rmfile), 1); render('new'); }
  if (b.dataset.docid) {
    activeDocId = b.dataset.docid;
    activeSpanIdx = 0;
    copyFeedback = '';
    const off = b.dataset.offset !== undefined ? Number(b.dataset.offset) : -1;
    const len = b.dataset.len !== undefined ? Number(b.dataset.len) : 0;
    ensureDocLoaded(activeDocId, off, len);
  }
});

document.addEventListener('keydown', e => {
  if (location.hash.slice(1) === 'workspace' && workspaceTab === 'walkthrough') {
    if (e.key === 'ArrowRight' && wtStep < C1_WALKTHROUGH_STEPS.length - 1) { wtStep++; render('workspace'); }
    if (e.key === 'ArrowLeft' && wtStep > 0) { wtStep--; render('workspace'); }
  }
  if (e.key === 'Escape' && graphState.selectedNode) { graphState.selectedNode = null; render('workspace'); }
});

window.addEventListener('hashchange', () => render(location.hash.slice(1)));

(async () => {
  const resp = await fetch('/api/recorded');
  RECORDED = await resp.json();
  render(location.hash.slice(1) || 'overview');
})();
