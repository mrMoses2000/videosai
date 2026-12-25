// Снимает страницы сайта для ролика: целиком в двойном размере и отдельными кусочками, с координатами.
// node studio/site/capture.mjs <папка src ролика>      читает src/pages.json, пишет src/public/shots/ и src/layout.json
// Способ съёмки взят из video-shotcraft (Apache-2.0), здесь переписан под установленный Google Chrome и телефонный размер.
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';

const src = path.resolve(process.argv[2] || '.');
const cfg = JSON.parse(fs.readFileSync(path.join(src, 'pages.json'), 'utf8'));
const view = { width: 412, height: 732, deviceScaleFactor: 3, isMobile: true, hasTouch: true, ...cfg.viewport };
const out = path.join(src, 'public/shots');
fs.mkdirSync(out, { recursive: true });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: !cfg.login,
  // Вход делает сам человек в открывшемся окне. Папка с входом лежит в work/, в git не попадает.
  ...(cfg.profile || cfg.login ? { userDataDir: path.join(src, '../work/chrome-profile') } : {}),
  args: [`--lang=${cfg.lang || 'ru'}`],
});
const layout = { pageW: view.width, pages: {} };
let bad = 0;
try {
  const page = await browser.newPage();
  if (cfg.login) {
    await page.goto(cfg.base, { waitUntil: 'domcontentloaded' });
    console.log('Войдите на сайт в открывшемся окне и закройте его. Потом уберите "login" из pages.json, поставьте "profile": true и повторите.');
    await new Promise((r) => browser.once('disconnected', r));
    process.exit(0);
  }
  await page.setViewport(view);
  await page.setExtraHTTPHeaders({ 'Accept-Language': cfg.lang || 'ru' });
  const box = (el) => el.evaluate((e) => { const r = e.getBoundingClientRect(); return { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height }; });
  for (const p of cfg.pages) {
    const res = await page.goto(new URL(p.path || '', cfg.base).href, { waitUntil: 'load', timeout: 45000 });
    if (res && res.status() >= 400) { console.log(`!! ${p.name}: сайт ответил ${res.status()}`); bad++; continue; }
    await page.waitForNetworkIdle({ idleTime: 500, timeout: 8000 }).catch(() => console.log(`?  ${p.name}: страница всё время что-то грузит, снимаю как есть`));
    // Прокрутка вниз и обратно заставляет загрузиться ленивые картинки.
    await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight && y < 20000; y += innerHeight) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 80)); } scrollTo(0, 0); await document.fonts.ready; });
    for (const s of p.hide || []) await page.addStyleTag({ content: `${s}{display:none!important}` });
    for (const s of p.click || []) { await page.locator(s).setTimeout(8000).click(); await wait(500); }
    // Подмена личных данных прямо на странице: {"селектор": "новый текст"}
    for (const [s, t] of Object.entries(p.replace || {})) {
      const n = await page.$$eval(s, (els, t) => { els.forEach((e) => { e.textContent = t; }); return els.length; }, t);
      if (!n) { console.log(`!! ${p.name}: для замены «${s}» ничего не найдено`); bad++; }
    }
    await wait(p.wait ?? 600);
    const pageH = await page.evaluate(() => document.documentElement.scrollHeight);
    const h = Math.min(pageH, p.maxH || 4000);
    await page.screenshot({ path: path.join(out, `${p.name}.png`), captureBeyondViewport: true, clip: { x: 0, y: 0, width: view.width, height: h } });
    const cut = {};
    for (const [key, sel] of Object.entries(p.parts || {})) {
      const el = await page.$(sel);
      if (!el) { console.log(`!! ${p.name}: нет элемента «${sel}»`); bad++; continue; }
      cut[key] = { ...(await box(el)), file: `shots/${p.name}-${key}.png` };
      await el.screenshot({ path: path.join(out, `${p.name}-${key}.png`) });
    }
    layout.pages[p.name] = { file: `shots/${p.name}.png`, w: view.width, h, parts: cut };
    console.log(`${p.name}: ${view.width}x${h} (${view.deviceScaleFactor}x), кусочков ${Object.keys(cut).length}`);
  }
} finally { if (browser.connected) await browser.close(); }
fs.writeFileSync(path.join(src, 'layout.json'), JSON.stringify(layout, null, 1));
if (bad) { console.log(`Проблем: ${bad}. Посмотрите снимки до сборки.`); process.exit(1); }
