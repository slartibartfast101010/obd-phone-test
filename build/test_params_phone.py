import asyncio, json, os
from playwright.async_api import async_playwright
from test_params import CARS
HERE = os.path.dirname(os.path.abspath(__file__))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file://' + os.path.join(os.path.dirname(HERE), 'index.html')); await pg.wait_for_timeout(1500)
        await pg.add_script_tag(path=os.path.join(HERE, 'fake_sb.js'))
        KB = json.load(open(os.path.join(HERE, 'alert_rules.json')))
        out = await pg.evaluate('''async ([cars, kb]) => {
          const T = fakeSB({ cars, alert_rules: kb, car_params: [], fleet_members: [] });
          USER = { id: 'u', email: 'a@b' }; REC.extra = { carId: cars[2].id };
          await loadCars(); await paramsFor(cars[2].id);
          const p = T.car_params.find(x => x.car_id === cars[2].id);
          return { made: !!p, profile: P.name, redline: P.redline, rules_on: p && Object.values(p.rules).filter(r => r.on).length, dpf: p && p.rules.dpf_regen.on };
        }''', [CARS, KB])
        print(json.dumps(out)); print('errors', errs); await b.close()
asyncio.run(main())
