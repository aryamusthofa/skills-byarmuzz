// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
import React, {useLayoutEffect, useRef} from 'react';
import {AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import tl from './timeline.json';
import {createScene} from './scene';
import {Overlay} from './Overlay';
import {Hero} from './Hero';
import {Captions} from './Captions';

const T: any = tl;
const clampE = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
// Ducking: saat ada narasi (vo dengan file), SFX/ambience turun ke T.duck.
const duckAt = (frame: number) => {
  const d = T.duck ?? 0.5; let m = 1;
  for (const v of T.vo || []) if (v.file) m = Math.min(m, interpolate(frame, [v.f - 6, v.f, v.f1, v.f1 + 10], [1, d, d, 1], clampE));
  return m;
};

// Adegan = fungsi murni dari frame. Visual (scene.ts), transisi (Overlay), karakter/teks (Hero),
// subtitle (Captions) dan suara (cues) semuanya dibaca dari src/timeline.json.
export const Main: React.FC = () => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const sc = useRef<any>(null);
  useLayoutEffect(() => { sc.current = createScene(ref.current, width, height); return () => sc.current?.dispose(); }, [width, height]);
  useLayoutEffect(() => { sc.current?.renderFrame(frame); }, [frame, width, height]);
  const last = T.cues.filter((c: any) => c.t === 'boom' && c.f <= frame).map((c: any) => c.f).pop();
  const punch = last === undefined ? 1 : 1 + 0.07 * Math.exp(-(frame - last) / 6);   // zoom-punch tiap boom
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <AbsoluteFill style={{transform: `scale(${punch})`}}>
        <canvas ref={ref} width={width} height={height} style={{width, height}} />
        <Hero />
      </AbsoluteFill>
      <Captions />
      <Overlay />
      {T.cues.map((c: any, i: number) => {
        const isVo = c.t === 'vo';
        return (
          <Sequence key={i} from={c.f}>
            <Audio src={staticFile(isVo ? c.file : `sfx/${c.t}.wav`)} volume={(lf: number) => c.v * (isVo ? 1 : duckAt(lf + c.f))} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
