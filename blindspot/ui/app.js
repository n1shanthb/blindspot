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
let wtPresentMode = false;
let wtMode = 'q007'; // 'q007' | 'c1'
let wtStep = 0; // 0..4 (Q007) or 0..6 (C1)
let graphState = { zoom: 1, panX: 0, panY: 0, relFilter: 'all', verFilter: 'all', showContext: true, selectedNode: null };
let activeDocId = 'POL00001313';
let activeDocData = null;
let docReadingMode = 'formatted'; // 'formatted' | 'raw'
let activeSpanIdx = 0;
let docSearchQuery = '';
let copyFeedback = '';
let benchView = 'discovery'; // 'discovery' | 'v2' | 'v1' | 'heldout' | 'scaling' | 'matrix'
let liveFilesList = [];
let liveTitle = 'Operational Evidence Audit';
let liveObjective = 'Audit whether the reported operational conclusion or discrepancy is independently supported, contradicted, unresolved, or lacks sufficient evidence across the supplied records.';
let livePaste = '';
let liveKey = '';
let liveJobId = null;
let liveStage = '';
let liveEvents = [];
let liveUsage = null;
let liveRunning = false;
let liveElapsed = 0;
let liveTimerId = null;
let liveErrorMsg = '';
let savedInvestigations = [];

const app = document.querySelector('#app');

function esc(s) {
  return String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function activeDataset() {
  return ACTIVE_MODE === 'live' && LIVE_DATA ? LIVE_DATA : RECORDED;
}

function caseMeta(c, idx) {
  if (ACTIVE_MODE === 'recorded' && CASE_META[c.case_id]) return CASE_META[c.case_id];
  return {
    code: c.case_id || `Case ${idx + 1}`,
    title: c.entity_and_software_version_scope || c.case_id || `Claim ${idx + 1}`,
    ver: c.entity_and_software_version_scope || 'Operational',
    year: c.relevant_time_interval || 'Unspecified',
  };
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
    const cs = LIVE_DATA.corpus_summary || {};
    badge.textContent = `Live · ${LIVE_DATA.status || 'completed'}`;
    badge.classList.add('live');
    foot.textContent = `Live Savant investigation (${LIVE_DATA.id}) · ${cs.accepted_count || 0} imported records · ${LIVE_DATA.elapsed_s || 0}s · local prototype`;
  } else {
    badge.textContent = 'Recorded Horizon';
    badge.classList.remove('live');
    const cs = RECORDED ? RECORDED.corpus_summary : {};
    foot.textContent = `Recorded Horizon research corpus · ${cs.frozen_doc_count || 434} pre-2016 records · not legal adjudication`;
  }
}

/* ---------------- 1. OVERVIEW + CHRONOLOGICAL EVIDENCE LANDSCAPE ---------------- */
function classifyDocMark(doc) {
  const t = String(doc.title || '').toUpperCase();
  if (t.includes('PEAK') || t.includes('KEL')) return 'incident';
  if (t.includes('CCN') || t.includes('SPEC') || t.includes('DESIGN') || t.includes('ARCHITECTURE')) return 'spec';
  return 'operational';
}

function buildOverviewAtlas() {
  const d = activeDataset();
  const docs = d.corpus_summary?.documents_all || d.corpus_summary?.documents_sample || [];
  const certs = d.certificates || [];
  const activeCert = certs[atlasCaseFilter] || certs[0];
  const citedQuotes = activeCert ? getQuotesForCase(activeCert) : [];
  const highlightedIds = new Set();
  const quoteByDoc = {};
  for (const q of citedQuotes) {
    if (q.doc_id && q.kind !== 'invalid_doc_id') {
      highlightedIds.add(q.doc_id);
      if (!quoteByDoc[q.doc_id]) quoteByDoc[q.doc_id] = q;
    }
  }

  const isRec = ACTIVE_MODE === 'recorded';
  const recYears = ['1999','2000','2001','2002','2003','2004','2005','2006','2007','2008','2009','2010','2011','2012','2013','2014','2015'];
  const detectedSet = new Set();
  for (const doc of docs) {
    for (const y of (doc.detected_years || doc.years || [])) detectedSet.add(String(y));
  }
  const years = isRec ? recYears : Array.from(detectedSet).sort();
  const hasUnknown = docs.some(x => {
    const ys = x.detected_years || x.years || [];
    return !ys.length || !years.includes(String(ys[0]));
  });
  const cols = hasUnknown ? [...years, 'Unknown'] : (years.length ? years : ['Unknown']);

  const topLabel = isRec ? 'FUJ' : 'Technical / Spec';
  const botLabel = isRec ? 'POL' : 'Operational / Audit';
  const isTopDoc = doc => isRec
    ? (doc.prefix === 'FUJ' || String(doc.id).startsWith('FUJ'))
    : ['SPEC', 'TECH', 'CTRL', 'SOP', 'POL', 'POLICY'].some(p => String(doc.id).toUpperCase().startsWith(p));

  const byColTop = Object.fromEntries(cols.map(y => [y, []]));
  const byColBot = Object.fromEntries(cols.map(y => [y, []]));
  for (const doc of docs) {
    const ys = doc.detected_years || doc.years || [];
    const yr = (ys.length && years.includes(String(ys[0]))) ? String(ys[0]) : 'Unknown';
    (isTopDoc(doc) ? byColTop[yr] : byColBot[yr]).push(doc);
  }

  const W = 1120, H = 356, xStart = 128, colW = (W - xStart - 18) / cols.length;
  const axisY = 178;
  const marks = [];
  const colLabels = [];
  const hiPoints = [];

  cols.forEach((yr, ci) => {
    const cx = xStart + ci * colW + colW / 2;
    const fujList = byColTop[yr] || [];
    const polList = byColBot[yr] || [];
    const total = fujList.length + polList.length;
    const isKeyYear = isRec && (yr === '2008' || yr === '2010');
    colLabels.push(`
      <line x1="${(xStart + ci * colW).toFixed(1)}" y1="22" x2="${(xStart + ci * colW).toFixed(1)}" y2="${H - 12}" stroke="#eef1f3" stroke-width="1"/>
      <text x="${cx.toFixed(1)}" y="${axisY + 4}" text-anchor="middle" font-size="${isKeyYear ? '11' : '10'}" font-weight="${isKeyYear ? '700' : '600'}" fill="${isKeyYear ? '#c94d16' : '#17283b'}">${yr === 'Unknown' ? 'Undated' : yr}</text>
      <text x="${cx.toFixed(1)}" y="16" text-anchor="middle" font-size="9.5" fill="#596975">${total}</text>
    `);

    const subCols = isRec ? 4 : Math.min(8, Math.max(4, Math.floor((colW - 14) / 12)));
    const placeStack = (list, dir) => {
      list.forEach((doc, idx) => {
        const sc = idx % subCols;
        const row = Math.floor(idx / subCols);
        const mx = xStart + ci * colW + 7 + sc * 11;
        const my = dir === 'up' ? (axisY - 22 - row * 10) : (axisY + 14 + row * 10);
        const isHi = highlightedIds.has(doc.id);
        const kind = classifyDocMark(doc);
        const baseFill = dir === 'up' ? (kind === 'spec' ? '#607d94' : '#477e9d') : '#7a8f9e';
        const fill = isHi ? '#c94d16' : baseFill;
        const cls = `atlas-mark ${highlightedIds.size ? (isHi ? 'focus' : 'dim') : ''}`;
        const rx = kind === 'incident' ? '4' : (kind === 'spec' ? '0' : '1.5');
        const w = isHi ? 10 : 8.5;
        const h = isHi ? 9 : 7.5;
        if (isHi) hiPoints.push({ x: mx + w / 2, y: my + h / 2, doc, yr });
        marks.push(`<rect class="${cls}" x="${mx.toFixed(1)}" y="${my.toFixed(1)}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" ${isHi ? 'stroke="#17283b" stroke-width="1.4"' : ''} data-atlas-id="${esc(doc.id)}" data-atlas-title="${esc(doc.title)}" data-atlas-years="${esc((doc.detected_years || doc.years || []).join(', ') || 'Unknown')}" data-atlas-tok="${doc.o200k_tokens || 0}" data-atlas-type="${dir === 'up' ? topLabel : botLabel}"/>`);
      });
    };
    placeStack(fujList, 'up');
    placeStack(polList, 'down');
  });

  const arcs = [];
  for (let i = 0; i < hiPoints.length - 1; i++) {
    const a = hiPoints[i], b = hiPoints[i + 1];
    const mx = (a.x + b.x) / 2;
    const goDown = a.y > axisY && b.y > axisY;
    const my = goDown ? (Math.max(a.y, b.y) + 52) : (Math.min(a.y, b.y) - 52);
    arcs.push(`<path d="M${a.x.toFixed(1)},${a.y.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}" fill="none" stroke="#c94d16" stroke-width="1.8" stroke-dasharray="4 3"/>`);
    if (i === 0) {
      const label = (isRec && atlasCaseFilter === 0) ? '2008 T80 ↔ 2010 HNG-X' : 'Verified link';
      const pillY = my - 10;
      arcs.push(`<rect x="${(mx - 62).toFixed(1)}" y="${pillY.toFixed(1)}" width="124" height="18" rx="9" fill="#fdfaf6" stroke="#c94d16" stroke-width="1"/>`);
      arcs.push(`<text x="${mx.toFixed(1)}" y="${(pillY + 12.5).toFixed(1)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#c94d16">${esc(label)}</text>`);
    }
  }

  const topCount = docs.filter(isTopDoc).length;
  const botCount = docs.length - topCount;

  const annoCards = hiPoints.slice(0, 3).map(hp => {
    const q = quoteByDoc[hp.doc.id];
    const excerpt = q ? (q.matched_text || q.quote || '') : hp.doc.title;
    return `
      <div class="atlas-anno-card" data-open-doc="${esc(hp.doc.id)}">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
          <strong style="color:var(--ink)">${esc(hp.doc.id)}</strong>
          <span class="tag amber">${esc(hp.yr)} · ${q && q.verified ? 'Verified span' : 'Cited'}</span>
        </div>
        <div class="muted" style="font-size:11.5px;margin-bottom:4px">${esc(hp.doc.title.slice(0, 72))}${hp.doc.title.length > 72 ? '…' : ''}</div>
        <div style="font-family:var(--serif);font-size:12.5px;color:var(--ink)">“${esc(excerpt.slice(0, 120))}${excerpt.length > 120 ? '…' : ''}”</div>
      </div>`;
  }).join('');

  return `
    <div class="atlas-wrap">
      <div class="atlas-head">
        <div>
          <strong style="font-family:var(--serif);font-size:19px">Chronological Evidence Landscape — ${docs.length} ${isRec ? 'Pre-2016 ' : ''}Records</strong>
          <div class="muted" style="font-size:12.5px">Stacked by actual earliest detected year. Select a finding to focus its cited records; click any mark to inspect.</div>
        </div>
        <div class="atlas-controls">
          ${certs.length ? `<select id="atlas-case-select" aria-label="Highlight finding in Evidence Atlas">
            ${certs.map((c, i) => `<option value="${i}" ${i === atlasCaseFilter ? 'selected' : ''}>${esc(caseMeta(c, i).code)}: ${esc(caseMeta(c, i).title)}</option>`).join('')}
          </select>` : ''}
        </div>
      </div>
      <div class="atlas-legend">
        <span><i class="swatch" style="background:#477e9d;border-radius:4px"></i>${esc(topLabel)} (${topCount})</span>
        <span><i class="swatch" style="background:#7a8f9e"></i>${esc(botLabel)} (${botCount})</span>
        <span><i class="swatch" style="background:#c94d16"></i>Cited in selected finding (${highlightedIds.size})</span>
      </div>
      <svg class="atlas-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Chronological Evidence Landscape">
        <text x="10" y="92" font-size="11" font-weight="700" fill="#17283b">${esc(topLabel)} (${topCount})</text>
        <text x="10" y="246" font-size="11" font-weight="700" fill="#17283b">${esc(botLabel)} (${botCount})</text>
        <line x1="120" y1="${axisY - 12}" x2="${W - 10}" y2="${axisY - 12}" stroke="#d9dfe1"/>
        <line x1="120" y1="${axisY + 10}" x2="${W - 10}" y2="${axisY + 10}" stroke="#d9dfe1"/>
        ${colLabels.join('')}
        ${marks.join('')}
        ${arcs.join('')}
      </svg>
      ${annoCards ? `<div class="atlas-annotations">${annoCards}</div>` : ''}
      <div class="fig-caption">
        <span>Figure 1. Actual yearly distribution across ${docs.length} deduplicated records${isRec ? ' (155 post-2015/litigation files excluded)' : ''}.</span>
        <span>Hover any mark for metadata · Click to open archival reader</span>
      </div>
    </div>
    <div id="atlas-tooltip" class="atlas-tooltip"></div>`;
}

function overview() {
  const d = activeDataset();
  const isRec = ACTIVE_MODE === 'recorded';
  const cs = d.corpus_summary || {};
  const u = d.run_usage || d.usage || {};
  const docCount = cs.frozen_doc_count || cs.accepted_count || 0;
  const tokRaw = u.input_tokens || cs.total_o200k_tokens || 0;
  const inTok = tokRaw >= 1e6 ? `${(tokRaw / 1e6).toFixed(2)}M` : `${(tokRaw / 1e3).toFixed(1)}K`;
  const certs = d.certificates || [];

  const timelineHtml = isRec
    ? `
      <div class="event"><b>2008</b><div>Legacy Horizon (T80)</div><small>POL00001313 · Known software problem PC0153498 (+186.73)</small></div>
      <div class="event"><b>2010</b><div>Horizon Online (HNG-X 01.00)</div><small>POL00028898 · Rollover defect KEL wrightm33145J (23.97)</small></div>
      <div class="event"><b>Review</b><div>Adversarial adjudication</div><small>Recurring symptoms verified; identical defect &amp; individual causation unknown</small></div>`
    : (certs.slice(0, 3).map((c, i) => {
        const m = caseMeta(c, i);
        const st = (c.stage_cd_review && c.stage_cd_review.derived_status) || c.final_epistemic_status || 'UNKNOWN';
        return `<div class="event"><b>${esc(m.year)}</b><div>${esc(m.code)} · ${esc(st)}</div><small>${esc((c.claim_under_investigation || '').slice(0, 110))}</small></div>`;
      }).join('') || `<div class="event"><b>${esc(d.status || 'Audit')}</b><div>${esc(d.title || 'Live Investigation')}</div><small>${esc(d.executive_summary || '')}</small></div>`);

  return `
    <div class="eyebrow">
      ${isRec ? 'Horizon investigation · 1999–2015 · Recorded research case' : `Live Investigation · ${esc(d.id || '')} · ${esc(d.status || 'completed')}`}
      <span class="savant-pill"><i></i>Powered by Savant</span>
    </div>
    <div class="hero">
      <div>
        <h1>${isRec ? 'How the evidence connects across 2008 and 2010.' : esc(d.title || 'Live Operational Investigation')}</h1>
        <p>${isRec
          ? `Blindspot ingests entire operational archives in one ${inTok}-token Savant context pass, locating rare cross-year evidence while rejecting unsupported causal leaps.`
          : esc(d.executive_summary || d.objective || '')}</p>
        <div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:12px">
          <button class="primary" data-view="workspace">Explore the investigation →</button>
          ${isRec ? `<button class="outline" id="open-q007-wt">Launch Q007 guided walkthrough</button><button class="outline" id="open-flagship-wt">Launch C1 guided walkthrough</button>` : `<button class="outline" data-view="report">Open investigation report →</button>`}
        </div>
      </div>
      <aside class="stats">
        <div class="stat"><b>${docCount}</b><small>${isRec ? 'Screened pre-2016 records' : 'Deduplicated records'}</small></div>
        <div class="stat"><b>${inTok}</b><small>${u.input_tokens ? 'Provider-reported input tokens' : 'Estimated o200k tokens'}</small></div>
        <div class="stat"><b>${certs.length}</b><small>Investigated claims</small></div>
      </aside>
    </div>
    ${buildOverviewAtlas()}
    <div class="section">
      <h2>Key finding &amp; chronological framing</h2>
      <div class="timeline">${timelineHtml}</div>
    </div>`;
}

/* ---------------- 2. WORKSPACE: ARTIFACT GRAPH + SPLIT WALKTHROUGH + 7D CERT ---------------- */
function buildGraphDataForCase(c, idx) {
  const meta = caseMeta(c, idx);
  const quotes = getQuotesForCase(c);
  const scd = c.stage_cd_review;
  const predStatus = (scd && scd.derived_status) || c.final_epistemic_status || 'UNKNOWN';
  const supCount = (c.supporting_evidence || []).length;
  const conCount = (c.contradictory_evidence || []).length;

  const docMap = {};
  for (const dm of (activeDataset().corpus_summary?.documents_all || [])) docMap[dm.id] = dm;

  const nodes = [];
  const edges = [];

  if (idx === 0 && ACTIVE_MODE === 'recorded') {
    // Deliberate left-to-right chronological composition for Flagship C1
    const q08 = quotes.find(q => q.doc_id === 'POL00001313') || {};
    const q10 = quotes.find(q => q.doc_id === 'POL00028898') || {};

    nodes.push({
      id: 'POL00001313', x: 12, y: 16, w: 214, h: 158,
      type: 'Source Document', cls: 'node-doc', ver: 'Legacy Horizon',
      title: 'Branch 106129 Trading Position PEAK',
      date: 'Feb 2008', docId: 'POL00001313',
      excerpt: q08.matched_text || 'known software problem (PC0153498) which causes a non-zero trading position (+186.73)',
      verified: !!q08.verified, rel: 'documented',
    });
    nodes.push({
      id: 'TECH_T80', x: 12, y: 204, w: 214, h: 146,
      type: 'Technical Incident', cls: 'node-tech', ver: 'Legacy Horizon',
      title: 'Known Software Problem PC0153498',
      date: 'Legacy Horizon T80', docId: 'POL00001313',
      excerpt: 'Causes non-zero trading position, receipts & payments mismatch, and incorrect discrepancy. Closed as Advice after Investigation.',
      rel: 'contextual',
    });
    nodes.push({
      id: 'CLAIM', x: 256, y: 28, w: 228, h: 168,
      type: 'Investigated Claim', cls: 'node-claim', ver: meta.ver,
      title: meta.title,
      date: `Assessment: ${predStatus}`, docId: null,
      excerpt: `${c.claim_under_investigation} (${supCount} supporting · ${conCount} contradictory entries)`,
      rel: 'claim',
    });
    nodes.push({
      id: 'HYP_CONTINUITY', x: 244, y: 236, w: 252, h: 112,
      type: 'Unresolved Relationship', cls: 'node-unresolved', ver: 'Both',
      title: 'Identical underlying code defect?',
      date: 'Missing code audit', docId: null,
      excerpt: 'Similar rollover & RPM symptoms across T80 (2008) and HNG-X (2010) do not prove an identical underlying code defect.',
      rel: 'hypothesis',
    });
    nodes.push({
      id: 'HYP_CAUSATION', x: 244, y: 404, w: 252, h: 112,
      type: 'Unresolved Relationship', cls: 'node-unresolved', ver: 'Both',
      title: 'Individual financial causation?',
      date: 'Causation: UNKNOWN', docId: null,
      excerpt: 'PEAK attribution does not replace independent branch-ledger or ARQ audit reconstruction.',
      rel: 'hypothesis',
    });
    nodes.push({
      id: 'POL00028898', x: 514, y: 16, w: 216, h: 158,
      type: 'Source Document', cls: 'node-doc', ver: 'Horizon Online',
      title: 'FAD 138824 Rollover Discrepancy PEAK',
      date: 'Sep 2010', docId: 'POL00028898',
      excerpt: q10.matched_text || 'Known problem with use of the Cancel button during stock unit rollover; branch accounts will need to be corrected.',
      verified: !!q10.verified, rel: 'documented',
    });
    nodes.push({
      id: 'TECH_HNGX', x: 514, y: 204, w: 216, h: 146,
      type: 'Technical Incident', cls: 'node-tech', ver: 'Horizon Online',
      title: 'Rollover Defect KEL wrightm33145J',
      date: 'HNG-X 01.00', docId: 'POL00028898',
      excerpt: 'PEAK PC0204765 (MSG31318) links Cancel-button rollover bug to 23.97 discrepancy; requires branch account correction.',
      rel: 'contextual',
    });

    edges.push({ from: 'POL00001313', to: 'CLAIM', kind: 'documented', label: 'Documents software discrepancy' });
    edges.push({ from: 'POL00028898', to: 'CLAIM', kind: 'documented', label: 'Reports accounting correction' });
    edges.push({ from: 'POL00001313', to: 'TECH_T80', kind: 'contextual', label: 'Cites PC0153498' });
    edges.push({ from: 'POL00028898', to: 'TECH_HNGX', kind: 'contextual', label: 'Cites wrightm33145J' });
    edges.push({ from: 'TECH_T80', to: 'TECH_HNGX', kind: 'contextual', label: 'Similar symptoms' });
    edges.push({ from: 'CLAIM', to: 'HYP_CONTINUITY', kind: 'hypothesis', label: 'Continuity unproven' });
    edges.push({ from: 'CLAIM', to: 'HYP_CAUSATION', kind: 'hypothesis', label: 'Causation not established' });
    return { nodes, edges };
  }

  // General chronological / left-right artifact layout for other cases & live mode
  nodes.push({
    id: 'CLAIM', x: 256, y: 28, w: 228, h: 168,
    type: 'Investigated Claim', cls: 'node-claim', ver: meta.ver,
    title: meta.title, date: `Assessment: ${predStatus}`, docId: null,
    excerpt: `${c.claim_under_investigation} (${supCount} supporting · ${conCount} contradictory)`,
    rel: 'claim',
  });

  const seenDocs = new Set();
  const docEntries = [];
  for (const q of quotes) {
    if (q.doc_id && q.kind !== 'invalid_doc_id' && !seenDocs.has(q.doc_id)) {
      seenDocs.add(q.doc_id);
      docEntries.push(q);
    }
  }
  docEntries.slice(0, 4).forEach((q, i) => {
    const isRight = i % 2 === 1;
    const row = Math.floor(i / 2);
    const x = isRight ? 514 : 12;
    const y = 16 + row * 190;
    const dm = docMap[q.doc_id];
    const isFuj = String(q.doc_id).startsWith('FUJ');
    const isContra = predStatus === 'CONTRADICTED';
    const rawTitle = dm ? dm.title.replace(/^[A-Z]+\d+\s*-\s*/, '') : q.doc_id;
    nodes.push({
      id: q.doc_id, x, y, w: 216, h: 166,
      type: isFuj ? 'Technical Incident' : 'Source Document',
      cls: isFuj ? 'node-tech' : 'node-doc',
      ver: ACTIVE_MODE === 'recorded' ? (String(q.quote || q.matched_text || '').includes('HNG-X') ? 'Horizon Online' : 'Legacy Horizon') : meta.ver,
      title: rawTitle.length > 54 ? rawTitle.slice(0, 52).trim() + '…' : rawTitle,
      date: (dm && dm.detected_years && dm.detected_years.join(', ')) || meta.year,
      docId: q.doc_id,
      excerpt: q.matched_text || q.quote || 'Cited contemporaneous record',
      verified: !!q.verified,
      rel: isContra ? 'contradictory' : 'documented',
    });
    edges.push({
      from: q.doc_id, to: 'CLAIM',
      kind: isContra ? 'contradictory' : 'documented',
      label: q.verified ? (isContra ? 'Contradicts claim' : 'Verified supporting span') : 'Model citation',
    });
  });

  if (graphState.showContext) {
    nodes.push({
      id: 'CTX_SCOPE', x: 244, y: 246, w: 252, h: 120,
      type: 'Unresolved Relationship', cls: 'node-unresolved', ver: meta.ver,
      title: 'Scope & Epistemic Boundary', date: meta.year, docId: null,
      excerpt: `${c.entity_and_software_version_scope || meta.ver} · Individual financial causation remains ${((scd && scd.dimensions?.individual_causation_established) || 'UNKNOWN').toUpperCase()}.`,
      rel: 'contextual',
    });
    edges.push({ from: 'CLAIM', to: 'CTX_SCOPE', kind: 'contextual', label: 'Version & causation scope' });
  }
  return { nodes, edges };
}

function renderEvidenceCanvas(c, idx) {
  const { nodes, edges } = buildGraphDataForCase(c, idx);
  const filteredNodes = nodes.filter(n => {
    if (n.id === 'CLAIM') return true;
    if (graphState.relFilter !== 'all' && n.rel !== graphState.relFilter) return false;
    if (graphState.verFilter !== 'all' && n.ver !== 'Both' && n.ver !== graphState.verFilter) return false;
    if (!graphState.showContext && n.rel === 'contextual') return false;
    return true;
  });
  const keepIds = new Set(filteredNodes.map(n => n.id));
  const filteredEdges = edges.filter(e => keepIds.has(e.from) && keepIds.has(e.to));
  const nodeById = Object.fromEntries(filteredNodes.map(n => [n.id, n]));

  const edgeStyle = k => {
    if (k === 'contradictory') return 'stroke="#c94d16" stroke-width="2.2"';
    if (k === 'documented') return 'stroke="#477e9d" stroke-width="2.2"';
    if (k === 'hypothesis') return 'stroke="#c94d16" stroke-width="1.8" stroke-dasharray="5 4"';
    return 'stroke="#9aa8b4" stroke-width="1.5"';
  };

  const docIcon = `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M3 2h7l3 3v9H3z"/><path d="M10 2v3h3"/></svg>`;

  return `
    <div class="canvas-shell">
      <div class="canvas-toolbar">
        <select id="rel-filter" aria-label="Filter by relationship type">
          <option value="all" ${graphState.relFilter === 'all' ? 'selected' : ''}>All relationships</option>
          <option value="documented" ${graphState.relFilter === 'documented' ? 'selected' : ''}>Documented (solid blue)</option>
          <option value="contradictory" ${graphState.relFilter === 'contradictory' ? 'selected' : ''}>Contradictory (orange)</option>
          <option value="hypothesis" ${graphState.relFilter === 'hypothesis' ? 'selected' : ''}>Unresolved / Hypothesis (dashed)</option>
          <option value="contextual" ${graphState.relFilter === 'contextual' ? 'selected' : ''}>Technical &amp; Scope (neutral)</option>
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
        <div class="graph-viewport" id="graph-viewport" style="transform:translate(${graphState.panX}px,${graphState.panY}px) scale(${graphState.zoom})">
          <svg class="graph-edges" viewBox="0 0 740 545">
            ${filteredEdges.map(e => {
              const a = nodeById[e.from], b = nodeById[e.to];
              const x1 = a.x + a.w / 2, y1 = a.y + a.h / 2;
              const x2 = b.x + b.w / 2, y2 = b.y + b.h / 2;
              const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
              const cx = mx, cy = Math.abs(x1 - x2) > 120 ? my - 22 : my;
              const lblW = Math.max(90, e.label.length * 5.6 + 14);
              return `
                <path d="M${x1},${y1} Q${cx},${cy} ${x2},${y2}" fill="none" ${edgeStyle(e.kind)}/>
                <rect x="${(cx - lblW / 2).toFixed(1)}" y="${(cy - 9).toFixed(1)}" width="${lblW.toFixed(1)}" height="18" rx="9" fill="#fdfaf6" stroke="#d9dfe1" stroke-width="1"/>
                <text x="${cx.toFixed(1)}" y="${(cy + 3.5).toFixed(1)}" text-anchor="middle" class="edge-pill">${esc(e.label)}</text>`;
            }).join('')}
          </svg>
          ${filteredNodes.map(n => {
            const sel = graphState.selectedNode?.id === n.id;
            const excerpt = n.excerpt.length > 105 ? n.excerpt.slice(0, 102).trim() + '…' : n.excerpt;
            return `
              <div class="node-artifact canvas-node ${n.cls} ${sel ? 'selected' : ''}" data-gnode="${esc(n.id)}" style="left:${n.x}px;top:${n.y}px;width:${n.w}px">
                <div class="node-head">
                  <span style="display:inline-flex;align-items:center;gap:4px">${n.docId ? docIcon : ''}${esc(n.type)}</span>
                  <span>${esc(n.date || '')}</span>
                </div>
                <div class="node-title">${esc(n.title)}</div>
                <div class="node-excerpt">${esc(excerpt)}</div>
                <div class="node-meta">
                  <span>${esc(n.docId || n.ver || '')}</span>
                  <span>${n.verified ? '<b style="color:var(--green)">Verified</b>' : (n.docId ? 'Cited' : 'Boundary')}</span>
                </div>
              </div>`;
          }).join('')}
        </div>
      </div>
    </div>`;
}

const C1_WALKTHROUGH_STEPS = [
  {
    ch: 'Chapter 1 · The discrepancy',
    title: 'Two unexplained trading position discrepancies, two years apart',
    body: 'Operational records report unexplained non-zero trading positions at Branch 106129 (+186.73 in Feb 2008) and FAD 138824 (23.97 in Sep 2010). The core investigative question: are these explained solely by branch/user error, or do contemporaneous technical records document software defects?',
    takeaway: 'Comparing isolated incidents across a 434-record corpus requires connecting Legacy Horizon (T80) and Horizon Online (HNG-X).',
  },
  {
    ch: 'Chapter 2 · The 2008 record',
    title: 'Legacy Horizon T80 links Branch 106129 to PC0153498',
    body: 'PEAK PC0154358 in POL00001313 records that Branch 106129 appears to have been affected by a known software problem (PC0153498), updates the defect cause to 14: Development - Code, and closes the call as Advice after Investigation.',
    takeaway: 'The 2008 record directly contradicts a user-error-only explanation.',
    doc: 'POL00001313',
  },
  {
    ch: 'Chapter 3 · The 2010 record',
    title: 'Horizon Online HNG-X 01.00 documents rollover bug & account correction',
    body: 'PEAK PC0204765 in POL00028898 documents MSG31318 on office rollover, notes prior call PC0204537 was closed without investigation, cites KEL wrightm33145J (Cancel button during stock unit rollover), and states that branch accounts will need to be corrected.',
    takeaway: 'Both 2008 and 2010 records document software-related accounting discrepancies.',
    doc: 'POL00028898',
  },
  {
    ch: 'Chapter 4 · Connect the evidence',
    title: 'Shared accounting symptoms across two releases — with strict limits',
    body: 'Bringing POL00001313 (2008) and POL00028898 (2010) into one canvas reveals recurring non-zero trading position symptoms across T80 and HNG-X 01.00, while keeping their distinct defect identifiers separate.',
    takeaway: 'Recurring symptoms are documented; identical underlying code root cause is not assumed.',
  },
  {
    ch: 'Chapter 5 · What context compression lost',
    title: 'Audited trace: Full-Context Savant vs Original Map-Reduce (Arm C)',
    body: 'In the audited C1 trace, original chunk-wise Map-Reduce preserved 14 chunk mentions but omitted +186.73 (Chunk 0) and 23.97 + the account-correction directive (Chunk 4), while 5 chunks emitted NONE absence statements — causing the reducer to falsely conclude INSUFFICIENT_CORPUS.',
    takeaway: 'Global 2.26M-token context preserved the exact cross-document evidence without lossy intermediate compression.',
  },
  {
    ch: 'Chapter 6 · Evidence assessment',
    title: 'Supported technical findings alongside explicit epistemic boundaries',
    body: 'Under Blindspot’s 7-dimensional epistemic framework, software defect existence, potential accounting impact, and actual accounting impact are SUPPORTED — contradicting user-error-only claims.',
    takeaway: 'Verified verbatim spans ground every supported dimension.',
  },
  {
    ch: 'Chapter 7 · What remains unknown',
    title: 'Defect continuity and individual financial causation remain unproven',
    body: 'Contemporaneous PEAK records do not prove that T80 (PC0153498) and HNG-X (wrightm33145J) share the exact same underlying code bug, nor do they establish individual branch-ledger causation without independent ARQ/audit reconstruction.',
    takeaway: 'Blindspot refuses unsupported causal leaps (INDIVIDUAL_CAUSATION_ESTABLISHED = UNKNOWN).',
  },
];

function renderWalkthroughVisual(stepIdx) {
  const audit = (RECORDED && RECORDED.c1_flagship_audit) || {};
  const armA = audit.arm_A_C1 || {};
  const armCRed = audit.arm_C_reduce_C1 || {};
  const mapMentions = audit.arm_C_map_mentions_of_POL00001313_or_POL00028898 || [];

  if (stepIdx === 0) {
    return `
      <div class="wt-trace-grid">
        <div class="wt-trace-col">
          <span class="tag blue-tag">Feb 2008 · Legacy Horizon T80</span>
          <h4 style="margin:8px 0 4px">Branch 106129</h4>
          <div style="font:24px var(--serif);color:var(--orange);margin:4px 0">+186.73</div>
          <p class="muted" style="margin:0;font-size:12px">Non-zero trading position &amp; receipts/payments mismatch reported in PEAK PC0154358.</p>
        </div>
        <div class="wt-trace-col">
          <span class="tag blue-tag">Sep 2010 · Horizon Online HNG-X 01.00</span>
          <h4 style="margin:8px 0 4px">FAD 138824</h4>
          <div style="font:24px var(--serif);color:var(--orange);margin:4px 0">23.97</div>
          <p class="muted" style="margin:0;font-size:12px">Discrepancy after office rollover (MSG31318) following prior closed call PC0204537.</p>
        </div>
      </div>`;
  }
  if (stepIdx === 1) {
    return `
      <div class="wt-trace-col" style="border-left:3px solid var(--blue)">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <strong>POL00001313 · PEAK PC0154358 (18-Feb-2008)</strong>
          <span class="tag verified">Verified Span</span>
        </div>
        <p style="font-family:var(--serif);font-size:14.5px;line-height:1.65">
          "Branch 106129 ... <mark>Trading position: +186.73</mark> ... appears to have been affected by a <mark>known software problem (PC0153498)</mark> which causes a non-zero trading position, a receipts and payments mismatch and an incorrect discrepancy."
        </p>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px">
          <small>Defect cause: 14: Development - Code · Advice after Investigation</small>
          <button class="outline" style="padding:4px 9px;font-size:12px" data-docid="POL00001313">Open in reader →</button>
        </div>
      </div>`;
  }
  if (stepIdx === 2) {
    return `
      <div class="wt-trace-col" style="border-left:3px solid var(--orange)">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <strong>POL00028898 · PEAK PC0204765 (Sep 2010)</strong>
          <span class="tag verified">Verified Span</span>
        </div>
        <p style="font-family:var(--serif);font-size:14.5px;line-height:1.65">
          "...<mark>there is a known problem with the use of the Cancel button during stock unit rollover.</mark> ... <mark>the branch accounts will need to be corrected.</mark>"
        </p>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px">
          <small>Cites KEL wrightm33145J · HNG-X 01.00</small>
          <button class="outline" style="padding:4px 9px;font-size:12px" data-docid="POL00028898">Open in reader →</button>
        </div>
      </div>`;
  }
  if (stepIdx === 3) {
    return `
      <svg viewBox="0 0 460 190" style="width:100%;height:auto;background:#fff;border:1px solid var(--line);border-radius:4px">
        <rect x="16" y="24" width="160" height="68" rx="5" fill="#e4edf2" stroke="#477e9d"/>
        <text x="96" y="48" text-anchor="middle" font-size="11" font-weight="700" fill="#17283b">2008 · POL00001313</text>
        <text x="96" y="66" text-anchor="middle" font-size="10" fill="#596975">T80 · PC0153498 (+186.73)</text>
        <rect x="284" y="24" width="160" height="68" rx="5" fill="#f8efe6" stroke="#c94d16"/>
        <text x="364" y="48" text-anchor="middle" font-size="11" font-weight="700" fill="#17283b">2010 · POL00028898</text>
        <text x="364" y="66" text-anchor="middle" font-size="10" fill="#596975">HNG-X · wrightm33145J (23.97)</text>
        <path d="M176,58 Q230,22 284,58" fill="none" stroke="#477e9d" stroke-width="2"/>
        <text x="230" y="34" text-anchor="middle" font-size="9.5" font-weight="700" fill="#477e9d">Similar RPM / rollover symptoms</text>
        <rect x="115" y="122" width="230" height="46" rx="5" fill="#fcf7f2" stroke="#c94d16" stroke-dasharray="4 3"/>
        <text x="230" y="142" text-anchor="middle" font-size="10.5" font-weight="700" fill="#17283b">Same underlying code defect?</text>
        <text x="230" y="158" text-anchor="middle" font-size="9.5" fill="#596975">Not proven by symptom overlap alone</text>
      </svg>`;
  }
  if (stepIdx === 4) {
    const missingList = (armCRed.missing_evidence || []).map(m => `<li>${esc(m)}</li>`).join('');
    return `
      <div class="wt-trace-grid">
        <div class="wt-trace-col" style="border-top:3px solid var(--orange)">
          <span class="tag amber">Full-Context Savant (Arm A)</span>
          <div style="margin:8px 0"><strong>Status:</strong> <span class="tag warn">${esc(armA.final_epistemic_status || 'CONTRADICTED')}</span></div>
          <p class="muted" style="font-size:12px">Read all 434 records (2.26M tokens) together; retained +186.73, 23.97, PC0153498, KEL wrightm33145J, and branch account correction.</p>
        </div>
        <div class="wt-trace-col" style="border-top:3px solid var(--blue)">
          <span class="tag blue-tag">Original Map-Reduce (Arm C)</span>
          <div style="margin:8px 0"><strong>Status:</strong> <span class="tag warn">${esc(armCRed.final_epistemic_status || 'INSUFFICIENT_CORPUS')}</span></div>
          <p class="muted" style="font-size:12px">Processed ${mapMentions.length} mentions across chunks, omitted amounts/directives, and aggregated local absence into false missing-evidence claims:</p>
          <ul class="clean" style="font-size:11.5px;margin:4px 0">${missingList}</ul>
        </div>
      </div>`;
  }
  if (stepIdx === 5) {
    return `
      <div class="wt-trace-col">
        <strong style="display:block;margin-bottom:10px">Audited 7-Dimensional Epistemic Profile (C1)</strong>
        <div style="display:grid;grid-template-columns:1fr auto;gap:8px;font-size:12.5px">
          <span>Software defect established</span><span class="tag verified">SUPPORTED</span>
          <span>Potential accounting impact</span><span class="tag verified">SUPPORTED</span>
          <span>Actual accounting impact</span><span class="tag verified">SUPPORTED</span>
          <span>Control documented / operated</span><span class="tag">NOT_APPLICABLE</span>
          <span>Individual causation established</span><span class="tag amber">UNKNOWN</span>
          <span>Evidence sufficiency</span><span class="tag verified">SUPPORTED</span>
        </div>
      </div>`;
  }
  return `
    <div class="wt-trace-grid">
      <div class="wt-trace-col" style="border:1.5px dashed var(--orange)">
        <span class="tag amber">Unproven Boundary 1</span>
        <h4 style="margin:8px 0 4px">Code Continuity</h4>
        <p class="muted" style="font-size:12px;margin:0">PC0153498 (T80) and KEL wrightm33145J (HNG-X) exhibit similar accounting symptoms, but closed PEAK logs do not prove an identical code defect.</p>
      </div>
      <div class="wt-trace-col" style="border:1.5px dashed var(--orange)">
        <span class="tag amber">Unproven Boundary 2</span>
        <h4 style="margin:8px 0 4px">Individual Causation</h4>
        <p class="muted" style="font-size:12px;margin:0">INDIVIDUAL_CAUSATION_ESTABLISHED remains UNKNOWN without independent branch-ledger and ARQ transaction audit reconstruction.</p>
      </div>
    </div>`;
}

const Q007_WALKTHROUGH_STEPS = [
  {
    ch: 'Chapter 1 · The Question (Q007)',
    title: 'Does a TPS correction delivery log establish financial integrity?',
    body: 'Question Q007 asks a reviewer to trace Transaction Processing System (TPS) correction delivery and escalation and distinguish them from financial-integrity verification. Inside the 434-record (2.2M-token) corpus, one 2005 Fujitsu specification (FUJ00001967, CS/PRO/111 v5.0) holds all three required passages.',
    takeaway: 'Full Context recovered 3/3 required passages from FUJ00001967. Adaptive Retrieval (54 records) recovered 0/3.',
  },
  {
    ch: 'Chapter 2 · Passage 1 (D031-P014)',
    title: 'Delivery: Daily corrections file and load log',
    body: 'Under release S80, Post Office Ltd forwards daily transaction corrections from POLFS to Fujitsu for onward transmission to branches. A daily file is received and a load log records how many corrections loaded into TPS.',
    takeaway: 'Establishes the daily correction delivery mechanism and load logging — not whether branch accounts balance.',
  },
  {
    ch: 'Chapter 3 · Passage 2 (D031-P015)',
    title: 'Escalation: Day J Service Level Target & BIM reporting',
    body: 'If any transaction corrections cannot be delivered to an individual branch, Fujitsu Management Support Unit (MSU) must raise a Business Incident Management (BIM) report to POL Finance under the Day J Service Level Target.',
    takeaway: 'Establishes exception escalation for undelivered corrections — still not financial-integrity verification.',
  },
  {
    ch: 'Chapter 4 · Passage 3 (D031-P012)',
    title: 'Verification limit: Do not use POLMIS to verify financial integrity',
    body: 'The same specification explicitly warns that there is no formal reconciliation produced between the POLFS and POLMIS transaction streams. POLMIS must therefore not be used to verify financial integrity; Post Office Ltd must use the TPS Report Set and POLFS instead.',
    takeaway: 'Keeping all three passages together prevents equating a delivery/escalation log with independent financial verification.',
  },
  {
    ch: 'Chapter 5 · Adaptive Retrieval Miss & Open Limits',
    title: 'Why retrieval missed 0/3 — and what neither arm can automate',
    body: 'Adaptive retrieval’s 54-record selection cited 23 passages across three other documents (FUJ00090327, an earlier spec FUJ00001627, and ICL Pathway POL00043734) and missed FUJ00001967 completely. Yet even with 3/3 passages found, both arms matched 0/13 registered directed typed relationships and 0/8 complete chains in reconciliation replay.',
    takeaway: 'Blindspot surfaces the primary source passages for human review; automated relationship chaining remains an open problem (0/13).',
  },
];

function renderQ007WalkthroughVisual(stepIdx) {
  const ed = (RECORDED && RECORDED.evidence_discovery) || {};
  const q7 = ed.q007 || {};
  const passages = q7.passages || [];
  const bDocs = q7.arm_b_selected_docs || [];

  const passageCard = (p, highlightPhrase) => {
    if (!p) return '<p class="muted">Saved Q007 passage not loaded.</p>';
    const raw = p.text || '';
    const idx = highlightPhrase ? raw.indexOf(highlightPhrase) : -1;
    const htmlText = idx >= 0
      ? `${esc(raw.slice(0, idx))}<mark>${esc(raw.slice(idx, idx + highlightPhrase.length))}</mark>${esc(raw.slice(idx + highlightPhrase.length))}`
      : esc(raw);
    return `
      <div class="wt-trace-col" style="border-left:3px solid ${p.role === 'opposing' ? 'var(--orange)' : 'var(--blue)'}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
          <strong>${esc(p.doc_id)} · ${esc(p.passage_id)} (${esc(p.label)})</strong>
          <span class="tag ${p.role === 'opposing' ? 'amber' : 'verified'}">${p.role === 'opposing' ? 'Opposing / Limit' : 'Required'} · ${p.start}..${p.end}</span>
        </div>
        <p style="font-size:12.5px;line-height:1.5;white-space:pre-wrap;margin:0 0 8px">${htmlText}</p>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <small class="muted">SHA-256: <code>${esc((p.sha256 || '').slice(0, 16))}…</code></small>
          <button class="outline" style="padding:5px 10px;font-size:12px" data-docid="${esc(p.doc_id)}" data-offset="${p.start}" data-len="${p.end - p.start}">Inspect ${esc(p.doc_id)} →</button>
        </div>
      </div>`;
  };

  if (stepIdx === 0) {
    return `
      <div class="wt-trace-grid">
        <div class="wt-trace-col" style="border-left:3px solid var(--orange)">
          <span class="tag verified">Full Context (434 records)</span>
          <h4 style="margin:8px 0 4px">3 / 3 Required Passages</h4>
          <p class="muted" style="margin:0;font-size:12px">Located <code>FUJ00001967</code> (CS/PRO/111 v5.0, 2005): 2/2 decisive + 1/1 opposing passage (${q7.arm_a_total_verified_passages || 25} total verified Q007 passages).</p>
        </div>
        <div class="wt-trace-col" style="border-left:3px solid var(--blue)">
          <span class="tag warn">Adaptive Retrieval (54 records)</span>
          <h4 style="margin:8px 0 4px">0 / 3 Required Passages</h4>
          <p class="muted" style="margin:0;font-size:12px">Missed <code>FUJ00001967</code> completely (${q7.arm_b_total_verified_passages || 23} passages cited across ${bDocs.length || 3} other documents).</p>
        </div>
      </div>`;
  }
  if (stepIdx === 1) return passageCard(passages[0], 'daily transaction corrections file is received');
  if (stepIdx === 2) return passageCard(passages[1], 'Day J Service Level Target');
  if (stepIdx === 3) return passageCard(passages[2], 'should therefore not be used\nto verify');

  return `
    <div style="display:grid;gap:10px">
      <div class="wt-trace-col" style="border-left:3px solid var(--orange)">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong>Adaptive Retrieval Selection on Q007</strong>
          <span class="tag warn">0/1 Required Docs · 0/3 Passages</span>
        </div>
        <ul class="clean" style="margin:8px 0 0;font-size:12.5px">
          ${bDocs.map(d => `<li><code>${esc(d.doc_id)}</code> — ${esc(d.title)} (${d.count} cited passages)</li>`).join('') || '<li>FUJ00090327, FUJ00001627, POL00043734</li>'}
        </ul>
      </div>
      <div class="wt-trace-col" style="border-left:3px solid var(--blue)">
        <strong>Reconciliation Replay Disclosure (All 8 Questions)</strong>
        <p class="muted" style="margin:6px 0 0;font-size:12.5px">Both arms matched <strong>0/13</strong> registered directed typed relationships and completed <strong>0/8</strong> evidence chains. On Q007 specifically, <code>0/2</code> required links matched under frozen direction and type rules.</p>
      </div>
    </div>`;
}

function renderWalkthrough() {
  const isQ007 = wtMode === 'q007';
  const steps = isQ007 ? Q007_WALKTHROUGH_STEPS : C1_WALKTHROUGH_STEPS;
  if (wtStep >= steps.length) wtStep = 0;
  const st = steps[wtStep];
  const pct = Math.round(((wtStep + 1) / steps.length) * 100);
  return `
    <div class="walkthrough ${wtPresentMode ? 'presentation-mode' : ''}">
      <div class="wt-topbar">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <div style="display:flex;gap:6px">
            <button class="${isQ007 ? 'primary' : 'outline'}" data-wtmode="q007" style="padding:5px 10px;font-size:12px">Q007 · FUJ00001967 (3/3 vs 0/3)</button>
            <button class="${!isQ007 ? 'primary' : 'outline'}" data-wtmode="c1" style="padding:5px 10px;font-size:12px">C1 · 2008/2010 Cross-Release</button>
          </div>
          <small style="font-weight:700;color:var(--orange)">CHAPTER ${wtStep + 1} OF ${steps.length}</small>
          <div class="wt-progress"><i style="width:${pct}%"></i></div>
          <div class="wt-dots">
            ${steps.map((_, i) => `<button class="wt-dot ${i === wtStep ? 'active' : ''}" data-wt="${i}" title="Chapter ${i + 1}">${i + 1}</button>`).join('')}
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="outline" id="wt-replay" style="padding:5px 10px;font-size:12px">Replay</button>
          <button class="outline" id="wt-present" style="padding:5px 10px;font-size:12px">${wtPresentMode ? 'Exit presentation' : 'Presentation mode'}</button>
          <button class="outline" id="wt-exit" style="padding:5px 10px;font-size:12px">Exit to graph</button>
        </div>
      </div>
      <div class="wt-split">
        <div>
          <div class="eyebrow" style="margin-bottom:6px">${esc(st.ch)}</div>
          <h3 style="margin-top:0">${esc(st.title)}</h3>
          <p>${esc(st.body)}</p>
          <div class="notice">${esc(st.takeaway)}</div>
          <div style="display:flex;gap:10px;margin-top:16px">
            <button class="outline" id="wt-prev" ${wtStep === 0 ? 'disabled' : ''}>← Previous</button>
            <button class="primary" id="wt-next" ${wtStep === steps.length - 1 ? 'disabled' : ''}>Next chapter →</button>
          </div>
        </div>
        <div class="wt-visual">
          ${isQ007 ? renderQ007WalkthroughVisual(wtStep) : renderWalkthroughVisual(wtStep)}
        </div>
      </div>
    </div>`;
}

function renderCertificateGroups(c) {
  const scd = c.stage_cd_review;
  const gt = c.v2_ground_truth || {};
  const dims = (scd && scd.dimensions) || c.dimensions || gt.dimensions || {};
  const isRec = ACTIVE_MODE === 'recorded' || ('software_defect_established' in dims);
  const groups = isRec
    ? [
        ['Technical evidence', ['software_defect_established', 'potential_accounting_impact', 'actual_accounting_impact']],
        ['Operational evidence', ['control_documented', 'control_operation_verified']],
        ['Conclusion integrity', ['individual_causation_established', 'evidence_sufficiency']],
      ]
    : [
        ['Applicability & scope', ['entity_scope_applicable', 'temporal_applicable']],
        ['Condition & requirement', ['event_or_condition_established', 'requirement_fulfilled']],
        ['Consequence, causation & sufficiency', ['observed_consequence', 'causal_attribution', 'evidence_sufficiency']],
      ];
  const supp = ((scd && scd.supporting_evidence) || c.supporting_evidence || []).slice(0, 2).join(' · ') || 'None recorded';
  const miss = ((scd && scd.missing_evidence) || c.missing_evidence || []).slice(0, 2).join(' · ') || 'None recorded';

  const ruleNotice = isRec
    ? `<strong>Deterministic status derivation:</strong> <code>CONTRADICTED</code> requires both defect and actual accounting impact supported; <code>INSUFFICIENT_CORPUS</code> applies when a control is documented without runtime operation logs or when evidence is insufficient; <code>individual_causation_established</code> remains <code>UNKNOWN</code> without independent ledger/ARQ reconstruction.`
    : `<strong>Domain-independent adjudication:</strong> <code>CONTRADICTED</code> applies when applicable evidence directly refutes the asserted condition or requirement (software defect not required); <code>SATISFIED</code> applies when applicable scope, period, event, and requirement are supported; <code>INSUFFICIENT_CORPUS</code> applies when required records are absent. Irrelevant dimensions are marked <code>NOT_APPLICABLE</code>.`;

  return `
    ${!isRec && (c.claim_type || c.applicable_requirement) ? `
      <div style="margin-bottom:10px;font-size:13px">
        ${c.claim_type ? `<span class="tag blue-tag">${esc(c.claim_type.replace(/_/g, ' '))}</span>` : ''}
        ${c.applicable_requirement ? `<span class="muted" style="margin-left:8px"><strong>Requirement:</strong> ${esc(c.applicable_requirement)}</span>` : ''}
      </div>` : ''}
    <div class="notice">${ruleNotice}</div>
    ${scd && scd.status_change_reason ? `<div style="font-size:12.5px;margin-bottom:12px"><strong>Adjudication trace:</strong> Stage A <code>${esc(c.final_epistemic_status)}</code> → Reviewer <code>${esc(scd.reviewer_recommended_status || scd.derived_status)}</code> → Final <code>${esc(scd.derived_status)}</code> · <span class="muted">${esc(scd.status_change_reason)}</span></div>` : ''}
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
    center = ACTIVE_MODE === 'recorded' ? renderWalkthrough() : `<p class="muted">Guided walkthroughs are curated for the recorded Horizon investigation.</p>`;
  } else if (workspaceTab === 'narrative') {
    center = `
      ${c.claim_contract ? `
        <div class="notice" style="margin-bottom:14px">
          <strong>Immutable ClaimContract (${esc(c.claim_contract.claim_type)} · ${esc(c.claim_contract.quantifiers)}):</strong> ${esc(c.claim_contract.proposition)}<br>
          <small class="muted">Subject: ${esc(c.claim_contract.subject_entity)} · Time: ${esc(c.claim_contract.time_scope)} · Polarity: ${esc(c.claim_contract.polarity)}</small>
          ${c.compilation_coverage ? `<div style="margin-top:6px"><span class="tag ${c.compilation_coverage.state === 'COMPLETE_WITH_EVIDENCE' ? 'verified' : (c.compilation_coverage.state === 'EXPLICIT_NO_EVIDENCE_FOUND' ? 'amber' : 'warn')}">Compiler: ${esc(c.compilation_coverage.state)} (${c.compilation_coverage.verified_count}/${c.compilation_coverage.atom_count} verified)</span></div>` : ''}
        </div>` : ''}
      ${(c.proof_obligation_ledger && c.proof_obligation_ledger.length) ? `
        <h3>Proof-obligation ledger</h3>
        ${c.proof_obligation_ledger.map(o => `<div class="record"><span class="tag ${o.assessment === 'ESTABLISHED' ? 'verified' : (o.assessment === 'REFUTED' ? 'warn' : 'amber')}">${esc(o.assessment)}</span> <span class="tag">${esc(o.required_quantifier)}</span> ${o.necessary ? '<span class="tag blue-tag">Necessary</span>' : '<span class="tag">Optional</span>'} <strong>${esc(o.proposition)}</strong><p style="margin:4px 0 0">${esc((o.supporting_evidence || []).concat(o.refuting_evidence || []).join(' · ') || o.unresolved_uncertainty || 'No direct evidence')}</p></div>`).join('')}` : ((c.obligation_answers && c.obligation_answers.length) ? `
        <h3>Proof obligations</h3>
        ${c.obligation_answers.map(o => `<div class="record"><span class="tag blue-tag">${esc(o.finding_kind.replace(/_/g, ' '))}</span> <strong>${esc(o.obligation)}</strong><p style="margin:4px 0 0">${esc(o.answer)}</p></div>`).join('')}` : '')}
      ${(c.semantic_classifications && c.semantic_classifications.length) ? `
        <h3>Evidence semantic classifications</h3>
        <div class="scroll"><table><thead><tr><th>Atom</th><th>Semantic Class</th><th>Basis</th><th>Backed</th><th>Justification</th></tr></thead><tbody>
        ${c.semantic_classifications.map(s => `<tr><td><code>${esc(s.atom_id)}</code></td><td>${esc(s.semantic_class.replace(/_/g, ' '))}</td><td>${esc(s.epistemic_basis)}</td><td>${s.underlying_evidence_present ? 'Yes' : 'No (Assertion)'}</td><td>${esc(s.justification)}</td></tr>`).join('')}
        </tbody></table></div>` : ''}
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
      ${scd.status_change_reason ? `<p style="font-size:13px"><strong>Status Trace:</strong> Stage A <code>${esc(c.final_epistemic_status)}</code> → Reviewer <code>${esc(scd.reviewer_recommended_status || scd.derived_status)}</code> → Final <code>${esc(scd.derived_status)}</code> (${esc(scd.status_change_reason)})</p>` : ''}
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
          ${ACTIVE_MODE === 'recorded' ? `<button class="${workspaceTab === 'walkthrough' ? 'active' : ''}" data-wtab="walkthrough">Guided Walkthrough</button>` : ''}
          <button class="${workspaceTab === 'narrative' ? 'active' : ''}" data-wtab="narrative">Narrative &amp; Quotes</button>
          <button class="${workspaceTab === 'certificate' ? 'active' : ''}" data-wtab="certificate">${ACTIVE_MODE === 'recorded' ? 'Assessment (7D)' : 'Assessment'}</button>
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
        <div class="notice" style="font-size:12px">${ACTIVE_MODE === 'recorded' ? 'Human review required for individual financial causation.' : 'Human review recommended for operational and causal conclusions.'}</div>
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
  const pool = d.corpus_summary?.documents_all || d.corpus_summary?.documents_sample || [];
  for (const doc of pool.slice(0, 36)) {
    if (!seen.has(doc.id)) seen.set(doc.id, { id: doc.id, spans: [], title: doc.title });
  }
  return Array.from(seen.values());
}

async function ensureDocLoaded(docId, jumpOffset = -1, jumpLen = 0) {
  const d = activeDataset();
  const invParam = (ACTIVE_MODE === 'live' && d && d.id) ? `&inv_id=${encodeURIComponent(d.id)}` : '';
  const resp = await fetch('/api/doc?id=' + encodeURIComponent(docId) + invParam);
  if (resp.ok) {
    activeDocData = await resp.json();
    activeDocData._jumpOffset = jumpOffset;
    activeDocData._jumpLen = jumpLen;
  } else {
    let errText = 'Document unavailable.';
    try { errText = (await resp.json()).error || errText; } catch (_) {}
    activeDocData = { id: docId, meta: { title: docId }, norm: errText, raw: errText, _missing: true };
  }
  render('documents');
  const mk = document.querySelector('#reader-body mark');
  if (mk) mk.scrollIntoView({ block: 'center' });
}

function segmentArchivalText(srcText) {
  const sections = [];
  const headerRx = /(?:^|\n)(===\s*DOCUMENT[^\n]+===|\d{1,2}[/-](?:\d{1,2}|[A-Za-z]{3})[/-]\d{2,4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?|Date:\s*[^\n]+|Subject:\s*[^\n]+|Category\s+\d+[^\n]*)/g;
  const cuts = [0];
  const labels = ['Header / Record Start'];
  let m;
  while ((m = headerRx.exec(srcText)) !== null) {
    const pos = m.index + (m[0].startsWith('\n') ? 1 : 0);
    if (pos - cuts[cuts.length - 1] > 40) {
      cuts.push(pos);
      labels.push(m[1].replace(/^===\s*|\s*===$/g, '').trim().slice(0, 44));
    }
  }
  // If few timestamp headers found, split long text into readable ~550-char blocks at spaces
  if (cuts.length <= 2 && srcText.length > 750) {
    cuts.length = 1;
    labels.length = 1;
    let cursor = 0;
    while (cursor + 550 < srcText.length) {
      let sp = srcText.indexOf(' ', cursor + 520);
      if (sp === -1 || sp > cursor + 660) sp = cursor + 550;
      cuts.push(sp + 1);
      labels.push(`Passage ${cuts.length}`);
      cursor = sp + 1;
    }
  }
  for (let i = 0; i < cuts.length; i++) {
    const start = cuts[i];
    const end = i + 1 < cuts.length ? cuts[i + 1] : srcText.length;
    sections.push({ idx: i, start, end, label: labels[i], text: srcText.slice(start, end) });
  }
  return sections;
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
  let outlineSections = [];

  if (activeDocData && activeDocData.id === activeDocId) {
    const srcText = docReadingMode === 'raw' ? (activeDocData.raw || activeDocData.norm || '') : (activeDocData.norm || '');
    const off = (activeDocData._jumpOffset >= 0) ? activeDocData._jumpOffset : (spans[activeSpanIdx]?.offset_norm ?? -1);
    const len = (activeDocData._jumpLen > 0) ? activeDocData._jumpLen : (spans[activeSpanIdx]?.length ?? 0);

    if (docReadingMode === 'raw') {
      const rawHtml = docSearchQuery.trim()
        ? esc(srcText).replace(new RegExp(docSearchQuery.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), m => `<mark>${m}</mark>`)
        : esc(srcText);
      bodyHtml = `<div class="reader-raw">${rawHtml}</div>`;
    } else {
      outlineSections = segmentArchivalText(srcText);
      bodyHtml = `<div class="reader-prose">${outlineSections.map(sec => {
        let segHtml = '';
        if (docSearchQuery.trim()) {
          const rx = new RegExp(docSearchQuery.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
          segHtml = esc(sec.text).replace(rx, m => `<mark>${m}</mark>`);
        } else if (off >= 0 && len > 0 && off < sec.end && (off + len) > sec.start) {
          const rs = Math.max(0, off - sec.start);
          const re = Math.min(sec.text.length, (off + len) - sec.start);
          segHtml = `${esc(sec.text.slice(0, rs))}<mark id="active-span">${esc(sec.text.slice(rs, re))}<span class="margin-badge">${activeSpanIdx + 1}</span></mark>${esc(sec.text.slice(re))}`;
        } else {
          segHtml = esc(sec.text);
        }
        return `
          <section class="reader-section" id="rsec-${sec.idx}">
            <div class="reader-section-head">
              <span>${esc(sec.label)}</span>
              <span>chars ${sec.start.toLocaleString()}–${sec.end.toLocaleString()}</span>
            </div>
            <div>${segHtml}</div>
          </section>`;
      }).join('')}</div>`;
    }
  }

  return `
    <div class="eyebrow">${ACTIVE_MODE === 'live' ? `Live Investigation · ${esc(activeDataset().id || '')}` : 'Horizon'} / Archival source reader</div>
    <div class="reader-layout">
      <aside class="reader-outline">
        <small>DOCUMENT OUTLINE</small>
        <div style="margin:6px 0 12px;max-height:220px;overflow-y:auto">
          ${outlineSections.map(s => `<button data-scroll-sec="rsec-${s.idx}">${esc(s.label)}</button>`).join('') || '<small class="muted">Raw source mode</small>'}
        </div>
        <hr style="border:0;border-top:1px solid var(--line);margin:10px 0">
        <small>CITED &amp; RELATED RECORDS</small>
        <div style="margin-top:6px;max-height:280px;overflow-y:auto">
          ${docList.map(doc => `<button data-docid="${esc(doc.id)}" class="${doc.id === activeDocId ? 'active' : ''}" style="font-weight:${doc.id === activeDocId ? '700' : '400'};background:${doc.id === activeDocId ? 'var(--blue-light)' : 'transparent'}">${esc(doc.id)} <small class="muted">(${doc.spans.length})</small></button>`).join('')}
        </div>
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
        <small>NUMBERED MARGIN ANNOTATIONS</small>
        <div style="margin-top:8px">
          ${spans.map((s, i) => `<button class="margin-note" style="width:100%;text-align:left" data-jump-span="${i}"><strong>[${i + 1}] Offset ${s.offset_norm}:</strong> "${esc((s.matched_text || '').slice(0, 88))}..."</button>`).join('') || '<p class="muted" style="font-size:12.5px">No verified model quotes attached to this record.</p>'}
        </div>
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
  const ed = RECORDED.evidence_discovery;
  if (benchView === 'discovery' && !ed) benchView = 'v2';
  const v2 = RECORDED.v2_benchmark || [];
  const v1 = RECORDED.v1_benchmark || [];
  const v1Map = Object.fromEntries(v1.map(r => [r.arm, r]));
  const held = RECORDED.heldout_results;
  const scale = RECORDED.scaling_results;
  const matrix = RECORDED.v2_per_case_matrix || [];

  let body = '';
  if (benchView === 'discovery' && ed) {
    const a = ed.arm_a;
    const b = ed.arm_b;
    const pctA = ((a.passages_found / a.passages_total) * 100).toFixed(1);
    const pctB = ((b.passages_found / b.passages_total) * 100).toFixed(1);
    const ratio = (a.discovery_input_tokens / b.discovery_input_tokens).toFixed(2);
    body = `
      <div class="notice" style="margin-bottom:16px">
        <strong>Evidence-discovery positioning &amp; open limits:</strong> Blindspot is an evidence discovery and human-review investigation platform, not an autonomous verdict engine. On these 8 development cases (with frozen passage targets), both arms matched <strong>${a.relationships_matched}/${a.relationships_total}</strong> registered directed typed relationships and completed <strong>${a.complete_chains}/${a.total_questions}</strong> evidence chains. Q007 accounts for the entire net passage difference (3/3 vs 0/3); across the other 7 questions, each arm recovered 12 passages with different misses. Do not treat development cases as fresh held-out validation or as universal full-context superiority.
      </div>
      <div class="chart-grid">
        <div class="chart-box">
          <h4>Required Passages Recovered (/${a.passages_total})</h4>
          <div class="bars">
            <div class="barrow"><span>Full context (434 docs)</span><div class="bar savant"><i style="width:${pctA}%"></i></div><b>${a.passages_found}/${a.passages_total} (${pctA}%)</b></div>
            <div class="barrow"><span>Adaptive retrieval (54 docs)</span><div class="bar"><i style="width:${pctB}%"></i></div><b>${b.passages_found}/${b.passages_total} (${pctB}%)</b></div>
          </div>
          <small>Both arms used Savant High, the same 8 questions, and the same passage verification rules.</small>
        </div>
        <div class="chart-box">
          <h4>Relationship Chaining &amp; Source Resolution</h4>
          <div class="bars">
            <div class="barrow"><span>Source refs resolved (Full)</span><div class="bar savant"><i style="width:${(a.verified_refs / a.attempted_refs) * 100}%"></i></div><b>${a.verified_refs}/${a.attempted_refs}</b></div>
            <div class="barrow"><span>Source refs resolved (Retr.)</span><div class="bar"><i style="width:${(b.verified_refs / b.attempted_refs) * 100}%"></i></div><b>${b.verified_refs}/${b.attempted_refs}</b></div>
            <div class="barrow"><span>Directed typed links (Both)</span><div class="bar"><i style="width:0%"></i></div><b>0/${a.relationships_total}</b></div>
            <div class="barrow"><span>Complete chains (Both)</span><div class="bar"><i style="width:0%"></i></div><b>0/${a.total_questions}</b></div>
          </div>
          <small>All 138 full-context references resolved to source text; automated chaining remains 0/13.</small>
        </div>
      </div>
      <div class="scroll"><table><thead><tr><th>Measure</th><th>Full context (434 records)</th><th>Adaptive retrieval (54 records)</th></tr></thead><tbody>
        <tr><td><strong>Required passages recovered</strong></td><td><strong>${a.passages_found}/${a.passages_total} (${pctA}%)</strong></td><td>${b.passages_found}/${b.passages_total} (${pctB}%)</td></tr>
        <tr><td>Decisive passages</td><td><strong>${a.decisive_found}/${a.decisive_total}</strong></td><td>${b.decisive_found}/${b.decisive_total}</td></tr>
        <tr><td>Opposing passages</td><td><strong>${a.opposing_found}/${a.opposing_total}</strong></td><td>${b.opposing_found}/${b.opposing_total}</td></tr>
        <tr><td>Required question–document pairs</td><td><strong>${a.required_docs_found}/${a.required_docs_total}</strong></td><td>${b.required_docs_found}/${b.required_docs_total}</td></tr>
        <tr><td>Questions with every required passage</td><td><strong>${a.complete_questions}/${a.total_questions}</strong></td><td>${b.complete_questions}/${b.total_questions}</td></tr>
        <tr><td>Returned references resolving to source text</td><td><strong>${a.verified_refs}/${a.attempted_refs}</strong></td><td>${b.verified_refs}/${b.attempted_refs}</td></tr>
        <tr><td>Discovery input tokens (provider-reported)</td><td>${a.discovery_input_tokens.toLocaleString('en-US')} (${ratio}×)</td><td>${b.discovery_input_tokens.toLocaleString('en-US')}</td></tr>
        <tr><td>Registered directed typed relationships matched</td><td>${a.relationships_matched}/${a.relationships_total}</td><td>${b.relationships_matched}/${b.relationships_total}</td></tr>
        <tr><td>Complete evidence chains</td><td>${a.complete_chains}/${a.total_questions}</td><td>${b.complete_chains}/${b.total_questions}</td></tr>
      </tbody></table></div>
      <div style="margin:14px 0"><button class="primary" id="open-q007-from-bench">Open Q007 guided walkthrough (FUJ00001967 · 3/3 vs 0/3) →</button></div>
      <h3>Question-by-Question Discovery &amp; Reconciliation</h3>
      <div class="scroll"><table><thead><tr><th>Case</th><th>Question</th><th>Full Context Passages</th><th>Retrieval Passages</th><th>Links Matched (A / B)</th></tr></thead><tbody>
      ${ed.per_question.map(q => `<tr style="${q.question_id === 'Q007' ? 'background:rgba(201,77,22,0.06)' : ''}"><td><strong>${esc(q.question_id)}</strong></td><td>${esc(q.question)}</td><td><span class="tag ${q.a_complete ? 'verified' : ''}">${q.a_anchors}/${q.expected_passages}</span></td><td><span class="tag ${q.b_complete ? 'verified' : (q.b_anchors === 0 ? 'warn' : '')}">${q.b_anchors}/${q.expected_passages}</span></td><td>${q.a_links_matched}/${q.expected_links} · ${q.b_links_matched}/${q.expected_links}</td></tr>`).join('')}
      </tbody></table></div>`;
  } else if (benchView === 'v2') {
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
    <h1>Evidence discovery &amp; historical reasoning benchmarks.</h1>
    <div class="subtabs">
      ${ed ? `<button class="${benchView === 'discovery' ? 'active' : ''}" data-bview="discovery">Evidence Discovery (15/23 vs 12/23)</button>` : ''}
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
  const isRec = ACTIVE_MODE === 'recorded';
  const cs = d.corpus_summary || {};
  const u = d.run_usage || d.usage || {};
  const certs = d.certificates || [];
  return `
    <div class="eyebrow">${isRec ? 'Horizon / Investigation report' : `Live Investigation Report · ${esc(d.id || '')}`}</div>
    <h1>${isRec ? 'Investigation report.' : esc(d.title || 'Investigation report.')}</h1>
    <p class="muted">${cs.frozen_doc_count || cs.accepted_count || 0} operational records · ${(u.input_tokens || 0).toLocaleString('en-US')} provider input tokens · ${d.elapsed_s || 0}s · status: ${esc(d.status || 'completed')}</p>
    ${!isRec && d.objective ? `<p><strong>Objective:</strong> ${esc(d.objective)}</p>` : ''}
    <div class="section">
      <h2>Executive findings</h2>
      <p>${esc(d.executive_summary || '')}</p>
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
      <p>Deterministic verification checks document IDs, SHA-256 hashes, and exact verbatim span offsets separately from model semantic entailment. Absence from a closed corpus does not prove an event never occurred. ${isRec ? 'This is a retrospective research demonstration, not a legal determination.' : 'Live results are persisted locally without API credentials; treat outputs as decision-support requiring human audit.'}</p>
      <div class="no-print" style="display:flex;gap:12px;flex-wrap:wrap">
        <button class="primary" id="export-md">Export Markdown report</button>
        <button class="outline" onclick="window.print()">Print report</button>
      </div>
    </div>`;
}

/* ---------------- 6. TWO-COLUMN NEW / LIVE INVESTIGATION ---------------- */
function fileToPayload(file) {
  return new Promise((resolve, reject) => {
    const ext = (file.name.split('.').pop() || '').toLowerCase();
    const isBinary = ext === 'pdf' || ext === 'docx';
    if (!isBinary) {
      file.text().then(txt => resolve({ id: file.name, filename: file.name, title: file.name, text: txt })).catch(reject);
      return;
    }
    const r = new FileReader();
    r.onload = () => {
      const res = String(r.result || '');
      const b64 = res.includes(',') ? res.split(',', 2)[1] : res;
      resolve({ id: file.name, filename: file.name, title: file.name, content_base64: b64 });
    };
    r.onerror = () => reject(r.error);
    r.readAsDataURL(file);
  });
}

function newView() {
  let totalBytes = livePaste.length;
  for (const f of liveFilesList) totalBytes += f.size;
  const estTokens = Math.round(totalBytes / 4);
  const capPct = Math.min(100, (estTokens / 2500000) * 100);
  const ready = Boolean(liveKey.trim() && liveObjective.trim() && (liveFilesList.length > 0 || livePaste.trim()));
  const stOrder = ['ingesting', 'stage_a_discovery', 'stage_b_verification', 'stage_cd_review', 'persisting'];
  const curIdx = stOrder.indexOf(liveStage);

  return `
    <div class="eyebrow">Live investigation workspace</div>
    <h1>Start with the evidence.</h1>
    <div class="setup-grid">
      <div>
        <label>Investigation title<input id="live-title" type="text" value="${esc(liveTitle)}"></label>
        <label>Investigation objective<textarea id="live-obj" rows="3">${esc(liveObjective)}</textarea></label>
        <label>Import operational records (.txt, .md, .rst, .json, .csv, .log, .pdf, .docx)</label>
        <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="Drop files or click to select">
          <strong>Drag &amp; drop operational documents here</strong> or click to browse
          <input id="files" type="file" multiple accept=".txt,.md,.rst,.json,.csv,.log,.pdf,.docx" style="display:none">
        </div>
        <div id="file-list">
          ${liveFilesList.map((f, i) => `<div class="file-pill"><span>${esc(f.name)} <small class="muted">(${(f.size / 1024).toFixed(1)} KB)</small></span><button class="outline" style="padding:3px 8px;font-size:12px" data-rmfile="${i}">Remove</button></div>`).join('')}
        </div>
        <label>Or paste operational record text<textarea id="live-paste" rows="5" placeholder="Paste contemporaneous incident, audit, or reconciliation text...">${esc(livePaste)}</textarea></label>
        ${savedInvestigations.length ? `
          <div class="section" style="margin-top:24px;padding-top:18px">
            <h3>Saved Live Investigations</h3>
            ${savedInvestigations.map(inv => `
              <div class="file-pill" style="padding:10px 14px">
                <div>
                  <strong>${esc(inv.title)}</strong> <span class="tag">${esc(inv.status)}</span><br>
                  <small class="muted">${inv.doc_count} docs · ${(inv.input_tokens || 0).toLocaleString()} tokens · ${inv.claim_count} claims · ${inv.elapsed_s}s</small>
                </div>
                <button class="outline" data-load-inv="${esc(inv.id)}">Open →</button>
              </div>`).join('')}
          </div>` : ''}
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
        <p class="muted" style="font-size:11.5px;margin-top:-8px">Local single-user execution: uploaded text is sent to <code>api.subq.ai</code> during inference; keys are never persisted or logged.</p>
        <div style="margin-bottom:10px"><span class="${ready ? 'tag verified' : 'tag amber'}">${ready ? 'Ready to investigate' : 'Awaiting key & evidence'}</span></div>
        <button class="primary" style="width:100%" id="live-start" ${ready && !liveRunning ? '' : 'disabled'}>${liveRunning ? `Running (${liveElapsed.toFixed(1)}s)...` : 'Start investigation'}</button>
        ${liveRunning ? `<button class="outline" style="width:100%;margin-top:8px" id="live-cancel">Cancel investigation</button>` : ''}
        ${LIVE_DATA ? `<button class="outline" style="width:100%;margin-top:8px" id="switch-recorded">Return to Recorded Horizon</button>` : ''}
        ${liveErrorMsg ? `<div class="notice" style="margin-top:10px">${esc(liveErrorMsg)}</div>` : ''}
        ${liveRunning || liveEvents.length ? `
          <ul class="stage-list">
            <li class="${curIdx > 0 || !liveRunning ? 'done' : (curIdx === 0 ? 'active' : '')}">1. Ingestion &amp; deduplication</li>
            <li class="${curIdx > 1 ? 'done' : (curIdx === 1 ? 'active' : '')}">2. Global Savant discovery (Stage A)</li>
            <li class="${curIdx > 2 ? 'done' : (curIdx === 2 ? 'active' : '')}">3. Deterministic span verification (Stage B)</li>
            <li class="${curIdx > 3 ? 'done' : (curIdx === 3 ? 'active' : '')}">4. Adversarial review &amp; adjudication (Stage C/D)</li>
          </ul>
          <div style="font-size:11.5px;color:var(--muted);max-height:110px;overflow-y:auto">
            ${liveEvents.map(ev => `<div>· ${esc(ev)}</div>`).join('')}
          </div>` : ''}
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
  const openQ7 = document.querySelector('#open-q007-wt');
  if (openQ7) openQ7.onclick = () => { wtMode = 'q007'; wtStep = 0; workspaceTab = 'walkthrough'; navigate('workspace'); };
  const openWt = document.querySelector('#open-flagship-wt');
  if (openWt) openWt.onclick = () => { selectedCase = 0; wtMode = 'c1'; wtStep = 0; workspaceTab = 'walkthrough'; navigate('workspace'); };

  const tip = document.querySelector('#atlas-tooltip');
  document.querySelectorAll('.atlas-mark').forEach(r => {
    r.onmouseenter = ev => {
      if (!tip) return;
      tip.style.display = 'block';
      tip.innerHTML = `<strong>${esc(r.dataset.atlasId)}</strong> · ${esc(r.dataset.atlasYears)}<br>${esc(r.dataset.atlasTitle)}<br><small>${esc(r.dataset.atlasType)} · ${Number(r.dataset.atlasTok).toLocaleString()} tokens</small>`;
    };
    r.onmousemove = ev => { if (tip) { tip.style.left = (ev.clientX + 12) + 'px'; tip.style.top = (ev.clientY + 12) + 'px'; } };
    r.onmouseleave = () => { if (tip) tip.style.display = 'none'; };
    r.onclick = () => { activeDocId = r.dataset.atlasId; activeSpanIdx = 0; ensureDocLoaded(activeDocId); };
  });
  document.querySelectorAll('[data-open-doc]').forEach(el => {
    el.onclick = () => { activeDocId = el.dataset.openDoc; activeSpanIdx = 0; ensureDocLoaded(activeDocId); };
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
    window.onmousemove = e => { if (!dragging) return; graphState.panX = e.clientX - sx; graphState.panY = e.clientY - sy; const vp = document.querySelector('#graph-viewport'); if (vp) vp.style.transform = `translate(${graphState.panX}px,${graphState.panY}px) scale(${graphState.zoom})`; };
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
  const wtRep = document.querySelector('#wt-replay');
  const wtPres = document.querySelector('#wt-present');
  const wtExit = document.querySelector('#wt-exit');
  if (wtPrev) wtPrev.onclick = () => { wtStep = Math.max(0, wtStep - 1); render('workspace'); };
  if (wtNext) wtNext.onclick = () => { const max = (wtMode === 'q007' ? Q007_WALKTHROUGH_STEPS.length : C1_WALKTHROUGH_STEPS.length) - 1; wtStep = Math.min(max, wtStep + 1); render('workspace'); };
  if (wtRep) wtRep.onclick = () => { wtStep = 0; render('workspace'); };
  if (wtPres) wtPres.onclick = () => { wtPresentMode = !wtPresentMode; render('workspace'); };
  if (wtExit) wtExit.onclick = () => { wtPresentMode = false; workspaceTab = 'graph'; render('workspace'); };

  // Document reader controls
  document.querySelectorAll('[data-scroll-sec]').forEach(btn => {
    btn.onclick = () => { const el = document.getElementById(btn.dataset.scrollSec); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
  });
  document.querySelectorAll('[data-jump-span]').forEach(btn => {
    btn.onclick = () => { activeSpanIdx = Number(btn.dataset.jumpSpan); activeDocData._jumpOffset = -1; render('documents'); const mk = document.querySelector('#active-span'); if (mk) mk.scrollIntoView({ block: 'center' }); };
  });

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
    const d = activeDataset();
    const invParam = (ACTIVE_MODE === 'live' && d && d.id) ? `?inv_id=${encodeURIComponent(d.id)}` : '';
    window.location.href = '/api/export' + invParam;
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
    liveEvents = [];
    liveStage = 'ingesting';
    const docs = [];
    for (const f of liveFilesList) docs.push(await fileToPayload(f));
    if (livePaste.trim()) docs.push({ id: 'PASTED_RECORD_01', title: liveTitle || 'Pasted Record', text: livePaste.trim() });
    liveRunning = true;
    liveElapsed = 0;
    const t0 = performance.now();
    liveTimerId = setInterval(() => {
      liveElapsed = (performance.now() - t0) / 1000;
      const b = document.querySelector('#live-start');
      if (b) b.textContent = `Running (${liveElapsed.toFixed(1)}s)...`;
    }, 250);
    render('new');
    try {
      const startResp = await fetch('/api/investigate/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: liveKey.trim(), title: liveTitle.trim(), objective: liveObjective.trim(), documents: docs }),
      });
      const startOut = await startResp.json();
      if (!startResp.ok) { liveErrorMsg = `Error: ${startOut.error || startResp.status}`; return; }
      liveJobId = startOut.job_id;
      while (liveRunning) {
        await new Promise(r => setTimeout(r, 1200));
        const stResp = await fetch('/api/investigate/status?job_id=' + encodeURIComponent(liveJobId));
        if (!stResp.ok) break;
        const st = await stResp.json();
        liveStage = st.stage || '';
        liveEvents = st.events || [];
        liveUsage = st.usage || null;
        if (st.status !== 'running') {
          const out = st.result || {};
          if (out.status === 'failed') { liveErrorMsg = `Error: ${out.error || 'Investigation failed'}`; break; }
          if (out.status === 'cancelled') { liveErrorMsg = 'Investigation cancelled by user.'; break; }
          LIVE_DATA = out;
          ACTIVE_MODE = 'live';
          selectedCase = 0;
          atlasCaseFilter = 0;
          activeDocId = null;
          activeDocData = null;
          workspaceTab = 'graph';
          sessionStorage.setItem('blindspot_active_inv', out.id);
          fetch('/api/investigations').then(r => r.json()).then(j => { savedInvestigations = j.investigations || []; });
          navigate('overview');
          return;
        }
        render('new');
      }
    } catch (err) {
      liveErrorMsg = `Request failed: ${err.message}`;
    } finally {
      clearInterval(liveTimerId);
      liveRunning = false;
      liveJobId = null;
      if (ACTIVE_MODE !== 'live') render('new');
    }
  };
  if (cancelBtn) cancelBtn.onclick = async () => {
    if (liveJobId) {
      await fetch('/api/investigate/cancel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: liveJobId }),
      });
    }
  };
  const swBtn = document.querySelector('#switch-recorded');
  if (swBtn) swBtn.onclick = () => {
    ACTIVE_MODE = 'recorded';
    sessionStorage.removeItem('blindspot_active_inv');
    selectedCase = 0;
    activeDocId = null;
    activeDocData = null;
    navigate('overview');
  };
  document.querySelectorAll('[data-load-inv]').forEach(btn => {
    btn.onclick = async () => {
      const r = await fetch('/api/investigation?id=' + encodeURIComponent(btn.dataset.loadInv));
      if (r.ok) {
        LIVE_DATA = await r.json();
        ACTIVE_MODE = 'live';
        selectedCase = 0;
        atlasCaseFilter = 0;
        activeDocId = null;
        activeDocData = null;
        workspaceTab = 'graph';
        sessionStorage.setItem('blindspot_active_inv', LIVE_DATA.id);
        navigate('overview');
      }
    };
  });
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
  if (b.dataset.wtmode) { wtMode = b.dataset.wtmode; wtStep = 0; render('workspace'); }
  if (b.dataset.bview) { benchView = b.dataset.bview; render('benchmark'); }
  if (b.id === 'open-q007-from-bench') { wtMode = 'q007'; wtStep = 0; workspaceTab = 'walkthrough'; navigate('workspace'); }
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
    const max = (wtMode === 'q007' ? Q007_WALKTHROUGH_STEPS.length : C1_WALKTHROUGH_STEPS.length) - 1;
    if (e.key === 'ArrowRight' && wtStep < max) { wtStep++; render('workspace'); }
    if (e.key === 'ArrowLeft' && wtStep > 0) { wtStep--; render('workspace'); }
  }
  if (e.key === 'Escape' && graphState.selectedNode) { graphState.selectedNode = null; render('workspace'); }
});

window.addEventListener('hashchange', () => render(location.hash.slice(1)));

(async () => {
  const [recR, invR] = await Promise.all([fetch('/api/recorded'), fetch('/api/investigations')]);
  RECORDED = await recR.json();
  if (invR.ok) {
    const j = await invR.json();
    savedInvestigations = j.investigations || [];
  }
  const lastInv = sessionStorage.getItem('blindspot_active_inv');
  if (lastInv) {
    const r = await fetch('/api/investigation?id=' + encodeURIComponent(lastInv));
    if (r.ok) {
      LIVE_DATA = await r.json();
      ACTIVE_MODE = 'live';
    }
  }
  render(location.hash.slice(1) || 'overview');
})();
