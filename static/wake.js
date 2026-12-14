// Wake-word parsing. Pure functions, so they can be tested in node (see test/wake.test.js).
// Speech recognition often mishears "Claude" (clawed, cloud, claud, clod...), so we accept common variants.
// Bare "cloud"/"clyde" only count when preceded by "hey"/"ok", to avoid triggering on normal talk about clouds.
(function (root) {
  const STRONG = '(?:claude|claud|clawd|clawed|claudia|clod|cload)';
  const WEAK = '(?:cloud|clyde|clyd|clawd)';
  const GREET = '(?:hey|hi|hello|okay|ok|yo|hay|a)';
  const RE = new RegExp(
    '(?:^|[\\s,.!?])(?:' + GREET + '[\\s,]+(?:' + STRONG + '|' + WEAK + ')|' + STRONG + ')(?=$|[\\s,.!?:])', 'i');

  // Returns null if no wake word, else {command} (command may be '' if only the wake word was said).
  function parseWake(text) {
    if (!text) return null;
    const m = RE.exec(text);
    if (!m) return null;
    // Only treat the wake word as an address if it appears early in the utterance (first ~6 words) or at the end ("...what is that, Claude").
    const before = text.slice(0, m.index).trim().split(/\s+/).filter(Boolean).length;
    const after = text.slice(m.index + m[0].length);
    if (before > 6 && after.trim().length > 0) return null;
    let command = after.replace(/^[\s,.!?:;-]+/, '').trim();
    if (!command) command = text.slice(0, m.index).trim().replace(/[,;:\s]+$/, "");   // "what is that, Claude"
    return { command };
  }

  const api = { parseWake };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Wake = api;
})(typeof self !== 'undefined' ? self : this);
