"""R59: more than one computer on 11-bit CAN (the Sprinter's engine 7E8 and, very likely, its 7G-Tronic gearbox 7E9).
Some adapters pass on only the first reply to a request sent to all computers, and which computer answers first varies.
At connect the phone turns headers on once to see which computers answer (waiting the full second if only one does); with
more than one known for the car it asks the engine by its own address (ATSH7E0) so another computer's reply can't stand in
for it, and reads each other computer directly (status, stored and pending codes) at connect and about once a minute. The
known computers are kept on the car (details.ecus). The analysis app follows the ATSH lines in the recording, so the other
computers' replies are kept out of the engine readings and their fault codes are named after the computer."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:80], s.count(a)); return s.replace(a, b)

NAMES = """/* Computers on 11-bit CAN, by reply address. 7E9 is the gearbox on most cars (the Sprinter's 7G-Tronic). */
const ECU_NAMES = { '7E8': 'engine', '7E9': 'gearbox', '7EA': 'computer 3' };
const ecuName = rx => ECU_NAMES[rx] || 'computer ' + rx;
"""
# ---------- phone ----------
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "function dtcBytes(f) {", NAMES + "function dtcBytes(f) {")
s = rep(s, """    let id = null;
    this.rawLog = true;""", """    let id = null; this.hdr = '7DF'; this.ecus = [];
    this.rawLog = true;""")
s = rep(s, "try { const n = Elm.hex(await this.send('ATDPN')).join(''); this.isCan = /[6-9]$/.test(n); } catch {}",
           "try { const n = Elm.hex(await this.send('ATDPN')).join(''); this.isCan = /[6-9]$/.test(n); this.can11 = /[68]$/.test(n); } catch {}")
old_scan_start = """    this.supported = new Set();
    // every computer that answers lists its own readings: take them all
    let base = 0, lines = r.filter(l => l.includes('4100'));
    while (lines.length) {"""
i = s.index(old_scan_start); j = s.index("    try {   // ignition type", i)
loop = s[i:j]
s = s[:i] + """    await this.scanSupported(r.filter(l => l.includes('4100')));
    // R59: which computers answer; with more than one, ask the engine by its own address from here on
    if (this.can11) {
      status('Checking which computers answer…');
      const ids = await this.findEcus();
      this.log('Computers answering: ' + (ids.length ? ids.map(x => ecuName(x) + ' (' + x + ')').join(', ') : 'not known (no reply addresses)'));
      if (ids.length > 1 && ids.includes('7E8')) await this.engineOnly();
    }
""" + s[j:]
body = loop.replace("    this.supported = new Set();\n", "").replace("    let base = 0, lines = r.filter(l => l.includes('4100'));\n", "")
method = """  /* Which readings the car offers: every computer that answers lists its own readings, take them all */
  async scanSupported(lines) {
    this.supported = new Set(); let base = 0;
""" + body.replace("\n    ", "\n      ") + """  }
  /* R59: which computers answer on 11-bit CAN. Headers on for one 0100; if only one answers, once more waiting the full
     second (some adapters pass on only the first reply). Returns reply addresses, e.g. ['7E8', '7E9']. */
  async findEcus() {
    const parse = lines => lines.map(l => (l.match(/^(7E[8-F])(?:0[1-7])?4100/) || [])[1]).filter(Boolean);
    let ids = [];
    try {
      await this.send('ATH1');
      ids = parse(Elm.hex(await this.send('0100', 3000)));
      if (new Set(ids).size < 2) {
        await this.send('ATAT0'); await this.send('ATSTFF');
        try { ids = ids.concat(parse(Elm.hex(await this.send('0100', 3000)))); } finally { await this.send('ATST32'); await this.send('ATAT1'); }
      }
    } catch {} finally { try { await this.send('ATH0'); } catch {} }
    this.ecus = [...new Set(ids)].sort();
    return this.ecus;
  }
  /* Ask the engine by its own address from now on, so another computer's reply can't stand in for it; re-read its readings */
  async engineOnly() {
    if (this.hdr === '7E0') return;
    await this.send('ATSH7E0'); this.hdr = '7E0';
    let lines = []; try { lines = Elm.hex(await this.send('0100', 3000)).filter(l => l.includes('4100')); } catch {}
    if (lines.length) await this.scanSupported(lines);
  }
  /* Another computer by its own address: status (warning light, code count), stored and pending codes. The ATSH lines in
     the recording tell the analysis app whose replies these are. */
  async readOther(rx) {
    const tx = (parseInt(rx, 16) - 8).toString(16).toUpperCase(), out = { rx };
    try {
      await this.send('ATSH' + tx);
      const m = Elm.hex(await this.send('0101', 2000)).find(l => l.startsWith('4101'));
      if (m) { const a = parseInt(m.slice(4, 6), 16); out.mil = !!(a & 0x80); out.count = a & 0x7f; }
      out.stored = await this.readDtcs('03'); out.pending = await this.readDtcs('07');
    } finally { try { await this.send('ATSH' + (this.hdr || '7DF')); } catch {} }
    return out;
  }
"""
s = rep(s, "  async pid(pid) {", method + "  async pid(pid) {")
s = rep(s, "  S.supported = elm.supported;\n", "  S.supported = elm.supported; S.otherEcus = (elm.ecus || []).filter(x => x !== '7E8'); S.otherAt = 0; S.otherShown = {};\n")
s = rep(s, "    if (cycle % 15 === 0) { try { const v = await elm.voltage(); if (v != null) setValue('battery', v); } catch {} }",
        "    if (cycle % 15 === 0) { try { const v = await elm.voltage(); if (v != null) setValue('battery', v); } catch {} }\n"
        "    if (S.otherEcus && S.otherEcus.length && Date.now() - (S.otherAt || 0) > 60000) { S.otherAt = Date.now(); await readOthers(elm); }   // R59: other computers, about once a minute")
s = rep(s, "async function withExclusive(fn) {", """/* R59: the other computers on the car (the gearbox …), each asked by its own address */
async function readOthers(elm) {
  for (const rx of S.otherEcus || []) {
    if (!S.running || S.elm !== elm) return;
    try {
      const o = await withExclusive(() => elm.readOther(rx)), name = ecuName(rx);
      if (o.mil == null && !(o.stored || []).length && !(o.pending || []).length) { logLine(name + ' (' + rx + '): not answering when asked directly'); continue; }
      logLine(name + ' (' + rx + '): warning light ' + (o.mil ? 'ON' : 'off') + '; stored ' + ((o.stored || []).join(' ') || 'none') + '; pending ' + ((o.pending || []).join(' ') || 'none'));
      if ((o.stored || []).length && !S.otherShown[rx]) { S.otherShown[rx] = 1;
        showMsg('The <b>' + name + '</b> has stored fault code' + (o.stored.length > 1 ? 's' : '') + ': ' + o.stored.map(c => c + (DTC_TEXT[c] ? ' (' + DTC_TEXT[c] + ')' : '')).join(', ') + '. They’re listed under Alerts in the analysis app.', 'err'); }
    } catch (e) { logLine(ecuName(rx) + ': ' + e.message); }
  }
}
async function withExclusive(fn) {""")
s = rep(s, """async function useCarForDrive(car, how) {
  const patch = { details: { ...(car.details || {}), fingerprint: IDENT.fp } };""", """async function useCarForDrive(car, how) {
  const patch = { details: { ...(car.details || {}), fingerprint: IDENT.fp } };
  // R59: the computers known for this car, from this connection and earlier ones
  const ecus = [...new Set([...((car.details && car.details.ecus) || []), ...((S.elm && S.elm.ecus) || [])])].sort();
  if (ecus.length) patch.details.ecus = ecus;
  if (S.elm && S.elm.can11 && ecus.length > 1 && ecus.includes('7E8')) {
    S.otherEcus = ecus.filter(x => x !== '7E8'); S.otherAt = 0;
    const missing = S.otherEcus.filter(x => !(S.elm.ecus || []).includes(x));
    if (missing.length) logLine('Known for this car but not answering together with the engine: ' + missing.map(x => ecuName(x) + ' (' + x + ')').join(', ') + '. Asking each directly.');
    if (S.elm.hdr !== '7E0') withExclusive(() => S.elm.engineOnly()).then(() => { S.supported = S.elm.supported; }).catch(() => {});
  }""")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)

# ---------- analysis ----------
p = 'analysis.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "function dtcBytes(f) {", NAMES + "function dtcBytes(f) {")
s = rep(s, """function fromRaw(rows) {
  const ev = [], rec = [], ssmLast = {};""", """function fromRaw(rows) {
  const ev = [], rec = [], ssmLast = {};
  let hdr = '', heads = false;   // R59: which computer the requests go to (ATSH), and whether replies carry their address (ATH1)
  const other = () => /^7E[1-7]$/.test(hdr);   // a computer other than the engine, asked directly""")
s = rep(s, """    const c = (cmd || '').trim().toUpperCase(); let dec = '';
    if (/^05A800""", """    const c = (cmd || '').trim().toUpperCase(); let dec = '';
    if (c === 'ATZ' || c === 'ATD' || c === 'ATWS') { hdr = ''; heads = false; }
    else if (c.startsWith('ATSH')) hdr = c.slice(4);
    else if (c === 'ATH1') heads = true; else if (c === 'ATH0') heads = false;
    const ecu = other() ? (parseInt(hdr, 16) + 8).toString(16).toUpperCase() : '';
    if (heads && c === '0100') {   // which computers answered (reply addresses)
      const ids = [...new Set(String(resp || '').split('|').map(l => (l.replace(/\\s/g, '').toUpperCase().match(/^(7E[8-F])(?:0[1-7])?4100/) || [])[1]).filter(Boolean))].sort();
      if (ids.length) dec = 'Computers answering: ' + ids.map(x => ecuName(x) + ' (' + x + ')').join(', ');
    }
    else if (ecu) {   // another computer's replies: never engine readings; its status is noted
      const m = c === '0101' && String(resp || '').replace(/\\s/g, '').toUpperCase().match(/4101([0-9A-F]{2})/);
      if (m) { const a = parseInt(m[1], 16); dec = ecuName(ecu) + ': warning light ' + (a & 0x80 ? 'on' : 'off') + ', ' + (a & 0x7f) + ' code' + ((a & 0x7f) === 1 ? '' : 's'); }
    }
    else if (/^05A800""")
s = rep(s, "    rec.push({ t, a: cmd || '', b: resp || '', c: dec });\n  }", "    rec.push({ t, a: cmd || '', b: resp || '', c: dec, e: ecu });\n  }")
# fault codes: named after the computer they came from
s = rep(s, """      const kind = { '03': 'stored', '07': 'pending', '0A': 'permanent' }[m];
      for (const c of codes) {
        if (seenCodes.has(kind + c)) continue; seenCodes.add(kind + c);
        push({ a: r.s, b: r.s, c: kind === 'pending' ? C.yellow : C.red, title: 'Fault code ' + c + ' (' + kind + ')',""",
"""      const kind = { '03': 'stored', '07': 'pending', '0A': 'permanent' }[m], from = r.e ? ', ' + ecuName(r.e) : '';
      for (const c of codes) {
        if (seenCodes.has(kind + c + from)) continue; seenCodes.add(kind + c + from);
        push({ a: r.s, b: r.s, c: kind === 'pending' ? C.yellow : C.red, title: 'Fault code ' + c + ' (' + kind + from + ')',""")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)

# ---------- follow-ups (applied in the same release) ----------
# phone: maker readings go back to the engine's own address when it is set, not to 7DF
# analysis: maker readings sent to another computer's address (ATSH7E1 + 21/22…) are still decoded
