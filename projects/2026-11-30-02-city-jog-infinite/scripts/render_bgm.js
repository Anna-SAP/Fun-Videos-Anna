// Render the generative BGM offline (OfflineAudioContext inside headless Chromium) to raw 16-bit stereo PCM, 44.1 kHz.
//   node render_bgm.js <seconds> <night 0..1> <out.pcm>
// The live player schedules notes 0.16 s ahead; the offline render does the same in 0.5 s chunks (suspend/resume),
// otherwise hundreds of thousands of waiting nodes make the render crawl.
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const [,, sec, night, out] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 320, height: 180 } });
  p.on('pageerror', (e) => console.log('pageerror', e.message));
  await p.goto('file://' + path.resolve(__dirname, '..', 'city-jog.html') + '?shot&seed=2');
  await p.waitForFunction(() => window.__city, null, { timeout: 300000 });
  const r = await p.evaluate(([s, n]) => window.__city.renderAudio(+s, +n), [sec, night]);
  console.log('peak', r.peak.toFixed(3), 'key', r.key, 'sections', r.plan);
  fs.writeFileSync(out, Buffer.from(r.b64, 'base64'));
  await b.close();
})();
