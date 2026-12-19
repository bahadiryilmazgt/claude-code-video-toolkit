/**
 * Parallax — instant depth from one camera move applied at different rates.
 *
 *   <ParallaxCamera keys={[{ f: 0, x: 0, y: 0, zoom: 1 }, { f: 90, x: -120, y: 0, zoom: 1.08 }]}>
 *     <ParallaxLayer depth={0.3}><Sky /></ParallaxLayer>
 *     <ParallaxLayer depth={0.6}><Hills /></ParallaxLayer>
 *     <ParallaxLayer depth={1}><Hero /></ParallaxLayer>
 *     <ParallaxLayer depth={1.28}><Foreground /></ParallaxLayer>
 *   </ParallaxCamera>
 *
 * Camera zoom is interpolated in log space (lib/motion cameraTrack). depth 1 = moves
 * with the camera; < 1 = farther away; > 1 = foreground passing the lens.
 *
 * Adapted from claude-remotion-skill (motion-patterns §13, kids-animation-pilot
 * 5-plane camera) and claude-motion-design (log-space camera rule).
 */
import React, { createContext, useContext } from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { cameraTrack, CameraKey } from '../motion/keyframes';

const CamContext = createContext<{ x: number; y: number; zoom: number }>({ x: 0, y: 0, zoom: 1 });

export interface ParallaxCameraProps {
  keys: CameraKey[];
  children: React.ReactNode;
}

export const ParallaxCamera: React.FC<ParallaxCameraProps> = ({ keys, children }) => {
  const frame = useCurrentFrame();
  const cam = cameraTrack(keys, frame);
  return (
    <CamContext.Provider value={cam}>
      <AbsoluteFill style={{ overflow: 'hidden' }}>{children}</AbsoluteFill>
    </CamContext.Provider>
  );
};

export interface ParallaxLayerProps {
  /** 0 = fixed to the screen, 1 = moves with the camera, > 1 = foreground */
  depth: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}

export const ParallaxLayer: React.FC<ParallaxLayerProps> = ({ depth, style, children }) => {
  const cam = useContext(CamContext);
  const zoom = Math.exp(Math.log(cam.zoom) * depth);
  return (
    <AbsoluteFill style={{ transform: `translate(${cam.x * depth}px, ${cam.y * depth}px) scale(${zoom})`, ...style }}>
      {children}
    </AbsoluteFill>
  );
};
