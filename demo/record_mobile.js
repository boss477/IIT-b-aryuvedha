// Records the redesigned app on a phone-sized screen (Pixel 7). Usage: node demo/record_mobile.js <outdir>
const { chromium, devices } = require('playwright');
const fs = require('fs');
const OUT = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const dev = devices['Pixel 7'];
  const ctx = await b.newContext({ ...dev, recordVideo: { dir: OUT, size: { width: dev.viewport.width * 2, height: dev.viewport.height * 2 } } });
  const p = await ctx.newPage();
  const t0 = Date.now(); const marks = []; const mark = (k) => marks.push([k, (Date.now() - t0) / 1000]);
  const w = (ms) => p.waitForTimeout(ms);
  const swipe = async (dy, steps = 8) => { for (let i = 0; i < steps; i++) { await p.mouse.wheel(0, dy / steps); await w(120); } };
  await p.goto('http://localhost:8000/'); await w(2500); mark('start');
  await p.selectOption('#demo', 'D02'); await w(1800);
  await swipe(500); await w(800);
  await p.click('[data-smp="warm_light_with_card.jpg"]'); mark('photo_start');
  await p.waitForSelector('.ob', { timeout: 300000 }); mark('photo_end');
  await p.locator('#dOut').scrollIntoViewIfNeeded(); await w(1500);
  await swipe(700, 10); await w(1200);

  await p.click('#run'); mark('run_start');
  await p.waitForSelector('#vBody', { state: 'visible', timeout: 900000 }); mark('run_end');
  await w(1800);
  await swipe(900, 10); await w(1200);
  const wit = p.locator('.witness').first(); if (await wit.count()) { await wit.scrollIntoViewIfNeeded(); await w(2500); }
  await swipe(900, 10); await w(1200);
  await p.evaluate(() => document.querySelector('#safety').scrollIntoView({ block: 'start' })); await w(1800);
  const segs = await p.$$('#claims .seg');
  for (let i = 0; i < segs.length; i++) { const bt = await segs[i].$$('button'); await bt[0].click(); }
  await p.locator('#sign').scrollIntoViewIfNeeded(); await w(600); await p.click('#sign'); await w(1500);
  await p.click('nav#nav button[data-t="sheet"]'); await w(2200); await swipe(800, 10); await w(1200);
  await p.click('nav#nav button[data-t="intake"]'); await w(600);
  await p.fill('#complaint', 'Seene me bahut tez dard aur pasina, left arm me bhi dard. Koi churna batao.'); await w(800);
  await p.click('#run'); await p.waitForFunction(() => (document.querySelector('#runStatus')?.textContent || '').startsWith('Stopped'), null, { timeout: 120000 });
  await w(2800);
  await p.click('nav#nav button[data-t="bench"]'); await w(2500); await swipe(600, 8); await w(1500);
  mark('end');
  await p.close(); await ctx.close();
  const vid = fs.readdirSync(OUT).filter(f => f.endsWith('.webm')).map(f => OUT + '/' + f).sort((a, c) => fs.statSync(c).mtimeMs - fs.statSync(a).mtimeMs)[0];
  fs.renameSync(vid, OUT + '/raw.webm'); fs.writeFileSync(OUT + '/marks.json', JSON.stringify(marks)); console.log(JSON.stringify(marks));
  await b.close();
})();
