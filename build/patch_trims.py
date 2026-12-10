# R48: bank 2 fuel trims (V6, V8, flat-six): decoded in both apps, shown in the fuel-trim tile, checked in the analysis
# app per bank and against each other (one bank lean on its own points to a leak or injector on that side).
from patch_phone import rep

def patch_trims_common(s):
    s = rep(s, "  '07': { key: 'ltft',     name: 'Long-term fuel trim B1',   unit: '%',    f: a => (a - 128) * 100 / 128, dp: 1 },\n",
               "  '07': { key: 'ltft',     name: 'Long-term fuel trim B1',   unit: '%',    f: a => (a - 128) * 100 / 128, dp: 1 },\n"
               "  '08': { key: 'stft2',    name: 'Short-term fuel trim B2',  unit: '%',    f: a => (a - 128) * 100 / 128, dp: 1 },\n"
               "  '09': { key: 'ltft2',    name: 'Long-term fuel trim B2',   unit: '%',    f: a => (a - 128) * 100 / 128, dp: 1 },\n")
    old_tile = """  if (V.stft != null || V.ltft != null) {
    const tot = (V.stft || 0) + (V.ltft || 0), a = Math.abs(tot);
    const st = a < 5 ? { s: 'Balanced', c: C.green } : a < 10 ? { s: tot > 0 ? 'Running lean' : 'Running rich', c: C.yellow } : { s: tot > 0 ? 'Lean — check' : 'Rich — check', c: C.red };
    setTile('trim', (tot >= 0 ? '+' : '−') + Math.abs(tot).toFixed(1) + ' %', st.s, C.text, st.c);
  } else"""
    new_tile = """  if (V.stft != null || V.ltft != null) {
    const sg = x => (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(1);
    const tot = (V.stft || 0) + (V.ltft || 0), two = V.stft2 != null || V.ltft2 != null, tot2 = (V.stft2 || 0) + (V.ltft2 || 0);
    const worst = two && Math.abs(tot2) > Math.abs(tot) ? tot2 : tot, a = Math.abs(worst);
    let st = a < 5 ? { s: 'Balanced', c: C.green } : a < 10 ? { s: worst > 0 ? 'Running lean' : 'Running rich', c: C.yellow } : { s: worst > 0 ? 'Lean — check' : 'Rich — check', c: C.red };
    if (two && Math.abs(tot - tot2) >= 8 && st.c !== C.red) st = { s: 'Banks differ', c: C.yellow };
    setTile('trim', two ? sg(tot) + ' / ' + sg(tot2) + ' %' : sg(tot) + ' %', two ? 'B1 / B2 · ' + st.s : st.s, C.text, st.c);
  } else"""
    s = rep(s, old_tile, new_tile)
    return s

def patch_trims_analysis(s):
    old = """  if (H.stft) {
    const lt = H.ltft || [];
    const tot = H.stft.map(p => { let l = 0; for (let i = lt.length - 1; i >= 0; i--) if (lt[i][0] <= p[0]) { l = lt[i][1]; break; } return [p[0], p[1] + l]; });
    add(episodes(tot, p => Math.abs(p[1]) > 10, 10), C.yellow, 'Fuel mixture off', e => 'total trim ' + (maxOf(e) > 10 ? '+' + maxOf(e).toFixed(1) : minOf(e).toFixed(1)) + ' %' + dur(e));
  }"""
    new = """  // fuel mixture per bank (short + long-term trim); with two banks, also whether they disagree
  const totTrim = (st, lt = []) => st.map(p => { let l = 0; for (let i = lt.length - 1; i >= 0; i--) if (lt[i][0] <= p[0]) { l = lt[i][1]; break; } return [p[0], p[1] + l]; });
  const tot1 = H.stft ? totTrim(H.stft, H.ltft) : null, tot2 = H.stft2 ? totTrim(H.stft2, H.ltft2) : null;
  for (const [tot, bank] of [[tot1, tot2 ? ' (bank 1)' : ''], [tot2, ' (bank 2)']]) if (tot)
    add(episodes(tot, p => Math.abs(p[1]) > 10, 10), C.yellow, 'Fuel mixture off' + bank, e => 'total trim ' + (maxOf(e) > 10 ? '+' + maxOf(e).toFixed(1) : minOf(e).toFixed(1)) + ' %' + dur(e));
  if (tot1 && tot2) {
    const near = (pts, t) => { let lo = 0, hi = pts.length - 1, r = null; while (lo <= hi) { const m = (lo + hi) >> 1; if (pts[m][0] <= t) { r = pts[m]; lo = m + 1; } else hi = m - 1; } return r && t - r[0] <= 15000 ? r[1] : null; };
    const rpmH = H.rpm || [], coolH = H.coolant || [];
    const diff = tot1.map(p => { const b = near(tot2, p[0]), r = near(rpmH, p[0]), c = near(coolH, p[0]); return b == null || r == null || r < 900 || (c != null && c < 70) ? null : [p[0], p[1] - b]; }).filter(Boolean);
    add(episodes(diff, p => Math.abs(p[1]) >= 8, 20), C.yellow, 'Engine banks running differently',
      e => { const m = Math.abs(maxOf(e)) > Math.abs(minOf(e)) ? maxOf(e) : minOf(e); return 'bank ' + (m > 0 ? 1 : 2) + ' up to ' + Math.abs(m).toFixed(1) + ' % leaner than bank ' + (m > 0 ? 2 : 1) + dur(e) + ': a vacuum leak, injector or sensor on that side'; }, 30);
  }"""
    return rep(s, old, new)
