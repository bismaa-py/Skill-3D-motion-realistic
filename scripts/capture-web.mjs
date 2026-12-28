#!/usr/bin/env node
/* Menangkap halaman 3D di Chrome/Edge sungguhan: posisi scroll, sudut kamera, desktop dan mobile, FPS, dan error.
   Tidak butuh paket npm. Perlu Node 22+ dan Chrome atau Edge.

   node capture-web.mjs dist --out qa/web --scroll stops --fps 4 --check-reduced-motion      (tepat di tiap perhentian kamera)
   node capture-web.mjs dist --out qa/web --scroll 0,0.25,0.5,0.75,1                          (halaman tanpa hook di bawah)
   node capture-web.mjs http://localhost:5173 --out qa/web --views front,back,three-quarter
   node capture-web.mjs dist --out qa/poster --scroll 0 --fps 0 --hide main        (tanpa teks, untuk dibandingkan atau dijadikan poster)

   Hook opsional di halaman (sudah ada di template skill): window.__R3D__ = { ready, stats(), stops(), setView(azimut, elevasi) }
   Kode keluar: 0 bersih, 1 ada masalah di halaman, 2 pemakaian salah. */
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const DEVICES = {
  desktop: { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false },
  mobile: { width: 390, height: 844, deviceScaleFactor: 3, mobile: true },
  tablet: { width: 820, height: 1180, deviceScaleFactor: 2, mobile: true },
};
const VIEWS = { front: [0, 5], right: [90, 5], back: [180, 5], left: [-90, 5], top: [0, 85], 'three-quarter': [35, 22] };
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm',
  '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.hdr': 'application/octet-stream', '.exr': 'application/octet-stream', '.ktx2': 'image/ktx2', '.woff2': 'font/woff2', '.ico': 'image/x-icon' };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
class UsageError extends Error {}

function parse(argv) {
  const a = { out: 'qa/web', scroll: '0,0.25,0.5,0.75,1', viewports: 'desktop,mobile', fps: '4', views: '', settle: '900', timeout: '45', hide: '' };
  const flags = new Set(['check-reduced-motion', 'help']);
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) { if (a.target) throw new UsageError(`argumen berlebih: ${k}`); a.target = k; continue; }
    const name = k.slice(2);
    if (flags.has(name)) a[name] = true;
    else if (name in a || name === 'browser') { a[name] = argv[++i]; if (a[name] === undefined) throw new UsageError(`${k} butuh nilai`); }
    else throw new UsageError(`opsi tidak dikenal: ${k}`);
  }
  return a;
}

function numbers(text, name) {
  const list = text.split(',').filter(Boolean).map(Number);
  if (list.some((n) => !(n >= 0 && n <= 1))) throw new UsageError(`${name} harus berisi angka 0 sampai 1`);
  return list;
}

function findBrowser(forced) {
  const e = process.env;
  const list = [forced, e.R3D_BROWSER,
    ...[e.ProgramFiles, e['ProgramFiles(x86)'], e.LOCALAPPDATA].filter(Boolean).flatMap((d) => [`${d}\\Google\\Chrome\\Application\\chrome.exe`, `${d}\\Microsoft\\Edge\\Application\\msedge.exe`]),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium'];
  const hit = list.find((p) => p && fs.existsSync(p));
  if (!hit) throw new UsageError('Chrome atau Edge tidak ditemukan. Isi --browser atau variabel R3D_BROWSER');
  return hit;
}

async function serve(dir) {
  const root = path.resolve(dir);
  const server = http.createServer((req, res) => {
    const p = path.normalize(path.join(root, decodeURIComponent(req.url.split('?')[0])));
    const file = p.startsWith(root) && fs.existsSync(p) && fs.statSync(p).isDirectory() ? path.join(p, 'index.html') : p;
    if (!file.startsWith(root) || !fs.existsSync(file)) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'content-type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream' });
    fs.createReadStream(file).pipe(res);
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  return { url: `http://127.0.0.1:${server.address().port}/`, close: () => { server.closeAllConnections(); server.close(); } };
}

async function launch(exe) {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'r3d-web-'));
  const child = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
    '--disable-extensions', '--disable-sync', '--mute-audio', '--hide-scrollbars', '--enable-gpu', '--ignore-gpu-blocklist', '--force_high_performance_gpu',
    ...(process.platform === 'win32' ? ['--use-angle=d3d11'] : []), '--disable-background-timer-throttling', '--disable-renderer-backgrounding', 'about:blank'], { stdio: 'ignore' });
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 150; i++) {
    if (fs.existsSync(portFile) && fs.readFileSync(portFile, 'utf8').includes('\n')) break;
    if (child.exitCode !== null) throw new Error(`browser berhenti sendiri (kode ${child.exitCode})`);
    await sleep(100);
  }
  if (!fs.existsSync(portFile)) { child.kill(); throw new Error('browser tidak siap dalam 15 detik'); }
  const [port, wsPath] = fs.readFileSync(portFile, 'utf8').split('\n');
  const cdp = await connect(`ws://127.0.0.1:${port}${wsPath}`);
  return {
    cdp,
    async close() {
      const gone = new Promise((r) => (child.exitCode !== null ? r() : child.once('exit', r)));
      await cdp.send('Browser.close').catch(() => {});
      await Promise.race([gone, sleep(4000)]);
      if (child.exitCode === null) child.kill();
      for (let i = 0; i < 10; i++) { try { fs.rmSync(profile, { recursive: true, force: true }); break; } catch { await sleep(200); } }
    },
  };
}

async function connect(url) {
  const ws = new WebSocket(url);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('gagal terhubung ke browser')); });
  let id = 0;
  const wait = new Map(), listeners = new Set();
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id) { const w = wait.get(m.id); wait.delete(m.id); m.error ? w.no(new Error(m.error.message)) : w.ok(m.result); } else for (const f of listeners) f(m);
  };
  ws.onclose = () => { for (const w of wait.values()) w.no(new Error('koneksi browser terputus')); wait.clear(); };
  const send = (method, params = {}, sessionId) => new Promise((ok, no) => { wait.set(++id, { ok, no }); ws.send(JSON.stringify({ id, method, params, sessionId })); });
  return { send, on: (f) => listeners.add(f), off: (f) => listeners.delete(f) };
}

async function openPage(cdp, url, device, problems, { reduced = false, timeout, hide }) {
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  const send = (m, p) => cdp.send(m, p, sessionId);
  const note = (t) => { if (!problems.includes(t)) problems.push(t); };
  const listen = (m) => {
    if (m.sessionId !== sessionId) return;
    const p = m.params;
    if (m.method === 'Runtime.consoleAPICalled' && (p.type === 'error' || p.type === 'assert')) note('console: ' + p.args.map((a) => a.value ?? a.description ?? a.type).join(' ').slice(0, 400));
    if (m.method === 'Runtime.exceptionThrown') note('exception: ' + (p.exceptionDetails.exception?.description ?? p.exceptionDetails.text).slice(0, 400));
    if (m.method === 'Network.responseReceived' && p.response.status >= 400 && !p.response.url.endsWith('/favicon.ico')) note(`HTTP ${p.response.status}: ${p.response.url}`);
    if (m.method === 'Network.loadingFailed' && !p.canceled && p.errorText !== 'net::ERR_ABORTED') note(`gagal memuat (${p.errorText})`);
  };
  cdp.on(listen);
  await Promise.all([send('Page.enable'), send('Runtime.enable'), send('Network.enable')]);
  await send('Emulation.setDeviceMetricsOverride', device);
  if (device.mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true });
  if (reduced) await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  const run = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  };
  await send('Page.navigate', { url });
  const end = Date.now() + timeout * 1000;
  // Halaman dianggap siap bila dokumen selesai dimuat dan hook (kalau ada) menyatakan model sudah tampil.
  while (!(await run(`document.readyState === 'complete' && location.href !== 'about:blank' && (!window.__R3D__ || !!window.__R3D__.ready)`).catch(() => false))) {
    if (Date.now() > end) { note(`halaman tidak siap dalam ${timeout} detik`); break; }
    await sleep(150);
  }
  if (hide) await run(`document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ${JSON.stringify(`${hide} { visibility: hidden !important; }`)} })) && true`);
  const shot = async () => Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64');
  /* Banyaknya gambar berbeda yang tampil selama `ms`. Beberapa potret saja bisa kebetulan mengenai fase yang sama dari gerak yang berulang. */
  const watch = async (ms) => {
    const seen = new Set();
    let count = 0;
    const record = (m) => {
      if (m.sessionId !== sessionId || m.method !== 'Page.screencastFrame') return;
      if (count++) seen.add(createHash('sha256').update(m.params.data).digest('hex')); // frame pertama bisa masih peralihan
      send('Page.screencastFrameAck', { sessionId: m.params.sessionId }).catch(() => {});
    };
    cdp.on(record);
    await send('Page.startScreencast', { format: 'png', everyNthFrame: 1 });
    await sleep(ms);
    await send('Page.stopScreencast');
    cdp.off(record);
    return seen.size;
  };
  return { run, shot, send, watch, close: async () => { cdp.off(listen); await cdp.send('Target.closeTarget', { targetId }); } };
}

const scrollTo = (p) => `new Promise(r => { const h = document.documentElement.scrollHeight - innerHeight; scrollTo({ top: h * ${p}, behavior: 'instant' }); requestAnimationFrame(() => requestAnimationFrame(() => r(h))); })`;

/* Menunggu gerakan kamera mereda: dua tangkapan berturut-turut harus identik, paling lama 5 detik. */
async function settled(page, first) {
  await sleep(first);
  let last = await page.shot();
  for (let i = 0; i < 16; i++) {
    await sleep(250);
    const next = await page.shot();
    if (next.equals(last)) return { png: next, still: true };
    last = next;
  }
  return { png: last, still: false };
}

const measureFrames = (seconds) => `new Promise((done) => {
  const h = document.documentElement.scrollHeight - innerHeight, t = [], t0 = performance.now();
  const step = (now) => { t.push(now); const p = (now - t0) / ${seconds * 1000};
    if (p < 1) { scrollTo({ top: h * (0.5 - 0.5 * Math.cos(p * Math.PI * 2)), behavior: 'instant' }); requestAnimationFrame(step); }
    else { const d = t.slice(1).map((x, i) => x - t[i]).sort((a, b) => a - b); const q = (k) => d[Math.min(d.length - 1, Math.floor(d.length * k))] ?? 0;
      done({ fps: 1000 * d.length / Math.max(d.reduce((a, b) => a + b, 0), 1), frame_ms_median: q(0.5), frame_ms_p95: q(0.95), frame_ms_max: d.at(-1) ?? 0, frames: d.length }); } };
  requestAnimationFrame(step); })`;
const GPU = `(() => { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return 'WebGL2 tidak tersedia';
  const e = g.getExtension('WEBGL_debug_renderer_info'); return String(e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : g.getParameter(g.RENDERER)); })()`;

async function main() {
  const a = parse(process.argv.slice(2));
  if (a.help || !a.target) {
    console.log(fs.readFileSync(new URL(import.meta.url), 'utf8').match(/\/\*([\s\S]*?)\*\//)[1].replace(/^ {3}/gm, ''));
    return a.help ? 0 : 2;
  }
  if (!('WebSocket' in globalThis)) throw new UsageError(`Node ${process.version} terlalu lama; butuh Node 22 atau lebih baru`);
  const scrolls = a.scroll === 'stops' ? null : numbers(a.scroll, '--scroll'), devices = a.viewports.split(',').filter(Boolean), views = a.views.split(',').filter(Boolean);
  for (const d of devices) if (!DEVICES[d]) throw new UsageError(`viewport tidak dikenal: ${d}. Pilihan: ${Object.keys(DEVICES).join(', ')}`);
  for (const v of views) if (!VIEWS[v]) throw new UsageError(`sudut tidak dikenal: ${v}. Pilihan: ${Object.keys(VIEWS).join(', ')}`);
  const remote = /^https?:\/\//.test(a.target);
  if (!remote && !fs.existsSync(path.join(a.target, 'index.html'))) throw new UsageError(`index.html tidak ditemukan di ${a.target}. Jalankan build dulu, atau beri URL`);
  const exe = findBrowser(a.browser);
  fs.mkdirSync(a.out, { recursive: true });
  const site = remote ? { url: a.target, close() {} } : await serve(a.target);
  const files = [], problems = [], warnings = [], metrics = { url: remote ? a.target : path.resolve(a.target) };
  let browser;
  try {
    browser = await launch(exe);
    for (const name of devices) {
      const page = await openPage(browser.cdp, site.url, DEVICES[name], problems, { timeout: +a.timeout, hide: a.hide });
      metrics.gpu ??= await page.run(GPU);
      const m = (metrics[name] = {});
      m.layout_width = await page.run('innerWidth');
      if (DEVICES[name].mobile && m.layout_width > DEVICES[name].width * 1.05)
        problems.push(`${name}: tata letak selebar ${m.layout_width} px di layar ${DEVICES[name].width} px; tambahkan <meta name="viewport" content="width=device-width, initial-scale=1">`);
      const save = (label, png) => { const f = path.join(a.out, `${name}-${label}.png`); fs.writeFileSync(f, png); files.push(f); };
      const places = scrolls ?? (await page.run(`window.__R3D__?.stops?.() ?? null`));
      if (!places) throw new UsageError('halaman tidak punya __R3D__.stops, jadi beri angka pada --scroll');
      for (const [i, p] of places.entries()) {
        const h = await page.run(scrollTo(p));
        if (h <= 0 && p > 0) { warnings.push(`${name}: halaman tidak bisa di-scroll, posisi ${p} dilewati`); continue; }
        const s = await settled(page, +a.settle);
        if (!s.still) warnings.push(`${name}: gambar pada scroll ${p} masih bergerak saat ditangkap`);
        save(scrolls ? `scroll-${String(Math.round(p * 100)).padStart(3, '0')}` : `stop-${i + 1}`, s.png);
      }
      if (views.length) {
        if (!(await page.run(`typeof window.__R3D__?.setView === 'function'`))) warnings.push('halaman tidak punya __R3D__.setView, sudut kamera dilewati');
        else {
          await page.run(scrollTo(0));
          for (const v of views) { await page.run(`window.__R3D__.setView(${VIEWS[v].join(',')}); true`); save(`view-${v}`, (await settled(page, 400)).png); }
          await page.run(`window.__R3D__.setView(null); true`).catch(() => {});
        }
      }
      if (+a.fps > 0) { await page.run(scrollTo(0)); await sleep(500); Object.assign(m, await page.run(measureFrames(+a.fps))); }
      m.stats = await page.run(`window.__R3D__?.stats ? window.__R3D__.stats() : null`);
      m.horizontal_overflow = await page.run(`document.documentElement.scrollWidth > innerWidth + 1`);
      if (m.horizontal_overflow) problems.push(`${name}: halaman melebar melewati layar (scroll horizontal)`);
      await page.close();
    }
    if (a['check-reduced-motion']) {
      const page = await openPage(browser.cdp, site.url, DEVICES[devices[0]], problems, { reduced: true, timeout: +a.timeout, hide: a.hide });
      await sleep(1200);
      const moved = (await page.watch(2000)) > 1;
      metrics.reduced_motion_respected = !moved;
      if (moved) problems.push('gerakan tetap berjalan sendiri walau prefers-reduced-motion aktif');
      await page.close();
    }
  } finally {
    await browser?.close();
    site.close();
  }
  metrics.software_rendering = /swiftshader|llvmpipe|basic render|software/i.test(metrics.gpu ?? '');
  metrics.errors = problems;
  metrics.warnings = warnings;
  const evidence = { schema: 'r3d-evidence/1', tool: 'capture-web', kind: 'web', created: new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19),
    inputs: files.map((f) => ({ path: path.resolve(f), sha256: createHash('sha256').update(fs.readFileSync(f)).digest('hex') })), context: { devices }, metrics, notes: [] };
  fs.writeFileSync(path.join(a.out, 'web.json'), JSON.stringify(evidence, null, 2));
  console.log(`GPU: ${metrics.gpu}${metrics.software_rendering ? '  (RENDER SOFTWARE: angka FPS tidak mewakili perangkat nyata)' : ''}`);
  for (const d of devices) {
    const m = metrics[d];
    if (m.fps) console.log(`${d}: ${m.fps.toFixed(1)} fps, median ${m.frame_ms_median.toFixed(1)} ms, p95 ${m.frame_ms_p95.toFixed(1)} ms, terburuk ${m.frame_ms_max.toFixed(1)} ms`);
    if (m.stats) console.log(`${d}: ${JSON.stringify(m.stats)}`);
  }
  if (devices.some((d) => DEVICES[d].mobile)) console.log('Catatan: mobile di sini emulasi layar pada GPU komputer ini, bukan kinerja ponsel sungguhan.');
  for (const w of warnings) console.log(`Peringatan: ${w}`);
  for (const p of problems) console.log(`MASALAH: ${p}`);
  console.log(`${files.length} gambar di ${path.resolve(a.out)}`);
  return problems.length ? 1 : 0;
}

main().then((c) => { process.exitCode = c; }, (e) => { console.error(`Galat: ${e.message}`); process.exitCode = 2; });
