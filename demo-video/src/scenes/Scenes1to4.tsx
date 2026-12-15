import React from 'react';
import {Easing, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {AppFrame, TopJournalBar} from '../components/Chrome';
import {FONTS, PALETTE} from '../styles';

// Deterministic 434-mark layout (31 cols x 14 rows = 434)
const TOTAL_DOCS = 434;
const SELECTED_SET = new Set(
  Array.from({length: 54}, (_, i) => (i * 7 + 11) % TOTAL_DOCS).filter((idx) => idx !== 203)
);
const TARGET_DOC_IDX = 203; // FUJ00001967 outside the 54-record retrieval selection

export const Scene1Overlooked: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const searchPhase = interpolate(frame, [30, 120], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const titleIn = spring({frame: Math.max(0, frame - 14), fps, config: {damping: 20, stiffness: 120}});
  const highlightTarget = interpolate(frame, [130, 185], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="EVIDENCE DISCOVERY · POST OFFICE HORIZON ARCHIVE" rightTag="434 RECORDS · 2.2M TOKENS" />

      {/* Left editorial title */}
      <div
        style={{
          position: 'absolute',
          left: 88,
          top: 220,
          width: 740,
          opacity: titleIn,
          transform: `translateY(${(1 - titleIn) * 24}px)`,
        }}
      >
        <div
          style={{
            fontSize: 14,
            fontWeight: 700,
            letterSpacing: '0.14em',
            textTransform: 'uppercase',
            color: PALETTE.orange,
            marginBottom: 18,
          }}
        >
          Long-Context Investigation Platform
        </div>
        <h1
          style={{
            fontFamily: FONTS.serif,
            fontSize: 74,
            lineHeight: 1.06,
            margin: 0,
            color: PALETTE.navy,
            fontWeight: 700,
            letterSpacing: '-0.02em',
          }}
        >
          Find the evidence your search missed.
        </h1>
        <p style={{fontSize: 24, lineHeight: 1.48, color: PALETTE.slate, marginTop: 26, maxWidth: 660}}>
          434 contemporaneous records. One missing specification can change what the archive actually establishes.
        </p>

        <div style={{display: 'flex', gap: 28, marginTop: 42}}>
          <div>
            <div style={{fontFamily: FONTS.serif, fontSize: 38, color: PALETTE.navy}}>434</div>
            <div style={{fontSize: 13, color: PALETTE.slate, textTransform: 'uppercase', letterSpacing: '0.08em'}}>
              Screened records
            </div>
          </div>
          <div style={{width: 1, backgroundColor: PALETTE.rule}} />
          <div>
            <div style={{fontFamily: FONTS.serif, fontSize: 38, color: PALETTE.blue}}>54</div>
            <div style={{fontSize: 13, color: PALETTE.slate, textTransform: 'uppercase', letterSpacing: '0.08em'}}>
              Retrieved subset
            </div>
          </div>
          <div style={{width: 1, backgroundColor: PALETTE.rule}} />
          <div>
            <div style={{fontFamily: FONTS.serif, fontSize: 38, color: PALETTE.orange}}>1</div>
            <div style={{fontSize: 13, color: PALETTE.slate, textTransform: 'uppercase', letterSpacing: '0.08em'}}>
              Overlooked spec
            </div>
          </div>
        </div>
      </div>

      {/* Right 434-record visual field */}
      <div
        style={{
          position: 'absolute',
          right: 88,
          top: 170,
          width: 900,
          padding: 32,
          backgroundColor: PALETTE.white,
          border: `1px solid ${PALETTE.rule}`,
          borderRadius: 8,
          boxShadow: '0 18px 44px rgba(19,38,56,0.07)',
        }}
      >
        <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 18, alignItems: 'center'}}>
          <span style={{fontFamily: FONTS.mono, fontSize: 13, color: PALETTE.slate}}>
            CORPUS MANIFEST · 217 FUJITSU + 217 POST OFFICE
          </span>
          <span style={{fontFamily: FONTS.mono, fontSize: 13, color: PALETTE.orange, fontWeight: 600}}>
            {searchPhase > 0.5 ? 'SEARCH SELECTION: 54 / 434' : 'INDEXING 434 EXHIBITS'}
          </span>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(31, 1fr)',
            gap: 6,
          }}
        >
          {Array.from({length: TOTAL_DOCS}, (_, idx) => {
            const isSel = SELECTED_SET.has(idx);
            const isTarget = idx === TARGET_DOC_IDX;
            let bg = '#d6d0c4';
            let opacity = 0.85;
            if (searchPhase > 0.05) {
              if (isSel) {
                bg = PALETTE.blue;
                opacity = 0.5 + 0.5 * searchPhase;
              } else if (isTarget) {
                bg = PALETTE.orange;
                opacity = 1;
              } else {
                opacity = interpolate(searchPhase, [0, 1], [0.85, 0.22]);
              }
            }
            const scale = isTarget && highlightTarget > 0 ? 1 + 0.45 * Math.sin(highlightTarget * Math.PI * 0.5) : 1;
            return (
              <div
                key={idx}
                style={{
                  height: 24,
                  borderRadius: 2,
                  backgroundColor: bg,
                  opacity,
                  transform: `scale(${scale})`,
                  boxShadow: isTarget && highlightTarget > 0.2 ? '0 0 0 3px rgba(201,77,22,0.28)' : 'none',
                }}
              />
            );
          })}
        </div>

        <div
          style={{
            marginTop: 22,
            padding: '12px 16px',
            backgroundColor: PALETTE.paperWarm,
            borderLeft: `3px solid ${PALETTE.orange}`,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            opacity: highlightTarget,
          }}
        >
          <div>
            <strong style={{fontFamily: FONTS.mono, fontSize: 14, color: PALETTE.orange}}>FUJ00001967</strong>{' '}
            <span style={{fontSize: 14, color: PALETTE.navy}}>
              · TPS Reconciliation &amp; Incident Management (CS/PRO/111 v5.0)
            </span>
          </div>
          <span style={{fontFamily: FONTS.mono, fontSize: 12, color: PALETTE.orange, fontWeight: 700}}>
            OUTSIDE 54-RECORD SELECTION
          </span>
        </div>
      </div>
    </div>
  );
};

export const Scene2RealArchive: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const cardIn = spring({frame, fps, config: {damping: 22, stiffness: 120}});
  const zoom = interpolate(frame, [0, 366], [1.0, 1.035], {extrapolateRight: 'clamp'});

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="ACTUAL PRODUCT · OVERVIEW & ARCHIVE ATLAS" rightTag="NO-KEY RECORDED ARCHIVE" />

      <div
        style={{
          position: 'absolute',
          left: 72,
          top: 112,
          width: 1240,
          height: 820,
          opacity: cardIn,
          transform: `translateY(${(1 - cardIn) * 16}px)`,
        }}
      >
        <AppFrame caption="http://127.0.0.1:8765 · Blindspot Overview (1999–2015)" style={{width: '100%', height: '100%'}}>
          <div style={{width: '100%', height: '100%', transform: `scale(${zoom})`, transformOrigin: 'center 35%'}}>
            <OffthreadVideo
              src={staticFile('captures/01_overview.mp4')}
              style={{width: '100%', height: '100%', objectFit: 'contain'}}
            />
          </div>
        </AppFrame>
      </div>

      {/* Right editorial metrics column */}
      <div
        style={{
          position: 'absolute',
          right: 72,
          top: 112,
          width: 496,
          display: 'flex',
          flexDirection: 'column',
          gap: 18,
        }}
      >
        {[
          {
            num: '434',
            label: 'Authentic screened records',
            detail: '217 Fujitsu technical exhibits & 217 Post Office operational records (1999–2015).',
            delay: 18,
          },
          {
            num: '2.20M',
            label: 'Corpus tokens (o200k_base)',
            detail: 'Provider-reported discovery input: 2,655,748 tokens including instructions & passage labels.',
            delay: 48,
          },
          {
            num: '1 Pass',
            label: 'Full-context Savant discovery',
            detail: 'All 434 records evaluated together before passage verification against SHA-256 source offsets.',
            delay: 82,
          },
        ].map((item) => {
          const p = spring({frame: Math.max(0, frame - item.delay), fps, config: {damping: 20, stiffness: 130}});
          return (
            <div
              key={item.label}
              style={{
                backgroundColor: PALETTE.white,
                border: `1px solid ${PALETTE.rule}`,
                borderLeft: `4px solid ${PALETTE.orange}`,
                borderRadius: 6,
                padding: '22px 24px',
                opacity: p,
                transform: `translateX(${(1 - p) * 20}px)`,
                boxShadow: '0 10px 26px rgba(19,38,56,0.05)',
              }}
            >
              <div style={{fontFamily: FONTS.serif, fontSize: 44, color: PALETTE.navy, lineHeight: 1}}>{item.num}</div>
              <div style={{fontSize: 17, fontWeight: 700, color: PALETTE.orange, marginTop: 8}}>{item.label}</div>
              <div style={{fontSize: 15, color: PALETTE.slate, lineHeight: 1.45, marginTop: 6}}>{item.detail}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const Scene3Question: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const qIn = spring({frame: Math.max(0, frame - 8), fps, config: {damping: 20, stiffness: 120}});
  const vidIn = spring({frame: Math.max(0, frame - 26), fps, config: {damping: 22, stiffness: 120}});

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="CASE Q007 · INVESTIGATION OBJECTIVE" rightTag="Q007 GUIDED WALKTHROUGH" />

      <div
        style={{
          position: 'absolute',
          left: 88,
          top: 120,
          right: 88,
          opacity: qIn,
          transform: `translateY(${(1 - qIn) * 14}px)`,
        }}
      >
        <div style={{fontSize: 13, fontWeight: 700, letterSpacing: '0.14em', color: PALETTE.orange}}>
          QUESTION Q007 · TRANSACTION PROCESSING SYSTEM (TPS)
        </div>
        <h2
          style={{
            fontFamily: FONTS.serif,
            fontSize: 46,
            lineHeight: 1.15,
            margin: '10px 0 0',
            color: PALETTE.navy,
            maxWidth: 1450,
          }}
        >
          Does a transaction correction log establish financial integrity?
        </h2>
      </div>

      <div
        style={{
          position: 'absolute',
          left: 88,
          right: 88,
          top: 256,
          height: 676,
          opacity: vidIn,
          transform: `translateY(${(1 - vidIn) * 18}px)`,
        }}
      >
        <AppFrame caption="Blindspot Workspace · Q007 Guided Walkthrough (Chapter 1)" style={{width: '100%', height: '100%'}}>
          <OffthreadVideo
            src={staticFile('captures/02_q007_walkthrough.mp4')}
            startFrom={0}
            style={{width: '100%', height: '100%', objectFit: 'cover'}}
          />
        </AppFrame>
      </div>
    </div>
  );
};

export const Scene4RetrievalMiss: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const p1 = spring({frame: Math.max(0, frame - 10), fps, config: {damping: 20, stiffness: 130}});
  const p2 = spring({frame: Math.max(0, frame - 42), fps, config: {damping: 20, stiffness: 130}});

  const selectedDocs = [
    {id: 'FUJ00090327', desc: 'TPS HR SAP Summarisation & Transaction Interface', count: '11 cited passages'},
    {id: 'FUJ00001627', desc: 'TPS Reconciliation & Incident Management (earlier spec)', count: '8 cited passages'},
    {id: 'POL00043734', desc: 'ICL Pathway TPS Reconciliation & Incident Mgmt v0.x', count: '4 cited passages'},
  ];

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="SAVED BENCHMARK · ADAPTIVE RETRIEVAL ON Q007" rightTag="54-RECORD SELECTION" />

      <div style={{position: 'absolute', left: 88, top: 124, right: 88, display: 'grid', gridTemplateColumns: '1.15fr 0.85fr', gap: 36}}>
        {/* Left: Actual saved adaptive retrieval citations */}
        <div
          style={{
            backgroundColor: PALETTE.white,
            border: `1px solid ${PALETTE.rule}`,
            borderRadius: 8,
            padding: 34,
            opacity: p1,
            boxShadow: '0 14px 36px rgba(19,38,56,0.06)',
          }}
        >
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18}}>
            <span style={{fontSize: 13, fontWeight: 700, letterSpacing: '0.12em', color: PALETTE.blue}}>
              ADAPTIVE RETRIEVAL SELECTION (SAVANT HIGH)
            </span>
            <span
              style={{
                fontFamily: FONTS.mono,
                fontSize: 13,
                backgroundColor: '#f8ebe6',
                color: PALETTE.orange,
                padding: '4px 10px',
                borderRadius: 4,
                fontWeight: 700,
              }}
            >
              0 / 3 REQUIRED PASSAGES
            </span>
          </div>

          <h3 style={{fontFamily: FONTS.serif, fontSize: 32, margin: '0 0 12px', color: PALETTE.navy}}>
            54 records selected — 23 passages cited across 3 other files
          </h3>
          <p style={{fontSize: 17, color: PALETTE.slate, lineHeight: 1.5, margin: '0 0 22px'}}>
            Retrieval surfaced related TPS reconciliation documents, but the S80 specification holding all three target
            passages was outside its 54-record window.
          </p>

          <div style={{display: 'flex', flexDirection: 'column', gap: 14}}>
            {selectedDocs.map((d) => (
              <div
                key={d.id}
                style={{
                  backgroundColor: PALETTE.paperWarm,
                  border: `1px solid ${PALETTE.rule}`,
                  borderLeft: `4px solid ${PALETTE.blue}`,
                  borderRadius: 4,
                  padding: '14px 18px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <div>
                  <div style={{fontFamily: FONTS.mono, fontSize: 15, fontWeight: 700, color: PALETTE.navy}}>{d.id}</div>
                  <div style={{fontSize: 14, color: PALETTE.slate, marginTop: 2}}>{d.desc}</div>
                </div>
                <span style={{fontFamily: FONTS.mono, fontSize: 13, color: PALETTE.blue}}>{d.count}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Right: The absent specification */}
        <div
          style={{
            backgroundColor: PALETTE.paperWarm,
            border: `2px dashed ${PALETTE.orange}`,
            borderRadius: 8,
            padding: 36,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            opacity: p2,
            transform: `translateY(${(1 - p2) * 18}px)`,
          }}
        >
          <div>
            <div style={{fontSize: 13, fontWeight: 700, letterSpacing: '0.12em', color: PALETTE.orange}}>
              ABSENT FROM RETRIEVAL SELECTION
            </div>
            <div style={{fontFamily: FONTS.mono, fontSize: 42, fontWeight: 700, color: PALETTE.navy, marginTop: 14}}>
              FUJ00001967
            </div>
            <div style={{fontSize: 18, color: PALETTE.slate, marginTop: 6}}>
              TPS Reconciliation &amp; Incident Management · Ref: CS/PRO/111 v5.0 (17/10/2005)
            </div>
          </div>

          <div
            style={{
              backgroundColor: PALETTE.white,
              border: `1px solid ${PALETTE.rule}`,
              borderRadius: 6,
              padding: 24,
              marginTop: 28,
            }}
          >
            <div style={{fontSize: 14, color: PALETTE.slate, textTransform: 'uppercase', letterSpacing: '0.08em'}}>
              Adaptive retrieval on Q007
            </div>
            <div style={{fontFamily: FONTS.serif, fontSize: 54, color: PALETTE.orange, marginTop: 4}}>
              0 / 3 required passages
            </div>
            <div style={{fontSize: 15, color: PALETTE.slate, marginTop: 8}}>
              0 / 1 required documents · 12 / 23 passages recovered across the other 7 questions.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
