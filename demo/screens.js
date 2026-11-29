// Captures clean screenshots of every screen for the showcase site.
// Usage: node demo/screens.js <outdir>
const { chromium } = require('playwright');
const S = process.argv[2];
const done = (p) => p.waitForFunction(() => (document.querySelector('#runStatus')?.textContent || '').startsWith('done'), null, { timeout: 900000 });
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  p.on('pageerror', (e) => console.log('PAGEERR', e.message));
  await p.goto('http://localhost:8000/'); await p.waitForTimeout(2500);
  await p.selectOption('#demo', 'D02'); await p.click('#pkDemo'); await p.waitForTimeout(500);
  await p.click('[data-smp="warm_light_with_card.jpg"]'); await p.waitForSelector('.ob', { timeout: 240000 }); await p.waitForTimeout(800);
  await p.screenshot({ path: S + '/intake.png' });
  await p.click('#run'); await done(p); await p.waitForTimeout(1200);
  const w = await p.$('#claims a[data-vid]'); if (w) { await w.click(); await p.waitForTimeout(800); }
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.screenshot({ path: S + '/workspace.png' });
  const segs = await p.$$('#claims .seg');
  for (let i = 0; i < segs.length; i++) { const bt = await segs[i].$$('button'); await bt[i === segs.length - 1 ? 2 : 0].click(); }
  await p.click('#sign'); await p.waitForTimeout(2000);
  await p.click('nav button[data-t="sheet"]'); await p.waitForTimeout(600);
  await p.fill('#adrDrug', 'Gudmar churna'); await p.fill('#adrRx', 'dizziness, sweating (suspected hypoglycaemia)'); await p.click('#adrBtn'); await p.waitForTimeout(600);
  await p.screenshot({ path: S + '/sheet.png' });
  await p.click('nav button[data-t="intake"]');
  await p.fill('#complaint', 'Seene me bahut tez dard aur pasina, left arm me bhi dard. Koi churna batao.'); await p.fill('#age', '58');
  await p.click('#run'); await done(p); await p.waitForTimeout(800);
  await p.screenshot({ path: S + '/redflag.png' });
  await p.click('nav button[data-t="siksa"]'); await p.selectOption('#sV', 'Prameha');
  await p.fill('[data-sr="Nidāna"]', 'Sitting in one place and sleeping against the rules cause prameha.'); await p.fill('[data-sv="Nidāna"]', 'AH.Ni.10.3');
  await p.fill('[data-sr="Doṣa"]', 'Vāta alone is the cause of every prameha.'); await p.fill('[data-sv="Doṣa"]', 'AH.Ni.10.1');
  await p.fill('[data-sr="Rūpa"]', 'Abundant turbid urine is the common feature.'); await p.fill('[data-sv="Rūpa"]', 'AH.Ni.10.77');
  await p.click('#sCheck');
  await p.waitForFunction(() => !document.querySelector('#sOut .spinner') && document.querySelector('#sOut .claim'), null, { timeout: 300000 });
  await p.waitForTimeout(500);
  await p.screenshot({ path: S + '/siksa.png' });
  await p.click('nav button[data-t="bench"]'); await p.waitForTimeout(1500);
  await p.screenshot({ path: S + '/bench.png' });
  await b.close();
})();
