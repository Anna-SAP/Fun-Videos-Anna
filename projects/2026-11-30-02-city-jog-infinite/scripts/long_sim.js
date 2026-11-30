// Simulate N seconds of running without drawing (node long_sim.js <seconds> [seed]); prints the state every 60 s and any exceptions.
const { chromium } = require('playwright');
const [,, secs, seed] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 320, height: 180 } });
  const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); });
  await p.goto('file://' + require('path').resolve(__dirname, '..', 'city-jog.html') + '?shot&seed=' + (seed || 21));
  await p.waitForFunction(() => window.__city, null, { timeout: 300000 });
  const t0 = Date.now();
  for (let t = 0; t < +secs; t += 60) {
    const r = await p.evaluate(() => {
      const C = window.__city; const st = [];
      try { C.sim(60, 1 / 15); } catch (e) { return 'ERR ' + e.message + '\n' + e.stack; }
      const s = C.state();
      const turning = C.Traffic.cars.length;
      const styles = C.World.segs.map((x) => x.style + '/' + x.type + (x.elev ? '/' + x.elev : '') + (x.jRoad ? '/jRoad' : '')).join(' ');
      return `t=${(C.Env.hour).toFixed(2)}h s=${s.s.toFixed(0)} seg=${s.seg} ${s.style}/${s.type} u=${s.u.toFixed(1)} v=${s.v.toFixed(1)} chunks=${s.chunks} segs=${s.segs} cars=${s.cars} turning=${turning} peds=${s.peds} pos=${s.x.toFixed(0)},${s.z.toFixed(0)} | ${styles}`;
    });
    console.log(r);
    if (r.startsWith('ERR')) break;
  }
  console.log('wall ms', Date.now() - t0);
  console.log(errs.slice(0, 10).join('\n'));
  await b.close();
})();
