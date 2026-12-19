"""R66: Subaru mode. A stand-in send() where nothing answers standard OBD and the Subaru answers 01BF only when asked twice
in a row (as on 5 Dec, old adapter). Checks: SSM connects; reply timeout is ATSTFF; with a Subaru-mode car on the account
SSM runs before the Toyota probe; without one the Toyota probe still comes first; a silent car gives up after 6 tries."""
import asyncio, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = r'''async ([mode, ssmCar]) => {
  const sent = [], order = []; let last = '';
  const e = new Elm({ label: 'stand-in', write() {} }); e.log = m => sent.push('#' + m);
  e.send = async (c) => { sent.push(c); const prev = last; last = c;
    if (c === '01BF') { if (mode === 'twice' && prev === '01BF') return ['80F01029FFA110083D5410300573E4AA000008000000000070CE64F8BA000000E00000000000DC000010800000E0']; throw new Error('No response to 01BF'); }
    if (/^01|^09|^03/.test(c)) throw new Error('No response to 0100');
    if (c === 'ATI' || c === 'ATZ') return ['ELM327 v1.5'];
    if (c === 'ATDPN') return ['0'];
    return ['OK']; };
  e.toyotaProbe = async () => { order.push('toyota'); };
  const s0 = Elm.prototype.ssmInit; e.ssmInit = async function (s) { order.push('ssm'); return s0.call(this, s); };
  SRV_CARS = ssmCar ? [{ details: { fingerprint: { protocol: 'Subaru SSM (ISO 9141 4800)' } } }] : [];
  try { localStorage.setItem('lastMode', 'obd'); localStorage.removeItem('ssmUsed'); } catch {}
  let r = 'ok'; try { await e.init(() => {}); } catch (x) { r = x.message.slice(0, 120); }
  return { r, order: order.join(','), ssm: !!e.ssm, rom: e.ssmRom || null, asks: sent.filter(x => x === '01BF').length,
           st7d: sent.includes('ATST7D'), stff: sent.includes('ATSTFF') };
}'''
async def main():
    fails = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page()
        await pg.goto('file://' + os.path.join(ROOT, 'index.html')); await pg.wait_for_timeout(1200)
        await pg.evaluate("() => { window.setTimeout0 = window.setTimeout; window.setTimeout = (f, ms, ...a) => window.setTimeout0(f, Math.min(ms || 0, 5), ...a); }")
        run = lambda m, c: pg.evaluate(JS, [m, c])
        a = await run('twice', True); print('SSM car, answers on 2nd ask:', a)
        if not (a['ssm'] and a['rom'] == '3D54103005' and a['order'].startswith('ssm') and 'toyota' not in a['order']): fails.append('ssm-first connect')
        if a['st7d'] or not a['stff']: fails.append('timeout ATSTFF')
        c = await run('twice', False); print('no SSM car:', c)
        if not (c['ssm'] and c['order'] == 'toyota,ssm'): fails.append('toyota first without an SSM car')
        d = await run('silent', True); print('silent Subaru:', d)
        if d['ssm'] or d['asks'] != 12 or 'toyota' not in d['order']: fails.append('silent: 6 tries x 2 asks, then Toyota probe')
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
asyncio.run(main())
