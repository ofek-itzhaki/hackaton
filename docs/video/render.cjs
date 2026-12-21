// Renders animatic.html frame by frame and encodes it with ffmpeg.
//   node render.cjs                      -> relay-animatic.mp4 (30 fps)
//   node render.cjs --stills 1.5,5,10    -> stills/still-<t>.png only
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const here = __dirname;
const args = process.argv.slice(2);
const stillsArg = args.includes('--stills') ? args[args.indexOf('--stills') + 1] : null;
const fps = Number(process.env.FPS || 30);
const out = process.env.OUT || path.join(here, 'relay-animatic.mp4');
const frames = process.env.FRAMES_DIR || path.join(here, '.frames');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await page.addInitScript(() => { window.__capture = true; });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(here, 'animatic.html'));
  await page.evaluate(() => document.fonts.ready);
  const shot = async (t, file) => {
    await page.evaluate(t => window.seek(t), t);
    await page.screenshot({ path: file, type: file.endsWith('.png') ? 'png' : 'jpeg', quality: file.endsWith('.png') ? undefined : 95 });
  };
  if (args.includes('--inserts')) {
    // Clean screen images to composite onto the monitors of generated footage.
    const p2 = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1.5 });
    await p2.addInitScript(() => { window.__capture = true; });
    await p2.goto('file://' + path.join(here, 'animatic.html'));
    await p2.evaluate(() => document.fonts.ready);
    const dir = path.join(here, 'inserts');
    fs.mkdirSync(dir, { recursive: true });
    for (const [t, sel, name] of [
      [8.4, '.gf', 'grafana-noc'], [10.6, '#app3', 'relay-1-alerts'], [12.6, '#app3', 'relay-2-match'], [14.7, '#app3', 'relay-3-knowledge'],
      [16.8, '#app3', 'relay-4-access'], [19.6, '#app3', 'relay-5-investigation'], [21.0, '#app3', 'relay-6-fix'], [27.5, '#s6 .app', 'relay-8-report']]) {
      await p2.evaluate(([t, sel]) => {
        window.seek(t, true);
        document.getElementById('vig').style.display = 'none';
        const c = document.querySelector(sel).cloneNode(true);
        c.id = 'insert'; c.style.transform = 'none';
        c.style.cssText += ';position:fixed;left:0;top:0;z-index:999';
        document.body.appendChild(c);
      }, [t, sel]);
      await p2.locator('#insert').screenshot({ path: path.join(dir, `${name}.png`) });
      await p2.evaluate(() => document.getElementById('insert').remove());
    }
  } else if (stillsArg) {
    const dir = path.join(here, 'stills');
    fs.mkdirSync(dir, { recursive: true });
    for (const t of stillsArg.split(',').map(Number)) await shot(t, path.join(dir, `still-${t.toFixed(2)}.png`));
  } else {
    fs.rmSync(frames, { recursive: true, force: true });
    fs.mkdirSync(frames, { recursive: true });
    const duration = await page.evaluate(() => window.DURATION);
    const n = Math.round(duration * fps);
    for (let i = 0; i < n; i++) {
      await shot(i / fps, path.join(frames, `f${String(i).padStart(5, '0')}.jpg`));
      if (i % 90 === 0) console.log(`frame ${i}/${n}`);
    }
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(fps), '-i', path.join(frames, 'f%05d.jpg'),
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]);
    fs.rmSync(frames, { recursive: true, force: true });
    console.log('wrote', out);
  }
  await browser.close();
})();
