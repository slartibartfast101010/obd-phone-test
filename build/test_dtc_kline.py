"""R54: fault codes on a K-line car whose adapter first answers ATDPN with A6 (CAN, still searching) and then A5 (KWP).
Raw replies are the real ones from the 2006 Impreza, drive 38635ec5, 13 Dec 2026. Must give the 9 stored and 3 pending
codes and never P0201 / P2801. Also checks a CAN car's replies (count byte) still decode."""
import asyncio, sys
from playwright.async_api import async_playwright

KWP = '\n'.join(['time,command,response',
  '2026-12-13T00:28:56.744Z,ATDPN,A6',
  '2026-12-13T00:28:57.926Z,ATDP,"AUTO, ISO 14230-4 (KWP FAST)"',
  '2026-12-13T00:28:58.004Z,ATDPN,A5',
  '2026-12-13T00:28:58.844Z,0101,41018907E9A9',
  '2026-12-13T00:29:00.891Z,03,43032801020113 | 43003706072101 | 43063824442433',
  '2026-12-13T00:29:01.153Z,07,47010201132433',
  '2026-12-13T00:29:01.416Z,0A,7F0A11'] +
  [f'2026-12-13T00:29:{10 + i:02d}.000Z,010C,410C0E10' for i in range(20)])
CAN = '\n'.join(['time,command,response',
  '2026-12-13T00:28:56.000Z,ATDPN,A6',
  '2026-12-13T00:29:00.000Z,03,4302030001A3',
  '2026-12-13T00:29:01.000Z,07,4700'] +
  [f'2026-12-13T00:29:{10 + i:02d}.000Z,010C,410C0E10' for i in range(20)])
WANT_KWP = {'stored': ['P0328', 'P0102', 'P0113', 'P0037', 'P0607', 'P2101', 'P0638', 'P2444', 'P2433'],
            'pending': ['P0102', 'P0113', 'P2433']}
WANT_CAN = {'stored': ['P0300', 'P01A3'], 'pending': []}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1500, 'height': 1000})
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file:///home/claude/obd-phone-test/analysis.html')
        await pg.wait_for_timeout(2500)
        bad = []
        for name, text, want in (('KWP', KWP, WANT_KWP), ('CAN', CAN, WANT_CAN)):
            titles = await pg.evaluate('''text => { openText(text, 't.csv'); return RP.alerts.map(a => a.title).filter(t => t.startsWith('Fault code')); }''', text)
            got = {k: [t.split()[2] for t in titles if '(' + k + ')' in t] for k in ('stored', 'pending')}
            print(name, got)
            if got != want: bad.append(name)
        print('errors', errs[:10])
        await b.close()
        if bad or errs: print('FAIL', bad); sys.exit(1)
        print('OK')
if __name__ == '__main__': asyncio.run(main())
