const $ = id => document.getElementById(id);
const cam = $('cam'), log = $('log');
const sleep = ms => new Promise(r => setTimeout(r, ms));
let buffer = [];            // recent camera frames {t, data(base64 jpeg), sig}; never shown in the UI, sent to Claude as context
let history = [];           // text-only turns
let abortCtl = null, busy = false, speakQ = [], speaking = false, lastWatchSig = null, lastText = '';

// ---------- settings (persisted) ----------
const DEFAULTS = {source: 'camera', interval: 2, memory: 60, send: 3, width: 640, voice: '', rate: 1, speak: true, watch: false, wakeOn: true, chime: false, seen: false};
let S = {...DEFAULTS};
try { Object.assign(S, JSON.parse(localStorage.getItem('clc2') || '{}')); } catch (e) {}
const save = () => { try { localStorage.setItem('clc2', JSON.stringify(S)); } catch (e) {} };
const keepN = () => Math.max(2, Math.ceil(S.memory / S.interval) + 1);

// ---------- state / status pill ----------
let micMuted = false, micBlocked = false, awaiting = false, wakeHeard = false, pttHeld = false, subText = '';
function state() {
  if (busy) return 'thinking';
  if (speaking) return 'speaking';
  if (micMuted) return 'muted';
  if (micBlocked) return 'blocked';
  if (awaiting || wakeHeard || pttHeld) return 'listening';
  return 'idle';
}
function render() {
  const st = state(); document.body.dataset.state = st;
  const T = {
    idle: [S.wakeOn && SR ? 'Say “Hey Claude”' : 'Hold Space to talk', ''],
    listening: ['Listening…', subText || (awaiting ? 'Go ahead, I’m listening' : '')],
    thinking: ['Thinking…', 'Esc to stop'], speaking: ['Speaking', 'Esc to stop'],
    muted: ['Mic is muted', 'Click Mute to turn back on'], blocked: ['Mic access is blocked', '']}[st];
  $('pillText').textContent = T[0];
  const sub = $('pillSub');
  if (st === 'blocked') sub.innerHTML = '<a href="#" class="link" id="fixMic">Fix…</a>'; else sub.textContent = T[1];
  $('muteLbl').textContent = micMuted ? 'Muted' : 'Mute'; $('mute').classList.toggle('is-muted', micMuted);
  document.querySelector('#mute .ic').textContent = micMuted ? '🔇' : '🎙';
  $('ptt').classList.toggle('active', pttHeld);
  const sp = log.querySelector('.m.a.speaking'); if (sp && !speaking) sp.classList.remove('speaking');
}
document.addEventListener('click', e => { if (e.target.id === 'fixMic') { e.preventDefault(); fetch('/api/open?pane=mic', {method: 'POST'}); } });

function say(text, cls) {
  const atBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
  const d = document.createElement('div'); d.className = 'm ' + cls; d.textContent = text; log.appendChild(d);
  if (atBottom) log.scrollTop = log.scrollHeight; return d;
}
function dismissHint() { const h = $('hint'); if (h) { h.classList.add('gone'); setTimeout(() => h.remove(), 300); } }
if (S.seen) $('hint').remove();

// ---------- camera + frame buffer (background only) ----------
const canvas = document.createElement('canvas'), ctx = canvas.getContext('2d', {willReadFrequently: true});
function grab() {
  if (!cam.videoWidth) return null;
  const w = S.source === 'screen' ? Math.min(1600, Math.round(S.width * 1.8)) : S.width, h = Math.round(w * cam.videoHeight / cam.videoWidth);
  canvas.width = w; canvas.height = h; ctx.drawImage(cam, 0, 0, w, h);
  return {t: Date.now(), data: canvas.toDataURL('image/jpeg', 0.7).split(',')[1], sig: signature()};
}
function signature() { // 16x16 grayscale thumbnail for change detection
  const s = document.createElement('canvas'); s.width = s.height = 16;
  const c = s.getContext('2d'); c.drawImage(canvas, 0, 0, 16, 16);
  const d = c.getImageData(0, 0, 16, 16).data, o = [];
  for (let i = 0; i < d.length; i += 4) o.push((d[i] + d[i + 1] + d[i + 2]) / 3);
  return o;
}
const diff = (a, b) => a && b ? a.reduce((s, v, i) => s + Math.abs(v - b[i]), 0) / a.length : 0;
let captureTimer;
function startCapture() {
  clearInterval(captureTimer);
  captureTimer = setInterval(() => {
    const f = grab(); if (!f) return;
    buffer.push(f); while (buffer.length > keepN()) buffer.shift();
    if (S.watch) watchTick(f);
  }, S.interval * 1000);
}
function pickFrames() { // newest frame plus evenly spaced earlier ones
  const now = grab(); const all = now ? [...buffer, now] : [...buffer];
  const n = Math.min(S.send, all.length); if (!n) return [];
  const idx = n === 1 ? [all.length - 1] : [...new Set(Array.from({length: n}, (_, i) => Math.round(i * (all.length - 1) / (n - 1))))];
  const picked = idx.map(i => all[i]), ref = Date.now();
  if (now) { buffer.push(now); while (buffer.length > keepN()) buffer.shift(); }
  return picked.map((f, i) => ({label: (S.source === 'screen' ? 'Screen' : 'Frame') + (i === picked.length - 1 ? ' (now)' : ` (${Math.round((ref - f.t) / 1000)}s ago)`), data: f.data}));
}
$('retry').onclick = () => { $('blocker').hidden = true; initCam(); };
let curStream = null;
const SCREEN_NOTE = 'The images are screenshots of the user\'s computer screen, not a camera. Help with what they are working on: read on-screen text, code, errors and documents, and explain or suggest next steps. Refer to specific things you can see. If text is too small to read reliably, say so. Never repeat passwords, keys or other secrets you see.';
async function initCam() {
  if (curStream) { curStream.getTracks().forEach(t => t.stop()); curStream = null; }
  buffer = []; lastWatchSig = null; clearInterval(captureTimer);
  document.body.dataset.src = S.source;
  document.querySelectorAll('#srcSeg button').forEach(b => b.classList.toggle('sel', b.dataset.src === S.source));
  const screen = S.source === 'screen';
  try {
    if (screen && window.clcNative && (await clcNative.screenStatus()) !== 'granted') {
      // The first capture attempt makes macOS show its Screen Recording prompt; it only takes effect after a restart.
      const e = new Error('screen-permission'); e.name = 'ScreenPermission'; try { await navigator.mediaDevices.getDisplayMedia({video: true}).then(s => s.getTracks().forEach(t => t.stop())); } catch (x) {} throw e;
    }
    const s = screen ? await navigator.mediaDevices.getDisplayMedia({video: {frameRate: 5}, audio: false})
                     : await navigator.mediaDevices.getUserMedia({video: {width: {ideal: 1280}, height: {ideal: 720}}, audio: false});
    curStream = s; cam.srcObject = s; await cam.play(); $('blocker').hidden = true;
    if (window.clcNative) clcNative.hideFromCapture(screen);
    if (screen) s.getVideoTracks()[0].onended = () => { S.source = 'camera'; save(); initCam(); say('Screen sharing stopped, so I switched back to the camera.', 's'); };
    startCapture();
  } catch (e) {
    if (window.clcNative) clcNative.hideFromCapture(false);
    if (screen) {
      $('blockerTitle').textContent = 'Screen sharing isn’t allowed yet';
      $('blockerMsg').textContent = e.name === 'ScreenPermission' || e.name === 'NotAllowedError' ? 'Turn on Claude Live Cam in System Settings → Privacy & Security → Screen & System Audio Recording, then quit and reopen the app and pick Screen again.' : `Couldn’t share the screen: ${e.message}`;
      $('fixCam').onclick = ev => { ev.preventDefault(); window.clcNative ? clcNative.openScreenPane() : fetch('/api/open?pane=screen', {method: 'POST'}); };
      $('blocker').hidden = false; return;
    }
    $('fixCam').onclick = ev => { ev.preventDefault(); fetch('/api/open?pane=camera', {method: 'POST'}); };
    const M = {NotAllowedError: 'Allow camera access for this app in System Settings → Privacy & Security → Camera, then try again. You can still talk to Claude without it.',
      NotFoundError: 'No camera found. Plug one in and try again.',
      NotReadableError: 'The camera is in use by another app (Zoom, FaceTime…). Close it and try again.'};
    $('blockerTitle').textContent = e.name === 'NotAllowedError' ? 'Camera access is blocked' : 'Camera unavailable';
    $('blockerMsg').textContent = M[e.name] || `Couldn’t start the camera: ${e.message}`; $('blocker').hidden = false;
  }
}
document.querySelectorAll('#srcSeg button').forEach(b => b.onclick = () => { if (S.source === b.dataset.src) return; S.source = b.dataset.src; save(); initCam(); });

// ---------- speech out ----------
let voices = [];
const GOOD = /premium|enhanced|natural|neural|siri/i;
const PREF = ['Ava', 'Zoe', 'Evan', 'Allison', 'Samantha', 'Google US English', 'Flo', 'Shelley', 'Reed', 'Daniel'];
function loadVoices() {
  voices = speechSynthesis.getVoices().filter(v => v.lang.startsWith('en')); const sel = $('voice'); if (!voices.length) return;
  sel.innerHTML = '';
  const good = voices.filter(v => GOOD.test(v.name)), rest = voices.filter(v => !GOOD.test(v.name));
  const group = (label, list) => { if (!list.length) return; const g = document.createElement('optgroup'); g.label = label;
    list.forEach(v => { const o = document.createElement('option'); o.value = v.name; o.textContent = v.name.replace(/\s*\(.*?\)\s*$/, m => m) + ` (${v.lang})`; g.appendChild(o); }); sel.appendChild(g); };
  group('More natural', good); group('Standard', rest);
  const ranked = [...good, ...PREF.map(p => voices.find(v => v.name.includes(p))).filter(Boolean)];
  sel.value = voices.some(v => v.name === S.voice) ? S.voice : (ranked[0] || voices[0]).name;
}
speechSynthesis.onvoiceschanged = loadVoices; loadVoices();
function makeUtterance(t) { const u = new SpeechSynthesisUtterance(t); u.voice = voices.find(v => v.name === $('voice').value) || null; u.rate = S.rate; return u; }
function enqueueSpeech(s) { if (S.speak && s.trim()) { speakQ.push(s.trim()); pump(); } }
function pump() {
  if (speaking || !speakQ.length) return;
  speaking = true; syncRecog(); render();
  log.querySelector('.m.a:last-of-type')?.classList.add('speaking');
  const u = makeUtterance(speakQ.shift());
  const next = () => { speaking = false; if (speakQ.length) pump(); else { render(); setTimeout(syncRecog, 400); } };
  u.onend = next; u.onerror = next; speechSynthesis.speak(u);
}
function stopSpeaking() { speakQ = []; speechSynthesis.cancel(); speaking = false; render(); setTimeout(syncRecog, 200); }

// ---------- speech in: always-on wake word + push-to-talk ----------
const NativeSR = window.SpeechRecognition || window.webkitSpeechRecognition;
let SR = (/Electron\//.test(navigator.userAgent) || localStorage.clcLocalSR) ? window.LocalSR : (NativeSR || window.LocalSR);
let rec = null, recMode = null, failStreak = 0, awaitTimer = null, pttText = '', restartTimer = null;
const wantRecog = () => SR && !micMuted && !micBlocked && !speaking && !document.hidden && (pttHeld || S.wakeOn);
function syncRecog() {
  const want = wantRecog() ? (pttHeld ? 'ptt' : 'wake') : null;
  if (rec && recMode !== want) { const r = rec; r.onend = null; rec = null; try { r.abort(); } catch (e) {} if (recMode === 'ptt') finishPtt(); recMode = null; }
  if (!rec && want && !restartTimer) startRecog(want);
  if (!want) { awaiting = false; wakeHeard = false; subText = ''; }
  render();
}
function startRecog(mode) {
  const r = new SR(); r.lang = 'en-US'; r.interimResults = true; r.continuous = mode === 'wake';
  rec = r; recMode = mode; pttText = ''; const t0 = Date.now();
  r.onresult = e => {
    let interim = '';
    for (let i = e.resultIndex; i < e.results.length; i++) { const res = e.results[i], t = res[0].transcript; if (res.isFinal) onFinal(t, mode); else interim += t; }
    onInterim(interim, mode);
  };
  r.onerror = e => {
    if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { micBlocked = true; say('Microphone access is blocked. Allow it in System Settings → Privacy & Security → Microphone, then click “Fix…”. Typing still works.', 'err'); }
    else if (e.error === 'network' && SR !== window.LocalSR) { localStorage.clcLocalSR = '1'; SR = window.LocalSR; say('Chrome’s speech service is unreachable, so I switched to on-device speech recognition.', 's'); }
    else if (e.error === 'network') { failStreak += 2; say('On-device speech recognition isn’t ready yet (the model may still be loading). Retrying…', 's'); }
    else if (e.error === 'audio-capture') { micBlocked = true; say('No microphone found.', 'err'); }
  };
  r.onend = () => {
    if (rec !== r) return; rec = null; const m = recMode; recMode = null;
    if (m === 'ptt') finishPtt();
    failStreak = Date.now() - t0 < 1500 ? failStreak + 1 : 0;
    awaiting = awaiting && Date.now() < awaitUntil; wakeHeard = false; render();
    restartTimer = setTimeout(() => { restartTimer = null; syncRecog(); }, Math.min(300 + failStreak * 700, 6000));
  };
  try { r.start(); } catch (e) { rec = null; }
  render();
}
let awaitUntil = 0;
function onInterim(t, mode) {
  if (mode === 'ptt') { subText = t; $('text').value = pttText + t; return render(); }
  if (awaiting) { subText = t; return render(); }
  const p = Wake.parseWake(t);
  if (p && !wakeHeard) { wakeHeard = true; chime(); flashPill(); }
  if (p) subText = p.command; else if (wakeHeard) subText = ''; else return;
  render();
}
function onFinal(t, mode) {
  if (mode === 'ptt') { pttText += t; return; }
  const p = Wake.parseWake(t);
  if (awaiting && Date.now() < awaitUntil) { endAwait(); const c = (p ? p.command : t).trim(); if (c) submit(c, true); return; }
  wakeHeard = false; subText = '';
  if (!p) return render();
  if (p.command) submit(p.command, true);
  else { awaiting = true; awaitUntil = Date.now() + 8000; clearTimeout(awaitTimer); awaitTimer = setTimeout(() => { endAwait(); render(); }, 8000); }
  render();
}
function endAwait() { awaiting = false; wakeHeard = false; subText = ''; clearTimeout(awaitTimer); }
function finishPtt() { const t = pttText.trim(); pttText = ''; subText = ''; $('text').value = ''; syncForm(); if (t) submit(t, true); }
function stopListening() { pttHeld = false; if (rec && recMode === 'ptt') { try { rec.stop(); } catch (e) {} pttHeld = false; render(); } else syncRecog(); }
let actx;
function chime() { if (!S.chime) return; try { actx = actx || new AudioContext(); const o = actx.createOscillator(), g = actx.createGain(); o.frequency.value = 880; g.gain.value = 0.15; o.connect(g); g.connect(actx.destination); o.start(); o.stop(actx.currentTime + 0.08); } catch (e) {} }
function flashPill() { const p = $('pill'); p.classList.add('flash'); setTimeout(() => p.classList.remove('flash'), 400); }

function startPtt() {
  if (micMuted || micBlocked) return;
  if (busy || speaking) { stopAll(); return; }
  if (!SR) { say('Speech recognition isn’t available in this browser. Use Chrome. You can still type.', 'err'); return; }
  endAwait(); pttHeld = true; syncRecog();
}

// ---------- ask Claude ----------
async function submit(text, voice) {
  if (busy || speaking || speakQ.length) { stopAll(); for (let i = 0; i < 60 && busy; i++) await sleep(50); }
  ask(text, {voice});
}
async function ask(text, opts = {}) {
  if (busy) return; busy = true; lastText = text; stopSpeaking(); render();
  const frames = pickFrames();
  if (!opts.silent) { dismissHint(); say(text, 'u' + (opts.voice ? ' voice' : '')); }
  let bubble = null, full = '', pending = '';
  const ensure = () => bubble || (bubble = say('', 'a'));
  const fail = msg => { const b = ensure(); b.className = 'm err'; b.textContent = msg; const l = document.createElement('a'); l.href = '#'; l.className = 'link'; l.textContent = '  Try again'; l.onclick = e => { e.preventDefault(); b.remove(); submit(text, opts.voice); }; b.appendChild(l); };
  try {
    abortCtl = new AbortController();
    const res = await fetch('/api/chat', {signal: abortCtl.signal, method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({history, frames, text, system: [S.source === 'screen' ? SCREEN_NOTE : '', opts.system || ''].filter(Boolean).join(' ')})});
    const reader = res.body.getReader(), dec = new TextDecoder(); let buf = '';
    while (true) {
      const {value, done} = await reader.read(); if (done) break;
      buf += dec.decode(value, {stream: true}); const parts = buf.split('\n\n'); buf = parts.pop();
      for (const p of parts) {
        if (!p.startsWith('data:')) continue; const ev = JSON.parse(p.slice(5));
        if (ev.error) { fail(ev.error); throw new Error('handled'); }
        if (ev.t) {
          full += ev.t; pending += ev.t; if (!opts.silent) { ensure().textContent = full; }
          if (opts.silent) continue;
          let m; while ((m = pending.match(/^(.*?[.!?])(\s+|$)(?=\S)/s))) { enqueueSpeech(m[1]); pending = pending.slice(m[0].length); }
        }
      }
    }
    if (opts.silent && /^\W*ok\W*$/i.test(full)) { busy = false; abortCtl = null; render(); return; }
    if (opts.silent) { dismissHint(); ensure().textContent = full; enqueueSpeech(full); pending = ''; }
    if (pending.trim()) enqueueSpeech(pending);
    if (full) { history.push({role: 'user', text: `${text}  [${frames.length} ${S.source === 'screen' ? 'screenshots' : 'frames'} attached]`}, {role: 'assistant', text: full}); history = history.slice(-20); }
    if (!S.seen && full) { S.seen = true; save(); dismissHint(); }
  } catch (e) {
    if (e.name === 'AbortError') { if (bubble) bubble.textContent = full + ' (stopped)'; if (full) history.push({role: 'user', text: `${text}  [${frames.length} ${S.source === 'screen' ? 'screenshots' : 'frames'} attached]`}, {role: 'assistant', text: full}); }
    else if (e.message !== 'handled') fail('Error: ' + e.message);
  }
  busy = false; abortCtl = null; render();
  if (!speaking && !speakQ.length) setTimeout(syncRecog, 200);
}
function stopAll() { abortCtl?.abort(); stopSpeaking(); render(); }

// ---------- watch mode ----------
let lastWatchAsk = 0;
function watchTick(f) {
  if (busy || speaking || awaiting || pttHeld) return;
  if (lastWatchSig && diff(f.sig, lastWatchSig) > 18 && Date.now() - lastWatchAsk > 15000) {
    lastWatchAsk = Date.now();
    ask((S.source === 'screen' ? '(Automatic check: the screen changed noticeably.' : '(Automatic check: the scene changed noticeably.')+' If something notable happened, say it in one short sentence. If not, reply exactly "ok".)', {silent: true, system: 'In watch mode, stay silent unless something notable happens: reply exactly "ok" if nothing is worth saying.'});
  }
  lastWatchSig = f.sig;
}

// ---------- controls ----------
const syncForm = () => $('form').classList.toggle('has-text', !!$('text').value.trim());
$('text').oninput = syncForm;
$('form').onsubmit = e => { e.preventDefault(); const t = $('text').value.trim(); if (t) { $('text').value = ''; syncForm(); submit(t, false); } };
$('mute').onclick = toggleMute;
function toggleMute() { micMuted = !micMuted; if (micMuted) stopAll(); endAwait(); syncRecog(); }
$('stop').onclick = stopAll;
function toggleChip(id, key) { S[key] = !S[key]; save(); paintChips(); return S[key]; }
function paintChips() { [['speakBtn', 'speak'], ['watchBtn', 'watch']].forEach(([id, k]) => { const b = $(id); b.classList.toggle('on', S[k]); b.classList.toggle('dotted', k === 'watch' && S[k]); b.setAttribute('aria-pressed', S[k]); }); }
$('speakBtn').onclick = () => { if (!toggleChip('speakBtn', 'speak')) stopSpeaking(); };
$('watchBtn').onclick = () => { toggleChip('watchBtn', 'watch'); lastWatchSig = null; };
paintChips();
$('ptt').onmousedown = $('ptt').ontouchstart = e => { e.preventDefault(); startPtt(); };
$('ptt').onmouseup = $('ptt').onmouseleave = $('ptt').ontouchend = () => { if (pttHeld) stopListening(); };

let spaceDown = false;
const typing = t => t.closest && t.closest('input, textarea, select');
const inDrawer = () => !$('drawer').hidden;
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { if (busy || speaking || speakQ.length) stopAll(); else if (inDrawer()) closeDrawer(); else endAwait(), render(); return; }
  if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === 'm') { e.preventDefault(); toggleMute(); return; }
  if ((e.metaKey || e.ctrlKey) && e.key === ',') { e.preventDefault(); openDrawer(); return; }
  if (e.code !== 'Space' || e.repeat || spaceDown || typing(e.target) || inDrawer()) return;
  if (e.target.closest && e.target.closest('button') && e.target.id !== 'ptt') e.target.blur();
  e.preventDefault(); spaceDown = true; startPtt();
});
document.addEventListener('keyup', e => { if (e.code === 'Space' && spaceDown) { spaceDown = false; if (pttHeld) stopListening(); } });
addEventListener('blur', () => { if (spaceDown) { spaceDown = false; if (pttHeld) stopListening(); } });
document.addEventListener('visibilitychange', syncRecog);

// ---------- settings drawer ----------
function openDrawer() { $('drawer').hidden = false; $('scrim').hidden = false; paintSettings(); }
function closeDrawer() { $('drawer').hidden = true; $('scrim').hidden = true; }
$('gear').onclick = openDrawer; $('closeDrawer').onclick = closeDrawer; $('scrim').onclick = closeDrawer;
function paintSettings() {
  document.querySelectorAll('.seg').forEach(s => s.querySelectorAll('button').forEach(b => b.classList.toggle('sel', +b.dataset.v === +S[s.dataset.key])));
  $('wakeOn').checked = S.wakeOn; $('chime').checked = S.chime; $('send').value = S.send; $('rate').value = S.rate; $('rateVal').textContent = (+S.rate).toFixed(2).replace(/0$/, '') + '×';
}
document.querySelectorAll('.seg button').forEach(b => b.onclick = () => { const k = b.parentElement.dataset.key; S[k] = +b.dataset.v; save(); paintSettings(); if (k === 'interval') startCapture(); });
$('wakeOn').onchange = e => { S.wakeOn = e.target.checked; save(); endAwait(); syncRecog(); };
$('chime').onchange = e => { S.chime = e.target.checked; save(); if (S.chime) chime(); };
$('send').onchange = e => { S.send = Math.min(8, Math.max(1, +e.target.value || 3)); save(); paintSettings(); };
$('rate').oninput = e => { S.rate = +e.target.value; save(); paintSettings(); };
$('voice').onchange = e => { S.voice = e.target.value; save(); };
$('sample').onclick = () => { speechSynthesis.cancel(); speechSynthesis.speak(makeUtterance('Hi, I’m Claude. This is how I sound.')); };
$('refreshVoices').onclick = loadVoices;
let clearT; $('clear').onclick = e => { const b = e.target; if (b.dataset.armed) { history = []; log.innerHTML = ''; say('Conversation cleared', 's'); b.textContent = 'Clear conversation'; delete b.dataset.armed; clearTimeout(clearT); } else { b.dataset.armed = 1; b.textContent = 'Click again to clear'; clearT = setTimeout(() => { b.textContent = 'Clear conversation'; delete b.dataset.armed; }, 3000); } };

// ---------- start ----------
fetch('/api/status').then(r => r.json()).then(s => {
  if (!s.key) say(s.backend === 'cli' ? 'The Claude CLI was not found on this computer, so replies will not work. Install Claude Code and sign in.' : s.backend === 'codex' ? 'The Codex CLI was not found on this computer, so replies will not work. Install Codex and sign in.' : 'No ANTHROPIC_API_KEY set on the server. Set it and restart.', 'err');
});
if (!SR) say('Voice input needs Chrome. You can still type.', 'err');
render(); initCam(); syncRecog();
