// Детали для роликов из настоящих страниц. Размер кадра берётся из ролика, всё считается от его ширины.
// PageCam основан на PageCam.tsx из video-shotcraft (Apache-2.0): убраны жёсткие 1920x1080 и темы.
import React, { useState } from 'react';
import { AbsoluteFill, Easing, Img, cancelRender, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';

export const FONT = 'Golos';
export const ease = Easing.bezier(0.2, 0.75, 0.3, 1);
export const calm = Easing.bezier(0.33, 0, 0.15, 1);
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
/** 0..1 между кадрами a и b */
export const ph = (f: number, a: number, b: number, e: (x: number) => number = ease) => interpolate(f, [a, b], [0, 1], { ...clamp, easing: e });
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/** Ставится один раз в корне ролика: кадры не рисуются, пока шрифт не загружен. */
export const Fonts: React.FC = () => {
  useState(() => {
    const h = delayRender('шрифт Golos');
    new FontFace(FONT, `url(${staticFile('fonts/Golos.ttf')})`, { weight: '400 900' }).load()
      .then((f) => { document.fonts.add(f); continueRender(h); }).catch((e) => cancelRender(e));
    return 0;
  });
  return null;
};

export type Cam = { f: number; x: number; y: number; zoom: number; rx?: number; ry?: number; rz?: number };

/**
 * Камера над снимком страницы. x, y: точка страницы (в её пикселях), которая стоит в центре кадра.
 * zoom: сколько пикселей кадра в одном пикселе страницы; для страницы 412 px во всю ширину 1080 это 2.62.
 * rx, ry, rz: наклон плоскости в градусах.
 */
export const PageCam: React.FC<{ page: { file: string; w: number; h: number }; keys: Cam[]; bg?: string; radius?: number; children?: React.ReactNode }> = ({ page, keys, bg = '#eceff3', radius = 0, children }) => {
  const f = useCurrentFrame();
  const { width, height } = useVideoConfig();
  let a = keys[0], b = keys[0];
  for (let i = 0; i < keys.length; i++) if (f >= keys[i].f) { a = keys[i]; b = keys[i + 1] ?? keys[i]; }
  const t = a === b ? 0 : interpolate(f, [a.f, b.f], [0, 1], { ...clamp, easing: calm });
  const g = (k: 'x' | 'y' | 'zoom' | 'rx' | 'ry' | 'rz') => lerp(a[k] ?? 0, b[k] ?? 0, t);
  const zoom = g('zoom'), x = g('x'), y = g('y');
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: bg }}>
      <div style={{ position: 'absolute', inset: 0, perspective: 1500 * zoom, perspectiveOrigin: `${width / 2}px ${height / 2}px` }}>
        {/* CSS zoom вместо scale: страница растрируется сразу в нужном размере, текст остаётся резким */}
        <div style={{ position: 'absolute', width: page.w, height: page.h, zoom, transform: `translate(${width / 2 / zoom - x}px, ${height / 2 / zoom - y}px) rotateY(${g('ry')}deg) rotateX(${g('rx')}deg) rotateZ(${g('rz')}deg)`, transformOrigin: `${x}px ${y}px`, transformStyle: 'preserve-3d', borderRadius: radius, boxShadow: '0 20px 50px rgba(20,30,50,.18)' }}>
          <Img src={staticFile(page.file)} style={{ position: 'absolute', width: page.w, height: page.h, borderRadius: radius }} />
          {children}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Кусочек страницы, который приподнимается над ней. Внутри PageCam, координаты берутся из layout.json. */
export const Lift: React.FC<{ part: { file: string; x: number; y: number; w: number; h: number }; from: number; to?: number; up?: number; radius?: number }> = ({ part, from, to = 1e9, up = 1.05, radius = 12 }) => {
  const f = useCurrentFrame();
  const p = ph(f, from, from + 14) * (1 - ph(f, to, to + 10));
  return <Img src={staticFile(part.file)} style={{ position: 'absolute', left: part.x, top: part.y, width: part.w, height: part.h, borderRadius: radius, opacity: p > 0 ? 1 : 0, transform: `scale(${1 + (up - 1) * p})`, boxShadow: `0 ${10 * p}px ${28 * p}px rgba(20,30,50,${0.26 * p})` }} />;
};

/** Касание пальцем в точке страницы: круг опускается, кольцо расходится. */
export const Tap: React.FC<{ x: number; y: number; at: number; color?: string }> = ({ x, y, at, color = '#111' }) => {
  const f = useCurrentFrame();
  const p = ph(f, at - 10, at) * (1 - ph(f, at + 4, at + 12)), q = ph(f, at, at + 14);
  return <>
    <div style={{ position: 'absolute', left: x - 13, top: y - 13, width: 26, height: 26, borderRadius: 99, background: color, opacity: 0.3 * p, transform: `scale(${1.5 - 0.5 * p})` }} />
    <div style={{ position: 'absolute', left: x - 13, top: y - 13, width: 26, height: 26, borderRadius: 99, border: `2px solid ${color}`, opacity: q > 0 && q < 1 ? 0.4 * (1 - q) : 0, transform: `scale(${1 + 2.2 * q})` }} />
  </>;
};

/** Крупная фраза: слова поднимаются из своей строки. \n делит строки. Русский и казахский. */
export const Say: React.FC<{ text: string; at?: number; out?: number; size?: number; color?: string; weight?: number; x?: number; y: number; lead?: number }> = ({ text, at = 0, out, size = 100, color = '#17191d', weight = 600, x = 72, y, lead = 1.12 }) => {
  const f = useCurrentFrame();
  let k = 0;
  return <div style={{ position: 'absolute', left: x, right: 60, top: y, fontFamily: FONT, fontSize: size, fontWeight: weight, color, letterSpacing: '-0.012em', lineHeight: lead }}>
    {text.split('\n').map((line, i) => <div key={i} style={{ whiteSpace: 'nowrap' }}>{line.split(' ').map((w, j) => {
      const s = at + 1.7 * k++, p = ph(f, s, s + 13), q = out === undefined ? 0 : ph(f, out, out + 8, Easing.in(Easing.quad));
      // Пробел стоит снаружи: внутри inline-block браузер его съедает, и слова слипаются.
      return <React.Fragment key={j}>{j ? ' ' : ''}<span style={{ display: 'inline-block', overflow: 'hidden', verticalAlign: 'bottom', paddingBottom: '0.12em', marginBottom: '-0.12em' }}><span style={{ display: 'inline-block', transform: `translateY(${115 * (1 - p) - 115 * q}%)` }}>{w}</span></span></React.Fragment>;
    })}</div>)}
  </div>;
};

/** Верхняя плашка под слова поверх страницы: слова читаются, страница видна ниже. */
export const Band: React.FC<{ h: number; color?: string; children: React.ReactNode }> = ({ h, color = '#f7f5f1', children }) =>
  <div style={{ position: 'absolute', left: 0, right: 0, top: 0, height: h, background: color, boxShadow: '0 12px 40px rgba(20,30,50,.10)' }}>{children}</div>;
