import asyncio, json, os
from playwright.async_api import async_playwright
from test_params import CARS
HERE = os.path.dirname(os.path.abspath(__file__))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text[:200]))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file://' + os.path.join(os.path.dirname(HERE), 'analysis.html')); await pg.wait_for_timeout(2000)
        await pg.add_script_tag(path=os.path.join(HERE, 'fake_sb.js'))
        KB = json.load(open(os.path.join(HERE, 'alert_rules.json')))
        out = await pg.evaluate('''async ([cars, kb]) => {
          const calls = [];
          fakeSB({ cars, alert_rules: kb, car_params: [], fleet_members: [], drives: [] }, async (n, o) => { calls.push(o.body.car_id.slice(0, 4)); return { data: { skipped: 'test' }, error: null }; });
          USER = { id: 'u', email: 'a@b' }; await startDesk(); await new Promise(r => setTimeout(r, 2500));
          return { lookups: calls, params: Object.keys(PARAMS).length, review: document.getElementById('carReview').innerText.slice(0, 300) };
        }''', [CARS, KB])
        print(json.dumps(out, ensure_ascii=False)); print('errors', errs); await b.close()
asyncio.run(main())
