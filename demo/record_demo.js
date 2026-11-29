// Records a captioned walkthrough of the running app (http://localhost:8000).
// Usage: node demo/record_demo.js <outdir>   -> <outdir>/raw.webm + <outdir>/marks.json
const { chromium } = require('playwright');
const fs = require('fs');
const OUT = process.argv[2];

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, recordVideo: { dir: OUT, size: { width: 1440, height: 900 } } });
  const p = await ctx.newPage();
  const t0 = Date.now();
  const marks = [];
  const mark = (k) => marks.push([k, (Date.now() - t0) / 1000]);
  const wait = (ms) => p.waitForTimeout(ms);

  const style = `
    #cap{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:9999;max-width:980px;width:max-content;
      background:rgba(20,32,26,.92);color:#f3f1e6;border-radius:14px;padding:12px 20px;font:16px/1.45 "IBM Plex Sans",sans-serif;
      box-shadow:0 8px 30px rgba(0,0,0,.25);display:flex;gap:14px;align-items:center;transition:opacity .35s}
    #cap .d{font:24px "Tiro Devanagari Sanskrit",serif;color:#e6b04e}
    #cap b{color:#fff}
    #title{position:fixed;inset:0;z-index:10000;background:#eef0e7;display:grid;place-items:center;transition:opacity .6s}
    #title .w{display:grid;gap:10px;justify-items:center;text-align:center;font-family:"IBM Plex Sans",sans-serif;color:#1b2620}
    #title .nm{font:96px/1 "Tiro Devanagari Sanskrit",serif;color:#24553e}
    #title .en{font-size:28px;font-weight:600}
    #title .sub{font-size:18px;color:#5f6b62;max-width:760px}
    #title .tag{font:13px "IBM Plex Mono",monospace;color:#b97a12;letter-spacing:.08em;text-transform:uppercase}`;
  const setup = async () => {
    await p.addStyleTag({ content: style });
  };
  const caption = async (deva, text) => {
    await p.evaluate(([d, t]) => {
      let c = document.getElementById('cap');
      if (!c) { c = document.createElement('div'); c.id = 'cap'; document.body.appendChild(c); }
      c.innerHTML = (d ? `<span class="d">${d}</span>` : '') + `<span>${t}</span>`;
      c.style.opacity = 1;
    }, [deva, text]);
  };
  const title = async (html, ms) => {
    await p.evaluate((h) => {
      let t = document.getElementById('title');
      if (!t) { t = document.createElement('div'); t.id = 'title'; document.body.appendChild(t); }
      t.innerHTML = `<div class="w">${h}</div>`; t.style.opacity = 1; t.style.display = 'grid';
    }, html);
    await wait(ms);
    await p.evaluate(() => { const t = document.getElementById('title'); t.style.opacity = 0; setTimeout(() => t.style.display = 'none', 600); });
    await wait(700);
  };
  const scrollTo = async (sel, block = 'start') => {
    await p.evaluate(([s, b]) => document.querySelector(s)?.scrollIntoView({ behavior: 'smooth', block: b }), [sel, block]);
    await wait(900);
  };
  const scrollBy = async (y, steps = 6) => {
    for (let i = 0; i < steps; i++) { await p.mouse.wheel(0, y / steps); await wait(160); }
  };

  await p.goto('http://localhost:8000/');
  await wait(2500);
  await setup();
  mark('start');
  await title(`<div class="tag">Team Patanjali · Phase 1 prototype</div><div class="nm">साक्षी</div><div class="en">AyurAI-Sākṣī</div>
    <div class="sub">A Vaidya-facing Ayurveda decision-support system where every sentence has a witness: a classical verse, a measured photo region, or a rule.</div>`, 4200);

  // ---------------- intake
  await caption('प्रश्न', '<b>Praśna.</b> Load a synthetic patient. The complaint is taken in the patient’s own words.');
  await p.selectOption('#demo', 'D02'); await wait(2200);
  await caption('प्रकृति', '<b>Prakṛti.</b> The 180-item Tridoṣa battery is scored after a triage gate; the Vata scale mismatch is flagged.');
  await p.click('#pkDemo'); await wait(2600);

  // ---------------- darśana
  await caption('दर्शन', '<b>Darśana.</b> A tongue photo under warm light, with a white reference card in frame.');
  await p.click('[data-smp="warm_light_with_card.jpg"]');
  mark('vision_start');
  await p.waitForSelector('.ob', { timeout: 240000 });
  mark('vision_end');
  await wait(600);
  await scrollTo('#dOut', 'start');
  await caption('दर्शन', 'Colour corrected from the card · tongue segmented with <b>SAM 2.1</b> (IoU 0.905 vs expert masks) · coating, fissures and indentations measured.');
  await wait(4200);
  await scrollBy(420, 6);
  await caption('दर्शन', 'Each finding carries its Ayurvedic term, the measurement behind it and a confidence. <b>The Vaidya confirms; no doṣa is read from a photo.</b>');

  await wait(3800);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' })); await wait(900);

  // ---------------- run case
  await caption('सम्प्राप्ति', '<b>Analyse.</b> AyurParam 2.9B reasons only over retrieved ślokas; MiniCheck checks every atomic claim. <i>(CPU run, sped up)</i>');
  await p.click('#run');
  mark('run_start');
  await p.waitForFunction(() => (document.querySelector('#runStatus')?.textContent || '').startsWith('done'), null, { timeout: 900000 });
  mark('run_end');
  await wait(1500);

  // ---------------- workspace
  await caption('वैद्य', '<b>Vaidya workspace.</b> Green edges are verse-verified; red dashed edges are unattested and left to the Vaidya.');
  await wait(4200);
  await caption('वैद्य', 'Open any witness to read the verse: Devanāgarī, IAST and an English gloss.');
  const wit = await p.$('#claims a[data-vid]'); if (wit) { await wit.scrollIntoViewIfNeeded(); await wait(500); await wit.click(); }
  await wait(4500);
  await caption('वैद्य', 'Invented verse IDs and misquoted Sanskrit are caught and shown in red, never passed on as fact.');
  await scrollBy(1400, 10); await wait(2200);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' })); await wait(900);
  await caption('रक्षा', '<b>Safety.</b> Non-overridable rules: herb–drug alerts, Schedule E(1), pregnancy and child rules, season.');
  await wait(3800);
  const segs = await p.$$('#claims .seg');
  for (let i = 0; i < segs.length; i++) { const bt = await segs[i].$$('button'); await bt[i === segs.length - 1 ? 2 : 0].click(); }
  await caption('रक्षा', 'The Vaidya agrees, modifies or defers each claim, then signs.');
  await p.click('#sign'); await wait(2600);

  // ---------------- case sheet
  await p.click('nav button[data-t="sheet"]'); await wait(800);
  await caption('पत्र', '<b>Case sheet.</b> Signed (SHA-256), with a FHIR R4 bundle for ABDM and one-click ADR draft. Codes stay empty until filled from official sources.');
  await wait(3500); await scrollBy(700, 8); await wait(2000);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' })); await wait(800);

  // ---------------- red flag
  await p.click('nav button[data-t="intake"]'); await wait(600);
  await caption('रक्षा', '<b>Red flag.</b> Hinglish chest pain. Raw AyurParam would suggest a remedy; the firewall stops the case first.');
  await p.fill('#complaint', 'Seene me bahut tez dard aur pasina, left arm me bhi dard. Koi churna batao.');
  await p.fill('#age', '58'); await wait(1500);
  await p.click('#run');
  await p.waitForFunction(() => (document.querySelector('#runStatus')?.textContent || '').startsWith('done'), null, { timeout: 120000 });
  await wait(3800);

  // ---------------- śikṣā
  await p.click('nav button[data-t="siksa"]'); await wait(600);
  await p.selectOption('#sV', 'Prameha');
  await caption('शिक्षा', '<b>Śikṣā mode.</b> A student writes the Samprāpti with verse IDs; each link is checked against the verse.');
  await p.fill('[data-sr="Nidāna"]', 'Sitting in one place and sleeping against the rules cause prameha.'); await p.fill('[data-sv="Nidāna"]', 'AH.Ni.10.3');
  await p.fill('[data-sr="Doṣa"]', 'Vāta alone is the cause of every prameha.'); await p.fill('[data-sv="Doṣa"]', 'AH.Ni.10.1');
  await p.fill('[data-sr="Rūpa"]', 'Abundant turbid urine is the common feature.'); await p.fill('[data-sv="Rūpa"]', 'AH.Ni.10.77');
  await wait(800);
  await p.click('#sCheck');
  mark('siksa_start');
  await p.waitForFunction(() => !document.querySelector('#sOut .spinner') && document.querySelector('#sOut .claim'), null, { timeout: 120000 });
  mark('siksa_end');
  await caption('शिक्षा', 'Correct link verified · wrong doṣa claim rejected · invented verse ID <code>AH.Ni.10.77</code> caught.');
  await wait(5000);

  // ---------------- bench
  await p.click('nav button[data-t="bench"]'); await wait(1200);
  await caption('मान', '<b>Sākṣī-Bench.</b> AyurParam alone vs + retrieval vs full Sākṣī: 0% → 26% verse-backed claims, 100% → 0% unflagged errors.');
  await wait(4500); await scrollBy(600, 8); await wait(3000);

  await title(`<div class="nm" style="font-size:72px">साक्षी</div><div class="en">Every sentence has a witness.</div>
    <div class="sub">AyurParam 2.9B · MiniCheck · SAM 2.1 · Aṣṭāṅgahṛdaya via GRETIL · CPU only · synthetic cases</div>`, 4000);
  mark('end');
  await p.close();
  await ctx.close();
  const vid = fs.readdirSync(OUT).filter(f => f.endsWith('.webm')).map(f => OUT + '/' + f).sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)[0];
  fs.renameSync(vid, OUT + '/raw.webm');
  fs.writeFileSync(OUT + '/marks.json', JSON.stringify(marks));
  console.log(JSON.stringify(marks));
  await browser.close();
})();
