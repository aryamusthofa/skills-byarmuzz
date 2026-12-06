// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import tl from './timeline.json';
const ease = (t: number) => t * t * (3 - 2 * t);
const COL: any = {black: '#000', white: '#fff', dusk: '#0b1530'};
export const Overlay: React.FC = () => {
  const f = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const st: React.CSSProperties = {};
  let on = false;
  const hf = tl.hero[0].f0;
  if (f >= hf && f < hf + 6) { on = true; st.background = '#fff'; st.opacity = 0.6 * (1 - (f - hf) / 6); }
  if (f < 8) { on = true; st.background = '#000'; st.opacity = 1 - f / 8; }
  for (const T of tl.trans) {
    const d = Math.abs(f - T.f);
    if (d >= T.w) continue;
    on = true;
    if (T.type === 'wipe') {
      st.background = '#0b1530'; st.opacity = 1;
      st.clipPath = f < T.f ? `inset(0 ${(1 - (f - (T.f - T.w)) / T.w) * 100}% 0 0)` : `inset(0 0 0 ${((f - T.f) / T.w) * 100}%)`;
    } else if (T.type === 'iris') {
      const R = (Math.hypot(width, height) / 2) * (d / T.w);
      st.background = `radial-gradient(circle at 50% 50%,transparent ${R}px,#000 ${R + 1.5}px)`; st.opacity = 1;
    } else { st.background = COL[T.type]; st.opacity = ease(1 - d / T.w); }
  }
  return on ? <AbsoluteFill style={st} /> : null;
};
