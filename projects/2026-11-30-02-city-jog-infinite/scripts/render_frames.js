// Render still frames of city-jog.html headlessly (Playwright's bundled Chromium; WebGL runs on SwiftShader).
//   node render_frames.js <outDir> '<json list>'
// each item: {"name","query","pre","sim","w","h"}
//   query: URL parameters, e.g. "seed=7&t=21.5&style=hk&type=street&elev=rail" (t = hour of day)
//   pre:   JS run in the page before simulating, e.g. "__city.watch()" or "__city.jump(300)"
//   sim:   seconds to simulate before drawing (the stride is locked to a 168 BPM clock)
const { chromium } = require('playwright');
const path = require('path');
const HTML = 'file://' + path.resolve(__dirname, '..', 'city-jog.html');
const [,, outDir, list] = process.argv;
const shots = JSON.parse(list);
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  let p = null, cur = null; const logs = [];
  for (const s of shots) {
    if (s.query !== cur) {
      if (p) await p.close();
      p = await b.newPage({ viewport: { width: s.w || 960, height: s.h || 540 }, deviceScaleFactor: s.dsf || 1 });
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text().slice(0, 400)); });
      p.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
      await p.goto(HTML + '?shot&' + s.query);
      await p.waitForFunction(() => window.__city || document.getElementById('err').style.display === 'flex', null, { timeout: 400000 });
      cur = s.query;
    }
    const st = await p.evaluate(([pre, sim]) => { if (pre) eval(pre); window.__city.sim(sim || 0.5); window.__city.draw(); return window.__city.state(); }, [s.pre || '', s.sim]);
    await p.screenshot({ timeout: 120000, path: path.join(outDir, s.name + '.png') });
    console.log(s.name, JSON.stringify(st));
  }
  if (logs.length) console.log(logs.slice(0, 20).join('\n'));
  await b.close();
})();
