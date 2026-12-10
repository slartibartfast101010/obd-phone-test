import asyncio, datetime, json
from playwright.async_api import async_playwright
def hx(*b): return ' '.join('%02X' % x for x in b)
def tr(pct): return round(pct * 128 / 100 + 128)
def drive():
    rows = ['time,command,response']; t0 = datetime.datetime(2026, 12, 10, 9, 0, 0)
    for i in range(480):                     # 240 s
        t = t0 + datetime.timedelta(seconds=i * 0.5); s = i * 0.5; ts = t.isoformat(timespec='milliseconds') + 'Z'
        lean2 = 120 <= s <= 200              # bank 2 lean for 80 s
        k = i % 7
        if k == 0: rows.append(f'{ts},010C,"{hx(0x41,0x0C,(2200*4)>>8,(2200*4)&255)}"')
        if k == 1: rows.append(f'{ts},010D,"{hx(0x41,0x0D,70)}"')
        if k == 2: rows.append(f'{ts},0105,"{hx(0x41,0x05,90+40)}"')
        if k == 3: rows.append(f'{ts},0106,"{hx(0x41,0x06,tr(1.5))}"')
        if k == 4: rows.append(f'{ts},0107,"{hx(0x41,0x07,tr(2))}"')
        if k == 5: rows.append(f'{ts},0108,"{hx(0x41,0x08,tr(4 if lean2 else 1))}"')
        if k == 6: rows.append(f'{ts},0109,"{hx(0x41,0x09,tr(9 if lean2 else 2))}"')
    return '\n'.join(rows)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1500, 'height': 1000}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file:///home/claude/obd-phone-test/analysis.html'); await pg.wait_for_timeout(2000)
        out = await pg.evaluate('''(text) => { setProfile('petrol', true); openText(text, 'v6.csv'); rpSeek(160); renderTiles();
          return { alerts: RP.alerts.map(a => a.title + ' | ' + a.detail), tile: document.getElementById('tiles').innerText.replace(/\\n/g, ' ').match(/Fuel trim.{0,60}/)[0] }; }''', drive())
        await pg.screenshot(path='/home/claude/work/rev_unknown.png', clip={'x':0,'y':0,'width':1150,'height':420}); print(json.dumps(out, indent=1, ensure_ascii=False)); print('errors', errs); await b.close()
asyncio.run(main())
