// Renders assets/icon/*.svg to PNG with Playwright (Chromium), for make_icons.py --pack.
// Also writes Android launcher icons, the TV banner, docs/logo.png and assets/logo-512.png.
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
const root = path.resolve(__dirname, '..'), src = path.join(root, 'assets/icon'), out = path.join(src, 'png');
fs.mkdirSync(out, {recursive: true});
const svg = f => fs.readFileSync(path.join(src, f), 'utf8');
async function shot(page, html, w, h, file) {
  await page.setViewportSize({width: w, height: h});
  await page.setContent(`<html><body style="margin:0;background:transparent">${html}</body></html>`);
  await page.screenshot({path: file, omitBackground: true, clip: {x: 0, y: 0, width: w, height: h}});
}
const sized = (s, z) => s.replace('width="512" height="512"', `width="${z}" height="${z}"`);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  for (const fin of ['blueprint', 'midnight', 'paper', 'teal', 'violet', 'rose', 'bronze', 'silver']) {
    await shot(p, sized(svg(`${fin}.svg`), 512), 512, 512, path.join(out, `${fin}.png`));
    for (const z of [16, 24, 32, 48]) await shot(p, sized(svg(`${fin}-${z}.svg`), z), z, z, path.join(out, `${fin}-${z}.png`));
  }
  await shot(p, sized(svg('blueprint.svg'), 512), 512, 512, path.join(root, 'assets/logo-512.png'));
  await shot(p, sized(svg('blueprint.svg'), 256), 256, 256, path.join(root, 'docs/logo.png'));
  const dens = {mdpi: 48, hdpi: 72, xhdpi: 96, xxhdpi: 144, xxxhdpi: 192};
  for (const [d, z] of Object.entries(dens)) {
    const dir = path.join(root, `android/app/src/main/res/mipmap-${d}`);
    const sq = z <= 48 ? svg('blueprint-48.svg') : svg('blueprint.svg');
    await shot(p, sized(sq, z), z, z, path.join(dir, 'ic_launcher.png'));
    await shot(p, sized(svg('blueprint-round.svg'), z), z, z, path.join(dir, 'ic_launcher_round.png'));
  }
  // Android TV banner 320x180: mark + wordmark on the icon's night blue.
  const mark = svg('symbol-blueprint.svg').replace('width="512" height="512"', 'width="120" height="120"');
  const banner = `<div style="width:320px;height:180px;border-radius:0;background:radial-gradient(90% 130% at 24% 50%,#1b3a78,#0d1322 55%,#07090f);display:flex;align-items:center;gap:4px;padding-left:14px;box-sizing:border-box;font:700 44px/1 'Segoe UI',Arial,sans-serif;color:#f3f6fc;letter-spacing:-.5px;background-image:radial-gradient(90% 130% at 24% 50%,#1b3a78,#0d1322 55%,#07090f)">${mark}<span>PS<span style="font-weight:400">Relay</span></span></div>`;
  await shot(p, banner, 320, 180, path.join(root, 'android/app/src/main/res/mipmap-xxxhdpi/atv_banner.png'));
  await b.close();
})();
