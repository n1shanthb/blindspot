import React from 'react';
import {Audio, Sequence, staticFile, useCurrentFrame} from 'remotion';
import manifest from './narration_manifest.json';
import {PaperBackdrop, SubtitleBar} from './components/Chrome';
import {Scene1Overlooked, Scene2RealArchive, Scene3Question, Scene4RetrievalMiss} from './scenes/Scenes1to4';
import {
  Scene5FullContext,
  Scene6WhatChanges,
  Scene7CrossRelease,
  Scene8MeasuredResults,
  Scene9Closing,
} from './scenes/Scenes5to9';

const SCENE_COMPONENTS: Record<string, React.FC> = {
  s01: Scene1Overlooked,
  s02: Scene2RealArchive,
  s03: Scene3Question,
  s04: Scene4RetrievalMiss,
  s05: Scene5FullContext,
  s06: Scene6WhatChanges,
  s07: Scene7CrossRelease,
  s08: Scene8MeasuredResults,
  s09: Scene9Closing,
};

const SCENE_SFX: Record<string, {file: string; frame: number}[]> = {
  s01: [{file: 'sfx/reveal.mp3', frame: 130}],
  s02: [{file: 'sfx/transition.mp3', frame: 0}],
  s03: [{file: 'sfx/transition.mp3', frame: 0}],
  s04: [{file: 'sfx/reveal.mp3', frame: 40}],
  s05: [
    {file: 'sfx/highlight.mp3', frame: 12},
    {file: 'sfx/highlight.mp3', frame: 112},
    {file: 'sfx/highlight.mp3', frame: 212},
  ],
  s06: [{file: 'sfx/benchmark.mp3', frame: 115}],
  s07: [{file: 'sfx/transition.mp3', frame: 0}],
  s08: [{file: 'sfx/benchmark.mp3', frame: 15}],
  s09: [{file: 'sfx/reveal.mp3', frame: 102}],
};

const SceneWrapper: React.FC<{
  scene: (typeof manifest.scenes)[number];
}> = ({scene}) => {
  const frame = useCurrentFrame();
  const Comp = SCENE_COMPONENTS[scene.id];
  const sfxList = SCENE_SFX[scene.id] || [];

  return (
    <PaperBackdrop>
      <Comp />
      <Sequence from={scene.leadInFrames}>
        <Audio src={staticFile(scene.audioFile)} volume={0.95} />
      </Sequence>
      {sfxList.map((s, idx) => (
        <Sequence key={`${scene.id}-sfx-${idx}`} from={s.frame} durationInFrames={20}>
          <Audio src={staticFile(s.file)} volume={0.45} />
        </Sequence>
      ))}
      <SubtitleBar
        text={scene.text}
        frame={frame}
        leadInFrames={scene.leadInFrames}
        durationFrames={scene.durationFrames}
      />
    </PaperBackdrop>
  );
};

export const BlindspotFilm: React.FC = () => {
  return (
    <>
      {manifest.scenes.map((sc) => (
        <Sequence key={sc.id} from={sc.startFrame} durationInFrames={sc.durationFrames}>
          <SceneWrapper scene={sc} />
        </Sequence>
      ))}
    </>
  );
};

// Optional 36-second social cut: Scene 1 -> Scene 5 (compact) -> Scene 6 -> Scene 9
export const BlindspotSocial: React.FC = () => {
  const socialIds = ['s01', 's03', 's06', 's09'];
  let cursor = 0;
  const items = socialIds.map((id) => {
    const sc = manifest.scenes.find((s) => s.id === id)!;
    const start = cursor;
    cursor += sc.durationFrames;
    return {sc, start};
  });

  return (
    <>
      {items.map(({sc, start}) => (
        <Sequence key={`social-${sc.id}`} from={start} durationInFrames={sc.durationFrames}>
          <SceneWrapper scene={sc} />
        </Sequence>
      ))}
    </>
  );
};
