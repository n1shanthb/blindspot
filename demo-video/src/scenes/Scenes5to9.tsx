import React from 'react';
import {Easing, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {AppFrame, TopJournalBar} from '../components/Chrome';
import {FONTS, PALETTE} from '../styles';

export const Scene5FullContext: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  // Sequential reveal of the 3 verified passages synced to narration:
  // ~0-115: Delivery, ~115-210: Escalation, ~210+: Verification limit
  const activeIdx = frame < 115 ? 0 : frame < 215 ? 1 : 2;
  const showReader = frame >= 240;

  const passages = [
    {
      cat: 'DELIVERY',
      id: 'D031-P014 · offsets 8447..9123',
      quote:
        'S80 introduces the process whereby Post Office Ltd forward transaction corrections from POLFS to Fujitsu... A daily transaction corrections file is received from POLFS and a log file is created',
      color: PALETTE.blue,
      startFrame: 12,
    },
    {
      cat: 'ESCALATION',
      id: 'D031-P015 · offsets 9027..9738',
      quote:
        'Should there be any transaction corrections which cannot be delivered to the individual branch, Fujitsu MSU will raise a BIM report and inform POL Finance of this exception in line with the Day J Service Level Target',
      color: PALETTE.blue,
      startFrame: 112,
    },
    {
      cat: 'VERIFICATION LIMIT',
      id: 'D031-P012 · offsets 7163..7928',
      quote:
        'there is no formal reconciliation produced between the POLFS and POLMIS transaction stream. The POLMIS stream should therefore not be used to verify financial integrity',
      color: PALETTE.orange,
      startFrame: 212,
    },
  ];

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="FULL-CONTEXT DISCOVERY · SOURCE: FUJ00001967" rightTag="3 / 3 VERIFIED PASSAGES" />

      {/* Left: Actual Q007 Walkthrough -> Archival Source Reader */}
      <div style={{position: 'absolute', left: 72, top: 112, width: 1020, height: 820}}>
        <AppFrame
          caption={
            showReader
              ? 'Archival Source Reader · FUJ00001967 (CS/PRO/111 v5.0)'
              : 'Blindspot Workspace · Q007 Guided Walkthrough'
          }
          style={{width: '100%', height: '100%'}}
        >
          {showReader ? (
            <OffthreadVideo
              src={staticFile('captures/03_source_reader.mp4')}
              startFrom={90}
              style={{width: '100%', height: '100%', objectFit: 'contain'}}
            />
          ) : (
            <OffthreadVideo
              src={staticFile('captures/02_q007_walkthrough.mp4')}
              startFrom={60}
              style={{width: '100%', height: '100%', objectFit: 'contain'}}
            />
          )}
        </AppFrame>
      </div>

      {/* Right: Sequential verified passages from FUJ00001967 */}
      <div
        style={{
          position: 'absolute',
          right: 72,
          top: 112,
          width: 720,
          display: 'flex',
          flexDirection: 'column',
          gap: 16,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '10px 16px',
            backgroundColor: PALETTE.paperWarm,
            border: `1px solid ${PALETTE.rule}`,
            borderRadius: 6,
          }}
        >
          <span style={{fontFamily: FONTS.mono, fontSize: 14, fontWeight: 700, color: PALETTE.navy}}>
            Source: FUJ00001967 (17/10/2005)
          </span>
          <span style={{fontFamily: FONTS.mono, fontSize: 12, color: PALETTE.slate}}>SHA-256 7e73c624…</span>
        </div>

        {passages.map((p, i) => {
          const vis = spring({frame: Math.max(0, frame - p.startFrame), fps, config: {damping: 20, stiffness: 130}});
          const isActive = i === activeIdx;
          return (
            <div
              key={p.cat}
              style={{
                backgroundColor: PALETTE.white,
                border: `1px solid ${isActive ? p.color : PALETTE.rule}`,
                borderLeft: `5px solid ${p.color}`,
                borderRadius: 6,
                padding: '18px 22px',
                opacity: vis * (isActive ? 1 : 0.72),
                transform: `translateX(${(1 - vis) * 20}px)`,
                boxShadow: isActive ? '0 14px 30px rgba(19,38,56,0.08)' : 'none',
              }}
            >
              <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8}}>
                <span style={{fontSize: 13, fontWeight: 800, letterSpacing: '0.12em', color: p.color}}>{p.cat}</span>
                <span style={{fontFamily: FONTS.mono, fontSize: 12, color: PALETTE.slate}}>{p.id}</span>
              </div>
              <div
                style={{
                  fontFamily: FONTS.serif,
                  fontSize: 18,
                  lineHeight: 1.44,
                  color: PALETTE.navy,
                  backgroundColor: isActive ? 'rgba(247, 229, 153, 0.42)' : 'transparent',
                  padding: isActive ? '6px 8px' : 0,
                  borderRadius: 4,
                }}
              >
                “{p.quote}”
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const Scene6WhatChanges: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const splitIn = spring({frame: Math.max(0, frame - 8), fps, config: {damping: 20, stiffness: 130}});
  const verdictIn = spring({frame: Math.max(0, frame - 115), fps, config: {damping: 18, stiffness: 140}});

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="EVIDENCE INTERPRETATION · Q007 COMPARISON" rightTag="SAME MODEL · SAME QUESTION" />

      <div
        style={{
          position: 'absolute',
          left: 120,
          right: 120,
          top: 148,
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: 44,
          opacity: splitIn,
          transform: `translateY(${(1 - splitIn) * 18}px)`,
        }}
      >
        {/* Left: Adaptive retrieval */}
        <div
          style={{
            backgroundColor: PALETTE.white,
            border: `1px solid ${PALETTE.rule}`,
            borderTop: `5px solid ${PALETTE.blue}`,
            borderRadius: 8,
            padding: 40,
            boxShadow: '0 12px 32px rgba(19,38,56,0.05)',
          }}
        >
          <div style={{fontSize: 14, fontWeight: 700, letterSpacing: '0.12em', color: PALETTE.blue}}>
            ADAPTIVE RETRIEVAL (54 RECORDS)
          </div>
          <div style={{fontFamily: FONTS.serif, fontSize: 88, color: PALETTE.navy, lineHeight: 1.05, marginTop: 18}}>
            0/3
          </div>
          <div style={{fontSize: 20, fontWeight: 600, color: PALETTE.slate, marginTop: 6}}>
            Required passages recovered on Q007
          </div>
          <p style={{fontSize: 17, color: PALETTE.slate, lineHeight: 1.5, marginTop: 18}}>
            Missed <code>FUJ00001967</code> completely — leaving out the S80 delivery log, Day J escalation, and the
            POLMIS verification warning.
          </p>
        </div>

        {/* Right: Full context */}
        <div
          style={{
            backgroundColor: PALETTE.white,
            border: `1px solid ${PALETTE.rule}`,
            borderTop: `5px solid ${PALETTE.orange}`,
            borderRadius: 8,
            padding: 40,
            boxShadow: '0 18px 40px rgba(19,38,56,0.08)',
          }}
        >
          <div style={{fontSize: 14, fontWeight: 700, letterSpacing: '0.12em', color: PALETTE.orange}}>
            FULL CONTEXT (434 RECORDS)
          </div>
          <div style={{fontFamily: FONTS.serif, fontSize: 88, color: PALETTE.orange, lineHeight: 1.05, marginTop: 18}}>
            3/3
          </div>
          <div style={{fontSize: 20, fontWeight: 600, color: PALETTE.navy, marginTop: 6}}>
            Required passages recovered on Q007
          </div>
          <p style={{fontSize: 17, color: PALETTE.slate, lineHeight: 1.5, marginTop: 18}}>
            Surfaced Delivery (<code>D031-P014</code>), Escalation (<code>D031-P015</code>), and Verification Limit (
            <code>D031-P012</code>) together from <code>FUJ00001967</code>.
          </p>
        </div>
      </div>

      {/* Bottom key takeaway */}
      <div
        style={{
          position: 'absolute',
          left: 120,
          right: 120,
          top: 635,
          backgroundColor: PALETTE.navy,
          color: PALETTE.paper,
          borderRadius: 8,
          padding: '34px 48px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          opacity: verdictIn,
          transform: `translateY(${(1 - verdictIn) * 16}px)`,
        }}
      >
        <div style={{fontFamily: FONTS.serif, fontSize: 44, letterSpacing: '-0.01em'}}>
          Successful delivery <span style={{color: '#f28b5b'}}>≠</span> verified financial integrity
        </div>
        <div style={{fontFamily: FONTS.mono, fontSize: 14, color: '#cbd5df', textAlign: 'right'}}>
          QUALIFICATION PRESERVED FOR HUMAN REVIEW
        </div>
      </div>
    </div>
  );
};

export const Scene7CrossRelease: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const cardIn = spring({frame, fps, config: {damping: 20, stiffness: 120}});

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="CROSS-RELEASE CASE C1 · 2008 & 2010" rightTag="DEFECTS ≠ PROVEN CAUSATION" />

      <div style={{position: 'absolute', left: 72, top: 112, width: 1180, height: 820, opacity: cardIn}}>
        <AppFrame caption="Blindspot Workspace · C1 Cross-Release Walkthrough & Evidence Graph" style={{width: '100%', height: '100%'}}>
          <OffthreadVideo
            src={staticFile('captures/04_c1_walkthrough.mp4')}
            style={{width: '100%', height: '100%', objectFit: 'contain'}}
          />
        </AppFrame>
      </div>

      <div
        style={{
          position: 'absolute',
          right: 72,
          top: 112,
          width: 556,
          display: 'flex',
          flexDirection: 'column',
          gap: 18,
        }}
      >
        <div
          style={{
            backgroundColor: PALETTE.white,
            border: `1px solid ${PALETTE.rule}`,
            borderLeft: `4px solid ${PALETTE.blue}`,
            borderRadius: 6,
            padding: '22px 24px',
          }}
        >
          <div style={{fontFamily: FONTS.mono, fontSize: 13, color: PALETTE.blue, fontWeight: 700}}>
            2008 — LEGACY HORIZON T80
          </div>
          <div style={{fontFamily: FONTS.serif, fontSize: 28, color: PALETTE.navy, marginTop: 6}}>POL00001313</div>
          <p style={{fontSize: 15, color: PALETTE.slate, lineHeight: 1.48, margin: '8px 0 0'}}>
            Branch 106129 (+186.73) linked to known software problem <code>PC0153498</code> (Defect Cause 14: Development
            - Code).
          </p>
        </div>

        <div
          style={{
            backgroundColor: PALETTE.white,
            border: `1px solid ${PALETTE.rule}`,
            borderLeft: `4px solid ${PALETTE.orange}`,
            borderRadius: 6,
            padding: '22px 24px',
          }}
        >
          <div style={{fontFamily: FONTS.mono, fontSize: 13, color: PALETTE.orange, fontWeight: 700}}>
            2010 — HORIZON ONLINE HNG-X
          </div>
          <div style={{fontFamily: FONTS.serif, fontSize: 28, color: PALETTE.navy, marginTop: 6}}>POL00028898</div>
          <p style={{fontSize: 15, color: PALETTE.slate, lineHeight: 1.48, margin: '8px 0 0'}}>
            FAD 138824 (23.97) office rollover defect referencing KEL <code>wrightm33145J</code>; branch accounts
            require correction.
          </p>
        </div>

        <div
          style={{
            backgroundColor: PALETTE.paperWarm,
            border: `1px solid ${PALETTE.rule}`,
            borderRadius: 6,
            padding: '20px 24px',
          }}
        >
          <div style={{fontSize: 13, fontWeight: 700, letterSpacing: '0.1em', color: PALETTE.navy}}>
            EPISTEMIC BOUNDARY PRESERVED
          </div>
          <p style={{fontSize: 15, color: PALETTE.slate, lineHeight: 1.48, margin: '8px 0 0'}}>
            Contemporaneous tickets establish documented system defects — not shared code root cause or individual
            financial causation.
          </p>
        </div>
      </div>
    </div>
  );
};

export const Scene8MeasuredResults: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const barGrow = interpolate(frame, [15, 75], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const cardIn = spring({frame, fps, config: {damping: 22, stiffness: 120}});

  return (
    <div style={{width: '100%', height: '100%', position: 'relative'}}>
      <TopJournalBar section="MEASURED BENCHMARK · 8 DEVELOPMENT QUESTIONS" rightTag="FROZEN PASSAGE TARGETS" />

      <div style={{position: 'absolute', left: 72, top: 112, width: 1020, height: 820, opacity: cardIn}}>
        <AppFrame caption="Blindspot Benchmark · Evidence Discovery (15/23 vs 12/23)" style={{width: '100%', height: '100%'}}>
          <OffthreadVideo
            src={staticFile('captures/05_benchmark.mp4')}
            style={{width: '100%', height: '100%', objectFit: 'contain'}}
          />
        </AppFrame>
      </div>

      {/* Right animated benchmark summary + honest qualifications */}
      <div
        style={{
          position: 'absolute',
          right: 72,
          top: 112,
          width: 720,
          display: 'flex',
          flexDirection: 'column',
          gap: 18,
        }}
      >
        <div
          style={{
            backgroundColor: PALETTE.white,
            border: `1px solid ${PALETTE.rule}`,
            borderRadius: 8,
            padding: '26px 28px',
            boxShadow: '0 12px 32px rgba(19,38,56,0.06)',
          }}
        >
          <div style={{fontSize: 13, fontWeight: 700, letterSpacing: '0.12em', color: PALETTE.slate, marginBottom: 16}}>
            REQUIRED PASSAGE RECOVERY
          </div>

          <div style={{marginBottom: 16}}>
            <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 6}}>
              <strong style={{fontSize: 17}}>Full context (434 records)</strong>
              <strong style={{fontFamily: FONTS.mono, fontSize: 17, color: PALETTE.orange}}>15 / 23 — 65.2%</strong>
            </div>
            <div style={{height: 18, backgroundColor: '#ebe5da', borderRadius: 4, overflow: 'hidden'}}>
              <div style={{width: `${65.2 * barGrow}%`, height: '100%', backgroundColor: PALETTE.orange}} />
            </div>
          </div>

          <div style={{marginBottom: 18}}>
            <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 6}}>
              <strong style={{fontSize: 17}}>Adaptive retrieval (54 records)</strong>
              <strong style={{fontFamily: FONTS.mono, fontSize: 17, color: PALETTE.blue}}>12 / 23 — 52.2%</strong>
            </div>
            <div style={{height: 18, backgroundColor: '#ebe5da', borderRadius: 4, overflow: 'hidden'}}>
              <div style={{width: `${52.2 * barGrow}%`, height: '100%', backgroundColor: PALETTE.blue}} />
            </div>
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              paddingTop: 14,
              borderTop: `1px solid ${PALETTE.rule}`,
            }}
          >
            <div>
              <div style={{fontSize: 13, color: PALETTE.slate}}>SOURCE REFERENCE INTEGRITY</div>
              <div style={{fontFamily: FONTS.serif, fontSize: 34, color: PALETTE.navy}}>138 / 138</div>
            </div>
            <div style={{textAlign: 'right'}}>
              <div style={{fontSize: 13, color: PALETTE.slate}}>DISCOVERY INPUT TOKENS</div>
              <div style={{fontFamily: FONTS.serif, fontSize: 34, color: PALETTE.navy}}>4.35×</div>
            </div>
          </div>
        </div>

        {/* Readable qualifications */}
        <div
          style={{
            backgroundColor: PALETTE.paperWarm,
            border: `1px solid ${PALETTE.rule}`,
            borderLeft: `4px solid ${PALETTE.navy}`,
            borderRadius: 6,
            padding: '22px 26px',
          }}
        >
          <div style={{fontSize: 13, fontWeight: 700, letterSpacing: '0.12em', color: PALETTE.navy, marginBottom: 12}}>
            METHODOLOGICAL QUALIFICATIONS
          </div>
          <ul style={{margin: 0, paddingLeft: 20, fontSize: 16, lineHeight: 1.65, color: PALETTE.navy}}>
            <li>Development cases, frozen passage targets (not fresh held-out validation).</li>
            <li>4.35× discovery input tokens (2,655,748 vs 610,081).</li>
            <li>Net improvement concentrated in Q007 (3/3 vs 0/3).</li>
            <li>
              Automated relationship reconstruction: <strong>0/13</strong> (0/8 complete chains).
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
};

export const Scene9Closing: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  // Rapid readable montage (frames 0..105), then resolve to Blindspot branding (105..255)
  const showBrand = frame >= 105;
  const brandIn = spring({frame: Math.max(0, frame - 105), fps, config: {damping: 20, stiffness: 120}});
  const montageClips = [
    {src: 'captures/01_overview.mp4', label: 'Archive Timeline'},
    {src: 'captures/02_q007_walkthrough.mp4', label: 'Q007 Walkthrough'},
    {src: 'captures/03_source_reader.mp4', label: 'Source Reader'},
    {src: 'captures/05_benchmark.mp4', label: 'Discovery Benchmark'},
    {src: 'captures/06_report.mp4', label: 'Investigation Report'},
  ];
  const mIdx = Math.min(4, Math.floor(frame / 21));

  if (!showBrand) {
    const cur = montageClips[mIdx];
    return (
      <div style={{width: '100%', height: '100%', position: 'relative'}}>
        <TopJournalBar section={`BLINDSPOT WORKSPACE · ${cur.label.toUpperCase()}`} rightTag="NO-KEY RECORDED DEMO" />
        <div style={{position: 'absolute', left: 110, right: 110, top: 116, height: 820}}>
          <AppFrame caption={`Blindspot Data Journal · ${cur.label}`} style={{width: '100%', height: '100%'}}>
            {montageClips.map((mc, idx) =>
              idx === mIdx ? (
                <OffthreadVideo
                  key={mc.src}
                  src={staticFile(mc.src)}
                  startFrom={30}
                  style={{width: '100%', height: '100%', objectFit: 'contain'}}
                />
              ) : null
            )}
          </AppFrame>
        </div>
      </div>
    );
  }

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        textAlign: 'center',
        opacity: brandIn,
        transform: `translateY(${(1 - brandIn) * 16}px)`,
      }}
    >
      <div
        style={{
          fontSize: 15,
          fontWeight: 700,
          letterSpacing: '0.18em',
          textTransform: 'uppercase',
          color: PALETTE.orange,
          marginBottom: 18,
        }}
      >
        Evidence Discovery &amp; Human Review
      </div>
      <h1
        style={{
          fontFamily: FONTS.serif,
          fontSize: 82,
          margin: 0,
          color: PALETTE.navy,
          letterSpacing: '-0.02em',
        }}
      >
        Evidence before conclusions.
      </h1>
      <div
        style={{
          width: 96,
          height: 2,
          backgroundColor: PALETTE.rule,
          margin: '34px 0',
        }}
      />
      <div style={{fontFamily: FONTS.serif, fontSize: 38, fontWeight: 700, color: PALETTE.navy}}>
        Blindspot <span style={{color: PALETTE.orange}}>//</span>
      </div>
      <div style={{fontSize: 20, color: PALETTE.slate, marginTop: 10}}>Powered by SubQ Savant</div>
    </div>
  );
};
