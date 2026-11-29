// Phone-width check of the main flow. Usage: node demo/mobile_check.js <outdir>
const { chromium, devices } = require('playwright');
const S = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ ...devices['Pixel 7'] });
  const p = await ctx.newPage();
  p.on('pageerror', (e) => console.log('PAGEERR', e.message));
  p.on('console', (m) => m.type() === 'error' && console.log('CONSOLE', m.text()));
  await p.goto('http://localhost:8000/'); await p.waitForTimeout(2500);
  console.log('overflow', await p.evaluate(() => document.documentElement.scrollWidth - innerWidth));
  await p.selectOption('#demo', 'D02'); await p.waitForTimeout(400);
  await p.screenshot({ path: S + '/m1_patient.png' });
  await p.click('[data-smp="warm_light_with_card.jpg"]'); await p.waitForSelector('.ob', { timeout: 240000 });
  await p.locator('#dOut').scrollIntoViewIfNeeded(); await p.waitForTimeout(500);
  await p.screenshot({ path: S + '/m2_photo.png' });
  await p.click('#run');
  await p.waitForSelector('#vBody', { state: 'visible', timeout: 900000 }); await p.waitForTimeout(2500);
  console.log('overflow review', await p.evaluate(() => document.documentElement.scrollWidth - innerWidth));
  await p.screenshot({ path: S + '/m3_review.png' });
  await p.locator('.witness').first().scrollIntoViewIfNeeded(); await p.waitForTimeout(600);
  await p.screenshot({ path: S + '/m4_witness.png' });
  await b.close();
})();
