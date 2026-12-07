// Usage: node render.js [--lang en|fr] [--stills t1,t2,...] [--out file.mp4]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { spawn, execFileSync } = require('child_process');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d };
const lang = arg('lang', 'en'), stills = arg('stills', ''), out = arg('out', path.join(__dirname, 'out', `highlights_pitch_${lang}.mp4`));
const FPS = 30, DUR = 45, ROOT = __dirname;
const exts = ['jpg', 'jpeg', 'png', 'webp'];
const players = {};
for (const s of ['reverson', 'oniel', 'heerkens', 'konadu']) for (const e of exts) {
  const f = path.join(ROOT, 'assets/players', `${s}.${e}`); if (fs.existsSync(f)) { players[s] = 'file://' + f; break }
}
// clips: assets/clips/*.mp4|mov -> extracted frames (first 3 files, 8s each from --ss 0)
let reel = null;
const cdir = path.join(ROOT, 'assets/clips');
const files = fs.readdirSync(cdir).filter(f => /\.(mp4|mov|mkv|webm)$/i.test(f)).sort();
if (files.length) {
  const f = files[0], d = path.join(ROOT, '.frames', 'reel'); fs.mkdirSync(d, { recursive: true });
  if (!fs.existsSync(path.join(d, 'f_0001.jpg')))
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-i', path.join(cdir, f), '-vf', 'fps=30,scale=800:1066', '-q:v', '3', path.join(d, 'f_%04d.jpg')]);
  const n = fs.readdirSync(d).length, sec = n / 30;
  // trois départs répartis dans le montage pour que les cartes montrent des moments différents
  reel = { dir: 'file://' + d, n, offsets: [0, sec * 0.34, sec * 0.67] };
}
const clips = reel;
console.log('players:', Object.keys(players), 'reel:', reel && reel.n);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await p.addInitScript(a => { window.ASSETS = a }, { players, reel });
  await p.goto('file://' + path.join(ROOT, 'index.html') + '?lang=' + lang); await p.waitForTimeout(500);
  if (stills) {
    fs.mkdirSync(path.join(ROOT, '.stills'), { recursive: true });
    for (const t of stills.split(',').map(Number)) { await p.evaluate(t => seek(t), t); await p.screenshot({ path: path.join(ROOT, '.stills', `${lang}_${t}.png`) }) }
    await b.close(); return;
  }
  const audio = path.join(ROOT, 'out', 'music.wav');
  const args = ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-'];
  if (fs.existsSync(audio)) args.push('-i', audio);
  args.push('-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(FPS));
  if (fs.existsSync(audio)) args.push('-c:a', 'aac', '-b:a', '192k', '-shortest');
  args.push('-movflags', '+faststart', out);
  const ff = spawn('ffmpeg', args, { stdio: ['pipe', 'inherit', 'inherit'] });
  const N = FPS * DUR;
  for (let i = 0; i < N; i++) {
    await p.evaluate(t => seek(t), i / FPS);
    const buf = await p.screenshot({ type: 'jpeg', quality: 95 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 90 === 0) console.log('frame', i, '/', N);
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r)); await b.close(); console.log('done', out);
})();
