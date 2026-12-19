"""R59: more than one computer on 11-bit CAN (Sprinter: engine 7E8, gearbox 7E9).
Phone: a stand-in adapter + car where (a) every reply comes through, (b) only the first reply comes through and the gearbox
answers first, (c) the gearbox only answers when addressed. Checks which computers are found, that the engine's own readings
are used, and that the gearbox's codes are read by its address.
Analysis: replays the real Sprinter replies (6 Dec, old adapter, two replies; 19 Dec, new adapter, one reply) and an R59
recording with the gearbox asked directly: its code must be named after the gearbox and its replies kept out of the readings."""
import asyncio, csv, io, json, os, sys
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)

def pids(*maps):
    out = set()
    for base, hexs in maps:
        b = int(hexs, 16)
        for n in range(1, 33):
            if b & (1 << (32 - n)): out.add('%02X' % (base + n))
    return sorted(out)
ENGINE = pids((0, '983BA013'), (0x20, 'B003A005'), (0x40, 'CCD00000'))
GEARBOX = pids((0, '98180001'), (0x20, '80018001'), (0x40, '40800000'))

FAKE = r'''
window.FakeCan = class {
  constructor(mode, first) { this.mode = mode; this.first = first; this.c = { h: false, sh: '7DF', at: 1, st: '32', cra: '' }; this.label = 'fake CAN'; this.onData = null; this.sent = []; }
  async write(raw) {
    const cmd = raw.trim().toUpperCase(), c = this.c; this.sent.push(cmd); if (!cmd) return;
    const E = { '0100': '4100983BA013', '0120': '4120B003A005', '0140': '4140CCD00000', '0101': '4101010EC840', '010C': '410C0BE0', '010D': '410D00', '03': '43012BAC', '07': '4700', '0A': '4A00' };
    const G = { '0100': '410098180001', '0120': '412080018001', '0140': '414040800000', '0101': '410100040000', '010C': '410C0BE0', '010D': '410D00', '03': '43010730', '07': '4700', '0A': '4A00' };
    let out;
    if (cmd === 'ATZ' || cmd === 'ATI') { out = 'ELM327 v1.5'; Object.assign(c, { h: false, sh: '7DF', at: 1, st: '32', cra: '' }); }
    else if (cmd === 'ATDPN') out = '6';
    else if (cmd === 'ATDP') out = 'ISO 15765-4 (CAN 11/500)';
    else if (cmd.startsWith('ATSH')) { if (this.mode !== 'ignoresh') c.sh = cmd.slice(4); out = 'OK'; }   // 'ignoresh': like the 19 Dec adapter, says OK and ignores it
    else if (cmd.startsWith('ATCRA')) { c.cra = cmd.slice(5); out = 'OK'; }
    else if (cmd === 'ATH1') { c.h = true; out = 'OK'; } else if (cmd === 'ATH0') { c.h = false; out = 'OK'; }
    else if (cmd.startsWith('ATAT')) { c.at = +cmd.slice(4); out = 'OK'; } else if (cmd.startsWith('ATST')) { c.st = cmd.slice(4); out = 'OK'; }
    else if (cmd === 'ATRV') out = '13.9V';
    else if (cmd.startsWith('AT')) out = 'OK';
    else {
      let q = cmd, one = false; if (/^01[0-9A-F]{2}[1-9]$/.test(q)) { q = q.slice(0, 4); one = true; }
      let who = c.sh === '7E0' ? ['7E8'] : c.sh === '7E1' ? ['7E9'] : (this.first === 'gearbox' ? ['7E9', '7E8'] : ['7E8', '7E9']);
      if (c.sh === '7DF' && this.mode === 'addressed') who = who.filter(x => x === '7E8');   // the gearbox answers only when asked directly
      const lines = who.map(rx => [rx, (rx === '7E8' ? E : G)[q]]).filter(x => x[1] && (!c.cra || x[0] === c.cra));   // the reply filter comes first
      let use = lines; if (one || (c.sh === '7DF' && (this.mode === 'first' || this.mode === 'ignoresh'))) use = lines.slice(0, 1);
      out = use.length ? use.map(([rx, d]) => (c.h ? rx + (d.length / 2).toString(16).toUpperCase().padStart(2, '0') : '') + d).join('\r') : 'NO DATA';
    }
    setTimeout(() => this.onData && this.onData(out + '\r\r>'), 5);
  }
};
'''

def csv_of(rows):
    f = io.StringIO(); w = csv.writer(f, quoting=csv.QUOTE_ALL); w.writerow(['time', 'command', 'response']); w.writerows(rows); return f.getvalue()

def r59_rows():
    t = lambda s: '2026-12-20T01:00:%06.3fZ' % s
    rows = [[t(0), 'ATI', 'ELM327 v1.5'], [t(0.1), 'ATDPN', '6'], [t(0.2), '0100', '4100983BA013'], [t(0.3), 'ATH1', 'OK'],
            [t(0.4), '0100', '7E8064100983BA013'], [t(0.5), 'ATAT0', 'OK'], [t(0.6), 'ATSTFF', 'OK'], [t(1.6), '0100', '7E8064100983BA013 | 7E906410098180001'],
            [t(1.7), 'ATST32', 'OK'], [t(1.8), 'ATAT1', 'OK'], [t(1.9), 'ATH0', 'OK'], [t(2.0), 'ATSH7E0', 'OK'], [t(2.1), '0100', '4100983BA013'],
            [t(2.2), '0101', '4101010EC840'], [t(2.3), '03', '43012BAC'], [t(2.4), '07', '4700'],
            [t(2.5), 'ATSH7E1', 'OK'], [t(2.6), '0101', '410181040000'], [t(2.7), '03', '43010730'], [t(2.8), '07', '4700'], [t(2.9), '010C', '410C3FFF'], [t(3.0), 'ATSH7E0', 'OK']]
    for i in range(30): rows.append([t(3.1 + i * 0.5), '010C1', '410C0BE0']); rows.append([t(3.3 + i * 0.5), '010D1', '410D00'])
    return rows

async def main():
    fails = []
    def check(name, ok, info=''):
        print(('PASS ' if ok else 'FAIL ') + name + (' · ' + str(info) if info else '')); ok or fails.append(name)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); errs = []
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append('phone pageerror ' + str(e)))
        await pg.goto('file://' + os.path.join(ROOT, 'index.html')); await pg.wait_for_timeout(1500)
        await pg.add_script_tag(content=FAKE)
        for mode, first in (('both', 'engine'), ('both', 'gearbox'), ('first', 'gearbox'), ('first', 'engine'), ('addressed', 'engine'), ('ignoresh', 'engine'), ('ignoresh', 'gearbox')):
            r = await pg.evaluate('''async ([mode, first]) => { const t = new FakeCan(mode, first), e = new Elm(t, () => {}); await e.init(() => {});
              const before = { ecus: e.ecus, hdr: e.hdr, supported: [...e.supported].sort() };
              if (e.hdr !== '7E0') await e.engineOnly();   // what the phone does once the car is known to have a second computer
              const o = await e.readOther('7E9');
              return { before, after: [...e.supported].sort(), hdr: e.hdr, o, how: e.how, filter: e.filter, last: t.sent.filter(c => c.startsWith('ATSH')).slice(-1)[0], lastcra: t.sent.filter(c => c.startsWith('ATCRA')).slice(-1)[0] }; }''', [mode, first])
            tag = mode + '/' + first + ' first'
            want_ecus = ['7E8', '7E9']   # R61: a first-reply-only adapter or a gearbox that answers only when asked: found by asking 7E1 directly
            check(tag + ': computers found ' + ','.join(want_ecus), r['before']['ecus'] == want_ecus, r['before']['ecus'])
            check(tag + ': only the engine asked straight away, its readings only', (r['before']['hdr'] == '7E0' or mode == 'ignoresh') and r['before']['supported'] == ENGINE, len(r['before']['supported']))
            check(tag + ': after asking only the engine, the readings are the engine\'s', r['after'] == ENGINE and (r['hdr'] == '7E0' or r['filter'] == '7E8'), len(r['after']))
            check(tag + ': gearbox read by its address: P0730 stored, light off', r['o'].get('stored') == ['P0730'] and r['o'].get('mil') is False and r['o'].get('pending') == [], r['o'])
            if mode == 'ignoresh': check(tag + ': gearbox reached with the reply filter, engine filter kept afterwards', r['how'].get('7E9') == 'cra' and r['filter'] == '7E8' and r['lastcra'] == 'ATCRA7E8', [r['how'], r['filter'], r['lastcra']])
            else: check(tag + ': back to the engine afterwards', r['last'] == 'ATSH7E0', r['last'])
        # ---- analysis ----
        pa = await b.new_page(); pa.on('pageerror', lambda e: errs.append('analysis pageerror ' + str(e)))
        await pa.route('**/*supabase.co/**', lambda r: r.abort())
        await pa.goto('file://' + os.path.join(ROOT, 'analysis.html')); await pa.wait_for_timeout(2500)
        q = '''text => { openText(text, 't.csv'); return { faults: RP.alerts.map(a => a.title).filter(t => t.startsWith('Fault code')), rpmMax: Math.max(...RP.ev.filter(e => e.k === 'rpm').map(e => e.v)), notes: RP.rec.map(r => r.c).filter(c => /Computers|gearbox/.test(c)) }; }'''
        for f, want in (('sprinter_2026-12-06_old_adapter.json', ['Fault code P2BAC (stored)']), ('sprinter_2026-12-19_new_adapter.json', ['Fault code P2BAC (stored)'])):
            r = await pa.evaluate(q, csv_of(json.load(open(os.path.join(HERE, 'fixtures', f)))))
            check('analysis ' + f + ': engine code P2BAC, no gearbox label', r['faults'] == want, r['faults'])
        r = await pa.evaluate(q, csv_of(r59_rows()))
        check('analysis R59 recording: gearbox code named', sorted(r['faults']) == ['Fault code P0730 (stored, gearbox)', 'Fault code P2BAC (stored)'], r['faults'])
        check('analysis R59 recording: the gearbox\'s 010C (16383 rpm) is not an engine reading', r['rpmMax'] < 1000, r['rpmMax'])
        check('analysis R59 recording: computers and gearbox status noted', any('engine (7E8), gearbox (7E9)' in n for n in r['notes']) and any('gearbox: warning light on, 1 code' in n for n in r['notes']), r['notes'])
        rows = r59_rows()
        rows = [[a, ('ATCRA7E9' if c == 'ATSH7E1' else 'ATCRA7E8' if (c == 'ATSH7E0' and i > 15) else c), x] for i, (a, c, x) in enumerate(rows)]
        r = await pa.evaluate(q, csv_of(rows))
        check('analysis R64 recording (reply filter): gearbox code named, gearbox reply kept out of rpm', sorted(r['faults']) == ['Fault code P0730 (stored, gearbox)', 'Fault code P2BAC (stored)'] and r['rpmMax'] < 1000, [r['faults'], r['rpmMax']])
        check('no page errors', not errs, errs[:5])
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
asyncio.run(main())
