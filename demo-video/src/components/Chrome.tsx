import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONTS, PALETTE} from '../styles';

export const PaperBackdrop: React.FC<{children: React.ReactNode}> = ({children}) => {
  return (
    <div
      style={{
        width: 1920,
        height: 1080,
        backgroundColor: PALETTE.paper,
        backgroundImage:
          'linear-gradient(to right, rgba(19,38,56,0.035) 1px, transparent 1px), linear-gradient(to bottom, rgba(19,38,56,0.035) 1px, transparent 1px)',
        backgroundSize: '48px 48px',
        color: PALETTE.navy,
        fontFamily: FONTS.sans,
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {children}
    </div>
  );
};

export const TopJournalBar: React.FC<{section: string; rightTag?: string}> = ({section, rightTag}) => {
  return (
    <div
      style={{
        position: 'absolute',
        top: 36,
        left: 72,
        right: 72,
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        borderBottom: `1px solid ${PALETTE.rule}`,
        paddingBottom: 14,
        zIndex: 20,
      }}
    >
      <div style={{display: 'flex', alignItems: 'center', gap: 16}}>
        <span style={{fontFamily: FONTS.serif, fontSize: 26, fontWeight: 700, letterSpacing: '-0.02em'}}>
          Blindspot <span style={{color: PALETTE.orange}}>//</span>
        </span>
        <span
          style={{
            fontSize: 13,
            letterSpacing: '0.12em',
            textTransform: 'uppercase',
            color: PALETTE.slate,
            fontWeight: 600,
          }}
        >
          {section}
        </span>
      </div>
      {rightTag ? (
        <span
          style={{
            fontFamily: FONTS.mono,
            fontSize: 13,
            color: PALETTE.navy,
            backgroundColor: PALETTE.paperWarm,
            border: `1px solid ${PALETTE.rule}`,
            padding: '5px 12px',
            borderRadius: 4,
          }}
        >
          {rightTag}
        </span>
      ) : null}
    </div>
  );
};

export const AppFrame: React.FC<{
  children: React.ReactNode;
  caption?: string;
  style?: React.CSSProperties;
}> = ({children, caption, style}) => {
  return (
    <div
      style={{
        border: `1px solid ${PALETTE.rule}`,
        backgroundColor: PALETTE.white,
        borderRadius: 8,
        overflow: 'hidden',
        boxShadow: '0 22px 54px rgba(19, 38, 56, 0.10)',
        display: 'flex',
        flexDirection: 'column',
        ...style,
      }}
    >
      <div
        style={{
          height: 32,
          backgroundColor: PALETTE.paperWarm,
          borderBottom: `1px solid ${PALETTE.rule}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 14px',
        }}
      >
        <div style={{display: 'flex', gap: 7}}>
          <span style={{width: 9, height: 9, borderRadius: '50%', backgroundColor: '#d0c9bc'}} />
          <span style={{width: 9, height: 9, borderRadius: '50%', backgroundColor: '#d0c9bc'}} />
          <span style={{width: 9, height: 9, borderRadius: '50%', backgroundColor: '#d0c9bc'}} />
        </div>
        <span style={{fontFamily: FONTS.mono, fontSize: 11, color: PALETTE.slate}}>
          {caption || 'Blindspot Data Journal · Recorded Horizon Archive'}
        </span>
        <span style={{width: 40}} />
      </div>
      <div style={{position: 'relative', flex: 1, overflow: 'hidden', backgroundColor: PALETTE.paper}}>{children}</div>
    </div>
  );
};

export const SubtitleBar: React.FC<{text: string; frame: number; leadInFrames: number; durationFrames: number}> = ({
  text,
  frame,
  leadInFrames,
  durationFrames,
}) => {
  const {fps} = useVideoConfig();
  const sentences = React.useMemo(
    () =>
      text
        .split(/(?<=[.?!])\s+/)
        .map((s) => s.trim())
        .filter(Boolean),
    [text]
  );
  const rel = frame - leadInFrames;
  const activeDur = Math.max(30, durationFrames - leadInFrames - 18);
  if (rel < 0 || rel > activeDur + 12) return null;

  const totalChars = sentences.reduce((a, s) => a + s.length, 0) || 1;
  let acc = 0;
  let currentSentence = sentences[0] || text;
  for (const s of sentences) {
    const seg = (s.length / totalChars) * activeDur;
    if (rel >= acc && rel <= acc + seg + 6) {
      currentSentence = s;
      break;
    }
    acc += seg;
  }

  const opacity = interpolate(rel, [0, 8, activeDur - 6, activeDur + 10], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const rise = spring({frame: Math.max(0, rel), fps, config: {damping: 20, stiffness: 180}});

  return (
    <div
      style={{
        position: 'absolute',
        bottom: 34,
        left: 0,
        right: 0,
        display: 'flex',
        justifyContent: 'center',
        zIndex: 50,
        opacity,
        transform: `translateY(${(1 - rise) * 8}px)`,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          maxWidth: 1180,
          backgroundColor: 'rgba(251, 248, 242, 0.94)',
          border: `1px solid ${PALETTE.rule}`,
          borderRadius: 6,
          padding: '11px 24px',
          fontSize: 22,
          lineHeight: 1.38,
          fontWeight: 500,
          color: PALETTE.navy,
          textAlign: 'center',
          boxShadow: '0 8px 24px rgba(19, 38, 56, 0.08)',
        }}
      >
        {currentSentence}
      </div>
    </div>
  );
};
