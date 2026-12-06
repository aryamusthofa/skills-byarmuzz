// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import tl from './timeline.json';
import {HOOK_1, HOOK_2, LOCATION, OUTRO, HERO_ASPECT} from './config';

const FONT = 'Impact, "Arial Black", Haettenschweiler, sans-serif';
const OUTLINE = 'drop-shadow(8px 0 0 #fff) drop-shadow(-8px 0 0 #fff) drop-shadow(0 8px 0 #fff) drop-shadow(0 -8px 0 #fff) drop-shadow(0 24px 32px rgba(0,0,0,.5))';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

const Word: React.FC<{t0: number; t1: number; x: number; y: number; size: number; text: string; color?: string; from?: 'left' | 'pop'}> = ({t0, t1, x, y, size, text, color = '#fff', from = 'pop'}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  if (f < t0 || f > t1) return null;
  const sp = spring({frame: f - t0, fps, config: {damping: 8, stiffness: 170, mass: .7}});
  const out = interpolate(f, [t1 - 8, t1], [0, 1], clamp);
  const sc = interpolate(sp, [0, 1], [2.4, 1]) * (1 - out * .3);
  const rot = interpolate(sp, [0, 1], [-5, 0]);
  const tx = from === 'left' ? interpolate(sp, [0, 1], [-400, 0]) - out * 500 : 0;
  return (
    <div style={{position: 'absolute', left: x, top: y, transform: `translateX(${tx}px) rotate(${rot}deg) scale(${sc})`, transformOrigin: '0 50%', opacity: 1 - out,
      fontFamily: FONT, fontWeight: 900, fontSize: size, color, letterSpacing: 2, whiteSpace: 'nowrap',
      WebkitTextStroke: `${size * .09}px #0b1530`, paintOrder: 'stroke fill', textShadow: '0 10px 30px rgba(0,0,0,.45)'} as React.CSSProperties}>
      {text}
    </div>
  );
};

export const Hero: React.FC = () => {
  const f = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const h0 = tl.hero[0].f0, h1 = tl.hero[0].f1;
  const lt = interpolate(f, [168, 182, 236, 250], [0, 1, 1, 0], clamp);
  return (
    <AbsoluteFill>
      {tl.hero.map((m) => {
        if (f < m.f0 || f > m.f1) return null;
        const l = f - m.f0;
        const sp = spring({frame: l, fps, config: {damping: 9, stiffness: 150, mass: .8}});
        const out = m.id === 'outro' ? 0 : interpolate(f, [m.f1 - 10, m.f1], [0, 1], clamp);
        const h = m.h * height, w = h * HERO_ASPECT;
        let tx = 0, ty = 0, sc = 1, rot = 0;
        if (m.enter === 'pop') { sc = interpolate(sp, [0, 1], [.35, 1]); ty = interpolate(sp, [0, 1], [h * .25, 0]); rot = interpolate(sp, [0, 1], [-10, 0]); }
        if (m.enter === 'rise') { ty = interpolate(sp, [0, 1], [h, 0]); }
        if (m.enter === 'fly') {
          const u = l / (m.f1 - m.f0);
          tx = interpolate(u, [0, 1], [width * .75, -width * .75]); rot = interpolate(u, [0, .5, 1], [-12, 0, 12]); sc = interpolate(u, [0, .5, 1], [.8, 1.15, .8]);
        }
        ty += Math.sin(f / 6) * h * .008 + out * h * .4; rot += Math.sin(f / 9) * 1.5; sc *= 1 - out * .25;
        return (
          <Img key={m.id} src={staticFile('man.png')} style={{position: 'absolute', left: m.x * width - w / 2 + tx, bottom: 0, height: h, width: w,
            transformOrigin: '50% 100%', transform: `translateY(${ty}px) rotate(${rot}deg) scale(${sc})`, filter: OUTLINE, opacity: 1 - out}} />
        );
      })}
      {/* HOOK: teks slam sinkron dengan boom di frame 21 */}
      <Word t0={h0} t1={h1 - 4} x={width * .05} y={height * .14} size={height * .26} text={HOOK_1} color="#ffd23f" from="pop" />
      {HOOK_2.map((t, i) => (<Word key={t} t0={h0 + 10 + i * 8} t1={h1 - 4} x={width * .05} y={height * (.46 + i * .13)} size={height * .1} text={t} from="left" />))}
      {/* lower third di shot orbit */}
      {lt > 0 && (
        <div style={{position: 'absolute', left: 0, bottom: height * .1, transform: `translateX(${(1 - lt) * -700}px)`, background: '#d9622b', color: '#fff', fontFamily: FONT, fontSize: height * .05, padding: '10px 36px 10px 60px', letterSpacing: 3}}>
          {LOCATION}
        </div>
      )}
      <Word t0={782} t1={896} x={width * .04} y={height * .3} size={height * .15} text={OUTRO} color="#ffd23f" from="pop" />
    </AbsoluteFill>
  );
};
