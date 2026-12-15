import React from 'react';
import {Composition} from 'remotion';
import manifest from './narration_manifest.json';
import {BlindspotFilm, BlindspotSocial} from './BlindspotFilm';

const socialFrames = ['s01', 's03', 's06', 's09']
  .map((id) => manifest.scenes.find((s) => s.id === id)?.durationFrames || 0)
  .reduce((a, b) => a + b, 0);

export const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="BlindspotMain"
        component={BlindspotFilm}
        durationInFrames={manifest.totalFrames}
        fps={manifest.fps}
        width={1920}
        height={1080}
      />
      <Composition
        id="BlindspotSocial"
        component={BlindspotSocial}
        durationInFrames={socialFrames}
        fps={manifest.fps}
        width={1920}
        height={1080}
      />
    </>
  );
};
