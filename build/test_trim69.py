"""R69: the 'Fuel mixture off' rule. Synthetic 3-minute warm recordings: trim spikes at lift-off (no alert), lasting rich
in closed loop (alert), the same in open loop (none), long-term trim alone off (long-term alert), lasting rich with a cold
engine (none). Also: the phone reads 03 and a trim every cycle."""
import asyncio, csv, io, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h2 = lambda v: '%02X' % max(0, min(255, int(round(v))))
h4 = lambda v: '%04X' % max(0, min(65535, int(round(v))))
def rec(stft_at, ltft=0.0, cool=90, fs=2, n=180):
    rows = []; t = lambda s: '2026-12-25T01:%02d:%02d.000Z' % (s // 60, s % 60)
    rows.append([t(0), 'ATI', 'ELM327 v1.5']); rows.append([t(0), 'ATDP', 'ISO 14230-4 (KWP 5BAUD)'])
    for s in range(1, n):
        load = 100 if s % 40 < 3 else 35   # a burst of load every 40 s, then lift-off
        rows.append([t(s), '010C', '410C' + h4(2200 * 4)]); rows.append([t(s), '0104', '4104' + h2(load * 2.55)])
        rows.append([t(s), '010D', '410D' + h2(80)]); rows.append([t(s), '0134', '4134' + h4(1.0 * 32768) + '8000'])
        if s % 3 == 0: rows.append([t(s), '0106', '4106' + h2(stft_at(s) * 1.28 + 128)]); rows.append([t(s), '0107', '4107' + h2(ltft * 1.28 + 128)])
        if s % 5 == 0: rows.append([t(s), '0105', '4105' + h2(cool + 40)]); rows.append([t(s), '0103', '4103' + h2(fs) + '00'])
    f = io.StringIO(); w = csv.writer(f, quoting=csv.QUOTE_ALL); w.writerow(['time', 'command', 'response']); w.writerows(rows); return f.getvalue()
Q = '''text => { openText(text, 't.csv'); return RP.alerts.filter(a => /fuel trim|mixture/i.test(a.title)).map(a => a.title + ' | ' + a.detail); }'''
async def main():
    fails = []; errs = []
    def check(name, ok, got): print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> ' + str(got))); ok or fails.append(name)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True)
        pa = await ctx.new_page(); pa.on('pageerror', lambda e: errs.append(str(e)))
        await pa.goto('file://' + os.path.join(ROOT, 'analysis.html')); await pa.wait_for_timeout(2500)
        spike = lambda s: -20 if s % 40 in (3, 4, 5) else 1
        r = await pa.evaluate(Q, rec(spike)); check('lift-off spikes: no alert', r == [], r)
        rich = lambda s: -15 if 30 <= s < 140 else 0
        r = await pa.evaluate(Q, rec(rich)); check('rich 110 s, warm, closed loop: alert', len(r) == 1 and r[0].startswith('Fuel mixture off') and 'rich' in r[0], r)
        r = await pa.evaluate(Q, rec(rich, fs=4)); check('same in open loop: no alert', r == [], r)
        r = await pa.evaluate(Q, rec(rich, cool=50)); check('same with a cold engine: no alert', r == [], r)
        r = await pa.evaluate(Q, rec(lambda s: 0, ltft=-10)); check('long-term trim -10 % for 3 min: long-term alert', len(r) == 1 and r[0].startswith('Long-term fuel trim off'), r)
        check('no analysis page errors', not errs, errs[:3])
        # phone: 03 and the trims are in the schedule
        src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
        check('phone: 03 in the middle tier, trims one per cycle, timing/lambda under load', "'03', '23'" in src and 'TRIM[cycle % TRIM.length]' in src and 'LOADX' in src, '')
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
asyncio.run(main())
