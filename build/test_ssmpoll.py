"""R68: Subaru-mode reading loop. Stand-in ECU: (a) answers A8 reads directly; (b) answers an A8 read only straight
after a wake-up. Checks readings arrive (rpm, coolant), no A0 block read is ever sent, and (b) switches to wake-ups."""
import asyncio, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = r'''async (mode) => {
  const sent = []; let woke = false;
  const pkt = data => { const b = [0x80, 0xF0, 0x10, data.length, ...data]; b.push(b.reduce((s, x) => s + x, 0) & 255); return b.map(x => x.toString(16).padStart(2, '0').toUpperCase()).join(''); };
  const mem = { 0x0E: 0x0B, 0x0F: 0xB8, 0x08: 0x78, 0x10: 0, 0x07: 50, 0x15: 20, 0x12: 60 };
  const e = Object.create(Elm.prototype); e.t = {}; e.log = () => {}; e.ssm = true;
  e.send = async (c) => { sent.push(c); await new Promise(r => setTimeout(r, 2));
    if (c.startsWith('05A800')) { const a = parseInt(c.slice(6), 16); if (mode === 'direct' || woke) { woke = false; return [pkt([0xE8, mem[a]])]; } throw new Error('No response to ' + c); }
    if (c === '0100') { woke = true; return ['']; }
    return ['OK']; };
  const vals = {}; const sv = window.setValue; setValue = (k, v) => { vals[k] = v; };
  S.elm = e; S.running = true; S.errStreak = 0;
  let err = null; const p = ssmPollLoop().catch(x => { err = String(x.stack || x).slice(0, 300); });
  const t0 = performance.now(); while (performance.now() - t0 < 1500 && !(vals.coolant && vals.rpm && sent.length > 30)) await new Promise(r => setTimeout(r, 5)); S.running = false; await p; setValue = sv;
  return { err, rpm: vals.rpm, coolant: vals.coolant, a0: sent.some(c => c.startsWith('06A0')), reads: sent.filter(c => c.startsWith('05A8')).length, wakes: sent.filter(c => c === '0100').length };
}'''
async def main():
    fails = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page()
        await pg.goto('file://' + os.path.join(ROOT, 'index.html')); await pg.wait_for_timeout(1200)
        await pg.evaluate("() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, Math.min(ms || 0, 5), ...a); }")
        for mode in ['direct', 'wake']:
            r = await pg.evaluate(JS, mode); print(mode, r)
            if r['rpm'] != 750 or r['coolant'] != 80: fails.append(mode + ' readings')
            if r['a0']: fails.append(mode + ' sent a block read')
            if mode == 'direct' and r['wakes']: fails.append('direct woke')
            if mode == 'wake' and not r['wakes']: fails.append('wake never woke')
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
asyncio.run(main())
