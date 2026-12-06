// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import tl from './timeline.json';
import {SHOW_CAPTIONS} from './config';
// Subtitle dari vo[].text. Baris tanpa file rekaman ditampilkan 90 frame (3 dtk) sejak vo.f.
export const Captions: React.FC = () => {
  const f = useCurrentFrame();
  const {width, height} = useVideoConfig();
  if (!SHOW_CAPTIONS) return null;
  const T: any = tl;
  const v = (T.vo || []).find((x: any) => x.text && f >= x.f && f <= (x.f1 ?? x.f + 90));
  if (!v) return null;
  const end = v.f1 ?? v.f + 90;
  const o = interpolate(f, [v.f, v.f + 6, end - 6, end], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{justifyContent: 'flex-end', alignItems: 'center', paddingBottom: height * 0.07, opacity: o}}>
      <div style={{maxWidth: width * 0.8, textAlign: 'center', color: '#fff', fontFamily: 'Arial, sans-serif', fontWeight: 800, fontSize: height * 0.045,
        background: 'rgba(0,0,0,.55)', padding: '10px 24px', borderRadius: 12}}>{v.text}</div>
    </AbsoluteFill>
  );
};
