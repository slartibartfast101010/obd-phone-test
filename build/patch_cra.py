"""R64: the new adapter accepts ATSH ("OK") but ignores it: on 19 Dec, ATSH7E1 + 0100 was still answered by the engine (7E8).
So a computer is now reached the way that works on the adapter in hand, checked with reply headers: by its own address (ATSH)
if the reply really comes from it, else by asking all computers with a reply filter for it (ATCRA), which lets a
first-reply-only adapter pass on that computer's reply. The engine-only mode uses the same choice (ATSH7E0 or ATCRA7E8).
The analysis app follows ATCRA in the recording as well as ATSH."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:80], s.count(a)); return s.replace(a, b)
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "    let id = null; this.hdr = '7DF'; this.ecus = [];", "    let id = null; this.hdr = '7DF'; this.ecus = []; this.how = {}; this.filter = '';")
# findEcus: probe missing computers with reach()
s = rep(s, """      // some adapters pass on only the first reply however long they wait: ask the engine's and the gearbox's usual addresses directly
      for (const [tx, rx] of [['7E0', '7E8'], ['7E1', '7E9']]) {
        if (ids.includes(rx)) continue;
        try { await this.send('ATSH' + tx); ids = ids.concat(parse(Elm.hex(await this.send('0100', 2000)))); } catch {}
        finally { try { await this.send('ATSH7DF'); } catch {} }
      }""", """      for (const rx of ids) this.how[rx] = this.how[rx] || 'all';
    } catch {} finally { try { await this.send('ATH0'); } catch {} }
    // some adapters pass on only the first reply however long they wait: reach the engine's and gearbox's usual addresses directly
    for (const rx of ['7E8', '7E9']) {
      if (ids.includes(rx)) continue;
      const how = await this.reach(rx); if (how) { ids.push(rx); this.how[rx] = how; }
    }
    try {""")
s = rep(s, """  /* Ask the engine by its own address from now on, so another computer's reply can't stand in for it; re-read its readings */
  async engineOnly() {
    if (this.hdr === '7E0') return;
    await this.send('ATSH7E0'); this.hdr = '7E0';""", """  /* R64: how a computer can be reached on this adapter, checked by the reply's address: 'sh' = by its own address (ATSH);
     'cra' = asking all computers with a reply filter for it (ATCRA; for adapters that accept ATSH but ignore it); null = not at all */
  async reach(rx) {
    const tx = (parseInt(rx, 16) - 8).toString(16).toUpperCase(), from = lines => lines.some(l => l.startsWith(rx));
    let how = null;
    try {
      await this.send('ATH1');
      await this.send('ATSH' + tx);
      if (from(Elm.hex(await this.send('0100', 2000)))) how = 'sh';
      else { await this.send('ATSH7DF'); await this.send('ATCRA' + rx); if (from(Elm.hex(await this.send('0100', 2000)))) how = 'cra'; }
    } catch {} finally { for (const c of ['ATCRA' + (this.filter || ''), 'ATSH' + (this.hdr || '7DF'), 'ATH0']) { try { await this.send(c); } catch {} } }
    this.log('  ' + ecuName(rx) + ' (' + rx + '): ' + (how === 'sh' ? 'answers at its own address' : how === 'cra' ? 'reached with a reply filter (this adapter ignores addresses)' : 'no answer'));
    return how;
  }
  /* Ask only the engine from now on, so another computer's reply can't stand in for it; re-read its readings */
  async engineOnly() {
    if (this.hdr === '7E0' || this.filter === '7E8') return;
    const how = this.how['7E8'] === 'sh' || this.how['7E8'] === 'cra' ? this.how['7E8'] : await this.reach('7E8');
    if (how === 'cra') { await this.send('ATCRA7E8'); this.filter = '7E8'; }
    else if (how === 'sh') { await this.send('ATSH7E0'); this.hdr = '7E0'; }
    else return;
    this.how['7E8'] = how;""")
s = rep(s, """  async readOther(rx) {
    const tx = (parseInt(rx, 16) - 8).toString(16).toUpperCase(), out = { rx };
    try {
      await this.send('ATSH' + tx);""", """  async readOther(rx) {
    const tx = (parseInt(rx, 16) - 8).toString(16).toUpperCase(), out = { rx };
    if (this.how[rx] !== 'sh' && this.how[rx] !== 'cra') this.how[rx] = await this.reach(rx);
    if (!this.how[rx]) return out;
    try {
      if (this.how[rx] === 'cra') { await this.send('ATSH7DF'); await this.send('ATCRA' + rx); } else await this.send('ATSH' + tx);""")
s = rep(s, """    } finally { try { await this.send('ATSH' + (this.hdr || '7DF')); } catch {} }
    return out;""", """    } finally { for (const c of ['ATCRA' + (this.filter || ''), 'ATSH' + (this.hdr || '7DF')]) { try { await this.send(c); } catch {} } }
    return out;""")
# maker readings: restore the engine filter too
s = rep(s, "  } finally { if (hdr) { try { await elm.send('ATSH' + (elm.hdr || '7DF'), 1500); } catch {} } }",
           "  } finally { if (hdr) { try { await elm.send('ATSH' + (elm.hdr || '7DF'), 1500); if (elm.filter) await elm.send('ATCRA' + elm.filter, 1500); } catch {} } }")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)

p = 'analysis.html'; s = open(p, encoding='utf-8').read()
s = rep(s, """  let hdr = '', heads = false;   // R59: which computer the requests go to (ATSH), and whether replies carry their address (ATH1)
  const other = () => /^7E[1-7]$/.test(hdr);   // a computer other than the engine, asked directly""",
"""  let hdr = '', heads = false, cra = '';   // R59: which computer the requests go to (ATSH), and whether replies carry their address (ATH1); R64: reply filter (ATCRA)
  const other = () => /^7E[1-7]$/.test(hdr) || /^7E[9A-F]$/.test(cra);   // a computer other than the engine""")
s = rep(s, """    if (c === 'ATZ' || c === 'ATD' || c === 'ATWS') { hdr = ''; heads = false; }
    else if (c.startsWith('ATSH')) hdr = c.slice(4);""", """    if (c === 'ATZ' || c === 'ATD' || c === 'ATWS') { hdr = ''; heads = false; cra = ''; }
    else if (c.startsWith('ATSH')) hdr = c.slice(4);
    else if (c.startsWith('ATCRA')) cra = c.slice(5);""")
s = rep(s, "    const ecu = other() ? (parseInt(hdr, 16) + 8).toString(16).toUpperCase() : '';",
           "    const ecu = /^7E[9A-F]$/.test(cra) ? cra : /^7E[1-7]$/.test(hdr) ? (parseInt(hdr, 16) + 8).toString(16).toUpperCase() : '';")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
# Applied in the same release: when a computer asked at its own address is answered by another one, the adapter is marked as
# ignoring ATSH (shBroken) and every computer, the engine too, is then reached with the reply filter.
