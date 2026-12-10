import asyncio, json
from playwright.async_api import async_playwright
ROWS = [
 {"id":"47445273-34a0-4afa-abd5-a8a4964578cf","name":"Audi A4 Cabriolet 2008","profile":"a4bfb","vin":"WAUZZZ8H18K012652","photo_path":None,"details":{"needsSetup":False,"fingerprint":{"pids":"01 03","calid":"8E0909518AQ 0020","diesel":False,"protocol":"ISO 14230-4 (KWP 5BAUD)"}},"fleets":{"name":"Twofarms"},"fleet_id":"f1","make":"Audi","model":"A4","model_year":2008},
 {"id":"dbd2bcb2-ba11-4fac-9a73-5c00ed93b01a","name":"Nissan Navara D40","profile":"car:dbd2bcb2-ba11-4fac-9a73-5c00ed93b01a","vin":"MNTVCUD40A0602033","photo_path":None,"details":{"engine":{"fuel":"diesel","name":"Nissan Navara","redline_rpm":4800,"torque_rpm_low":1600,"torque_rpm_high":2800,"confidence":"medium"},"fingerprint":{"pids":"01","protocol":"KWP"}},"fleets":{"name":"Twofarms"},"fleet_id":"f1"},
 {"id":"cc921fe0-b6f8-49fc-9a95-e9cbb8dbd96c","name":"New car · 5 Dec","profile":"petrol","vin":None,"photo_path":None,"details":{"needsSetup":False},"fleets":None,"fleet_id":None},
 {"id":"c9c98023-38a5-4015-becd-2d95fc59b03d","name":"Toyota Land Cruiser 200 2018","profile":"diesel","vin":"JTMHV05J204251665","photo_path":None,"details":{"fuel":"diesel","engine_code":"1VD-FTV","fingerprint":{"pids":"01 04","calid":"360U8200","diesel":True,"protocol":"ISO 15765-4 (CAN 11/500)"}},"fleets":{"name":"Twofarms"},"fleet_id":"f1"},
]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1500, 'height': 1000}); errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror ' + str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console ' + m.text))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file:///home/claude/obd-phone-test/analysis.html'); await pg.wait_for_timeout(2000)
        out = await pg.evaluate('''async (rows) => {
          const calls = [];
          const q = (tbl) => { const o = { _t: tbl, select() { return o; }, eq(k, v) { o._id = v; return o; }, order() { return o; }, in() { return o; }, gte() { return o; }, limit() { return o; }, is() { return o; }, neq() { return o; },
            single() { return Promise.resolve({ data: rows.find(r => r.id === o._id) || null, error: null }); }, maybeSingle() { return o.single(); },
            update(u) { calls.push(['update', tbl]); return { eq: () => Promise.resolve({ error: null }) }; },
            then(res, rej) { return Promise.resolve({ data: tbl === 'cars' ? rows : [], error: null }).then(res, rej); } }; return o; };
          SB.from = q;
          Object.defineProperty(SB, 'functions', { configurable: true, value: { invoke: async (n, o) => { calls.push(['invoke', o.body.car_id]); return { data: { skipped: 'test' }, error: null }; } } });
          USER = { id: 'u', email: 'a@b' };
          await startDesk();
          await new Promise(r => setTimeout(r, 1500));
          return { calls, busy: SPEC.busy, tried: [...SPEC.tried], car: CAR && CAR.name, msg: document.getElementById('deskMsg').textContent };
        }''', ROWS)
        print(json.dumps(out, indent=1, ensure_ascii=False)); print('errors', errs[:8]); await b.close()
asyncio.run(main())
