import asyncio, json
from playwright.async_api import async_playwright
from test_analysis import drive, SPEC
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file:///home/claude/obd-phone-test/index.html'); await pg.wait_for_timeout(1500)
        out = await pg.evaluate('''async () => {
          const r = {};
          r.cases = [[8, ['0D','46','51']], [20, ['0C','0D','5B']], [1, ['0C','0D','10']], [null, ['0D','46','A6']], [null, ['0C','0D','9A']]].map(([f, pids]) => powertrainOf(f, new Set(pids), false).power);
          // identity on a fake electric car: answers fuel type 08
          S.supported = new Set(['0D', '46', '51']);
          const elm = { isCan: true, protocol: 'ISO 15765-4 (CAN 11/500)', send: async c => c === '0151' ? ['41 51 08'] : c === '0902' ? ['NO DATA'] : ['NO DATA'] };
          r.id = await readCarIdentity(elm);
          // the car answered nothing: the banner offers the electric branch
          S.lastInitErr = 'x'; showMsg('<b>Opened the port, but setup didn’t finish.</b> The adapter is working but the car isn’t answering (NO DATA).' + '<br><b>Is this an electric car?</b> <button id="evYes" class="sm">Yes, it’s electric</button>', 'err');
          document.getElementById('evYes').click(); await new Promise(r => setTimeout(r, 200));
          r.banner = document.getElementById('msgBanner').innerText;
          return r;
        }''')
        print(json.dumps(out, indent=1, ensure_ascii=False))
        # analysis: an electric car with an engine-style drive: engine rules are off, banner shows
        pg2 = await (await b.new_context()).new_page()
        pg2.on('pageerror', lambda e: errs.append('analysis: ' + str(e)))
        await pg2.route('**/*supabase.co/**', lambda r: r.abort())
        await pg2.goto('file:///home/claude/obd-phone-test/analysis.html'); await pg2.wait_for_timeout(2000)
        out2 = await pg2.evaluate('''(text) => {
          USER = { id: 'u', email: 'a@b' }; STORE = { kind: 'server', drives: async () => [], cars: async () => CARS };
          CAR = { id: 'e1', name: 'BYD Atto 3', profile: 'petrol', details: { fingerprint: { power: 'electric' } } }; CARS = [CAR];
          openText(text, 't.csv');
          PROFILES['car:x'] = profileFromSpec(SPEC_); setProfile('car:x', true); openText(text, 't.csv');
          const all = _findAlertsAll().map(a => a.title), kept = findAlerts().map(a => a.title);
          renderSpec(); renderReview();
          return { all: [...new Set(all)], kept: [...new Set(kept)], spec: document.getElementById('carSpec').innerText.slice(0, 220), review: document.getElementById('carReview').innerText };
        }'''.replace('SPEC_', json.dumps(SPEC)), drive())
        print(json.dumps(out2, indent=1, ensure_ascii=False)); print('errors', errs)
        await b.close()
asyncio.run(main())
