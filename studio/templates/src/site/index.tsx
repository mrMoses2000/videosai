import React from 'react';
import { AbsoluteFill, Composition, Sequence, registerRoot } from 'remotion';
import { Band, Fonts, Lift, PageCam, Say, Tap } from '../../../studio/site/kit';
import film from '../film.json';
import layout from './layout.json'; // появится после studio/site.sh capture {{name}}

const FPS = 30, S = (s: number) => Math.round(s * FPS);
const [W, H] = film.size.split('x').map(Number);
const END = film.seconds * 0.72, INK = '#17191d', PAPER = '#f7f5f1', BRAND = '#1f4e79';
const page = layout.pages.glavnaya, Z = W / page.w; // Z: страница ровно во всю ширину кадра
const part = page.parts.knopka;

const Film: React.FC = () => (
  <AbsoluteFill style={{ background: PAPER }}>
    <Fonts />
    <Sequence durationInFrames={S(END)}>
      <PageCam page={page} keys={[
        { f: 0, x: page.w / 2, y: 260, zoom: Z * 0.86, rx: 14, rz: -4 },
        { f: S(2), x: page.w / 2, y: 260, zoom: Z * 0.92 },
        { f: S(END), x: page.w / 2, y: part.y - 40, zoom: Z },
      ]}>
        <Lift part={part} from={S(3)} />
        <Tap x={part.x + part.w / 2} y={part.y + part.h / 2} at={S(3.8)} />
      </PageCam>
      <Band h={560}><Say text={'Первая мысль\nв две строки'} size={104} y={270} at={-20} out={S(END) - 10} color={INK} /></Band>
    </Sequence>
    <Sequence from={S(END)}><AbsoluteFill style={{ background: BRAND }}>
      <Say text={'Что сделать\nдальше'} color="#fff" size={120} y={H * 0.36} at={2} />
      <Say text="Телефон или адрес" color="#fff" size={56} weight={500} y={H * 0.52} at={12} />
    </AbsoluteFill></Sequence>
  </AbsoluteFill>
);

registerRoot(() => <Composition id="Film" component={Film} width={W} height={H} fps={FPS} durationInFrames={S(film.seconds)} />);
