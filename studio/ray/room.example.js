// Заготовка 3D-сцены: комната, окно слева, стеклянная стена выезжает из пола. Скопировать в films/<ролик>/src/room.js.
// Метры, y вверх, камера смотрит вдоль +z. На экране x идёт влево: правый край кадра это отрицательные x.
const B = (x0, y0, z0, x1, y1, z1, m, o = {}) => ({ c: [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2], h: [(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2], m, ...o });
const T = (x, y0, z, r, y1, m, o = {}) => ({ c: [x, (y0 + y1) / 2, z], h: [r, (y1 - y0) / 2, r], m, k: "tube", ...o });
const pr = (t, a, d) => Math.min(1, Math.max(0, (t - a) / d));
const MATS = {
  floor: { color: [.56, .455, .345], rough: .34, spec: .04, pattern: "parquet", scale: .11 }, wall: { color: [.84, .825, .795], pattern: "plaster", scale: 3 }, fill: { type: "light", emit: [.8, .83, .9] },
  metal: { color: [.022, .023, .025], rough: .35, spec: .05 }, glass: { type: "glass", color: [.955, .972, .966] }, chair: { color: [.60, .30, .20], pattern: "weave", scale: .014 }, dark: { color: [.05, .05, .052], rough: .4 },
};
export function sceneAt(t) {
  const k = pr(t, .4, .27) ** 1.35, y = 2.6 * (k - 1), W = 2.2, D = 7.2, Z = 4.2, b = [];
  b.push(B(-W - .3, -.1, -1, W + .3, 0, D + .1, "floor", { g: "a", b: 0 }), B(-W - .3, 3.4, -1, W + .3, 3.5, D + .1, "wall", { g: "a", b: 0 }), B(-W - .2, 0, -1, -W, 3.4, D, "wall", { g: "b", b: 0 }), B(-W, 0, D, W, 3.4, D + .1, "wall", { g: "c", b: 0 }), B(-W, 0, -1.02, W, 3.4, -1, "fill", { g: "d", b: 0 }));
  b.push(B(W, 0, -1, W + .2, 3.4, 4.8, "wall", { g: "e", b: 0 }), B(W, 0, 4.8, W + .2, .3, 6.9, "wall", { g: "e", b: 0 }), B(W, 2.9, 4.8, W + .2, 3.4, 6.9, "wall", { g: "e", b: 0 }), B(W, 0, 6.9, W + .2, 3.4, D, "wall", { g: "e", b: 0 }));      // стена с окном
  b.push(B(-W, 2.6, Z, W, 3.4, Z + .2, "wall", { g: "f" }), B(-W, 0, Z, -1.5, 2.6, Z + .2, "wall", { g: "f" }), B(1.5, 0, Z, W, 2.6, Z + .2, "wall", { g: "f" }));                                                                     // проём 3 на 2,6 м
  b.push(B(-1.2, .16, 5.2, -.5, .42, 5.9, "chair", { g: "h", b: .06 }), B(-1.2, .4, 5.7, -.5, .86, 5.9, "chair", { g: "h", b: .08 }), T(-1.1, 0, 5.3, .016, .17, "dark", { g: "h" }), T(-.6, 0, 5.3, .016, .17, "dark", { g: "h" }));
  if (k > 0) { for (const x of [-1.5, -.52, .48, 1.45]) b.push(B(x, y, Z + .04, x + .05, y + 2.6, Z + .1, "metal", { g: "g" })); b.push(B(-1.5, y + 2.54, Z + .04, 1.5, y + 2.6, Z + .1, "metal", { g: "g" }), B(-1.45, y, Z + .066, 1.45, y + 2.54, Z + .074, "glass", { g: "g", b: 0 })); }
  return {
    key: k.toFixed(4), boxes: b, mats: MATS,                                                                              // key одинаковый: кадр не снимается второй раз
    portals: [{ o: [W + .02, .3, 4.8], u: [0, 0, 2.1], v: [0, 2.6, 0] }, { o: [-W + .1, .1, -.98], u: [2 * W - .2, 0, 0], v: [0, 3.2, 0], gain: [.9, .8, .67] }],
    sun: { dir: [.72, .52, .12], color: [16, 13.5, 10], size: .008 }, sky: [2.1, 2.2, 2.35], cam: { from: [0, 1.4, 0], to: [0, 1.4, 4.2], fov: 64.8, focus: 4 }, look: { exposure: .95, warm: .12, contrast: .22, sat: 1, grain: 0 },
  };
}
export const quality = (t) => t > .38 && t < .69 ? { shutter: .016, passes: 28, spp: 1 } : { passes: 16, spp: 4 };              // в движении 28 моментов выдержки, стоя 64 луча на точку
