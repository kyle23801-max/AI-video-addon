// LocalSR: drop-in replacement for webkitSpeechRecognition that works offline.
// Records the mic, cuts it into utterances with a simple energy detector, and sends each one to the
// local server (/api/stt, faster-whisper). Used in the Electron app, or when Chrome's recognizer has no internet.
(function () {
  class LocalSR {
    constructor() { this.continuous = false; this.interimResults = false; this.lang = 'en-US'; this._on = false; }
    async start() {
      if (this._on) return; this._on = true;
      try {
        this._stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
      } catch (e) { this._on = false; this.onerror && this.onerror({ error: e.name === 'NotFoundError' ? 'audio-capture' : 'not-allowed' }); this.onend && this.onend(); return; }
      if (!this._on) { this._stream.getTracks().forEach(t => t.stop()); return; }
      const ctx = this._ctx = new AudioContext(); this._rate = ctx.sampleRate;
      const src = ctx.createMediaStreamSource(this._stream);
      const proc = this._proc = ctx.createScriptProcessor(4096, 1, 1);
      const mute = ctx.createGain(); mute.gain.value = 0;
      this._buf = []; this._pre = []; this._speech = false; this._silent = 0; this._floor = 0.005; this._len = 0; this._pending = 0; this._results = [];
      this.onstart && this.onstart();
      proc.onaudioprocess = e => this._frame(new Float32Array(e.inputBuffer.getChannelData(0)));
      src.connect(proc); proc.connect(mute); mute.connect(ctx.destination);
    }
    _frame(d) {
      if (!this._on) return;
      let s = 0; for (let i = 0; i < d.length; i++) s += d[i] * d[i]; const rms = Math.sqrt(s / d.length);
      const secs = d.length / this._rate;
      if (!this._speech) this._floor = Math.min(0.02, this._floor * 0.95 + rms * 0.05);
      const thr = Math.max(0.012, this._floor * 3);
      if (rms > thr) { if (!this._speech) { this._speech = true; this._buf = this._pre.slice(); } this._silent = 0; }
      else if (this._speech) this._silent += secs;
      if (this._speech) { this._buf.push(d); this._len += secs; if (this._silent > 0.8 || this._len > 20) this._flush(); }
      else { this._pre.push(d); if (this._pre.length > 3) this._pre.shift(); }
    }
    _flush() {
      const bufs = this._buf, voiced = this._len - this._silent; this._buf = []; this._speech = false; this._silent = 0; this._len = 0;
      if (voiced < 0.25) return;
      let n = 0; bufs.forEach(b => n += b.length); const all = new Float32Array(n); let o = 0; bufs.forEach(b => { all.set(b, o); o += b.length; });
      const ratio = this._rate / 16000, m = Math.floor(n / ratio), pcm = new Int16Array(m);
      for (let i = 0; i < m; i++) { const a = Math.floor(i * ratio), b = Math.min(n, Math.floor((i + 1) * ratio)); let t = 0; for (let j = a; j < b; j++) t += all[j]; const v = t / Math.max(1, b - a); pcm[i] = Math.max(-1, Math.min(1, v)) * 32767; }
      this._pending++;
      fetch('/api/stt', { method: 'POST', body: pcm.buffer }).then(r => r.json()).then(j => {
        if (j.error) throw new Error(j.error);
        const t = (j.text || '').trim();
        if (t && this._alive()) { const res = [{ transcript: t, confidence: 1 }]; res.isFinal = true; this._results.push(res); this.onresult && this.onresult({ resultIndex: this._results.length - 1, results: this._results }); }
      }).catch(() => { if (this._alive()) this.onerror && this.onerror({ error: 'network', local: true }); })
        .finally(() => { this._pending--; if (this._stopping && !this._pending) this._end(); });
    }
    _alive() { return this._on || this._stopping; }
    stop() {   // finish what was said, deliver the result, then end
      if (!this._on) return; this._on = false; this._stopping = true; this._teardown();
      if (this._speech) this._flush();
      if (!this._pending) this._end();
    }
    abort() { this._on = false; this._stopping = false; this._teardown(); }
    _teardown() { try { this._proc && (this._proc.onaudioprocess = null, this._proc.disconnect()); this._stream && this._stream.getTracks().forEach(t => t.stop()); this._ctx && this._ctx.close(); } catch (e) {} }
    _end() { if (!this._stopping) return; this._stopping = false; this.onend && this.onend(); }
  }
  window.LocalSR = LocalSR;
})();
