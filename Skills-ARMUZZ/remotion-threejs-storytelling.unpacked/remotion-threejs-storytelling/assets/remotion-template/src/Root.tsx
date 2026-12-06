// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
import React from 'react';
import {Composition} from 'remotion';
import {Main} from './Main';
import tl from './timeline.json';
export const Root: React.FC = () => (
  <Composition id="Main" component={Main} durationInFrames={tl.duration} fps={tl.fps} width={1920} height={1080} />
);
