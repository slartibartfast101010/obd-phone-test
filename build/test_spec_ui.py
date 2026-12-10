import asyncio, json
from playwright.async_api import async_playwright
from test_analysis import SPEC
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1500, 'height': 1000}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file:///home/claude/obd-phone-test/analysis.html'); await pg.wait_for_timeout(2000)
        out = await pg.evaluate('''async (spec) => {
          const saved = [];
          USER = { id: 'u1', email: 'andreas@test' };
          const fake = { kind: 'server', cars: async () => CARS, drives: async () => [], saveCar: async c => c };
          STORE = fake;
          // a minimal stand-in for the server: cars table select/update, and the lookup function
          const rows = { c1: { id: 'c1', name: 'Tester car', profile: 'car:c1', details: { engine: spec, maker_tested: { oil_temp: { ok: true }, gearbox_temp: { ok: false } } } },
                         c2: { id: 'c2', name: 'New car · 10 Dec', profile: 'petrol', details: { fingerprint: { protocol: 'CAN' } } },
                         c3: { id: 'c3', name: 'Checked car', profile: 'car:c3', details: { engine: { ...spec, confidence: 'high', needs: [], review_note: null, reviewed: { by: 'x', at: '2026-12-10T00:00:00Z' } } } } };
          SB.from = () => { const q = { _id: null, _upd: null,
            select() { return q; }, eq(k, v) { q._id = v; return q; }, order() { return q; },
            update(u) { q._upd = u; return q; },
            single() { if (q._upd) { Object.assign(rows[q._id], q._upd); saved.push(JSON.parse(JSON.stringify(q._upd))); } return Promise.resolve({ data: rows[q._id], error: null }); },
            then(res) { if (q._upd) { Object.assign(rows[q._id], q._upd); saved.push(JSON.parse(JSON.stringify(q._upd))); return Promise.resolve({ data: null, error: null }).then(res); } return Promise.resolve({ data: Object.values(rows), error: null }).then(res); } }; return q; };
          window.__saved = saved;
          Object.defineProperty(SB, 'functions', { configurable: true, value: { invoke: async (n, o) => { saved.push({ invoke: o.body }); rows[o.body.car_id].details = { ...rows[o.body.car_id].details, engine: { ...spec, name: 'Looked up' } }; return { data: { engine: spec }, error: null }; } } });
          CARS = await Promise.all(Object.values(rows).map(r => carFromRow(r)));
          await useCar('c1');
          const r1 = { review: document.getElementById('carReview').innerText, spec: document.getElementById('carSpec').innerText };
          return { r1, saved };
        }''', SPEC)
        print(json.dumps(out, indent=1, ensure_ascii=False)[:2500])
        await pg.screenshot(path='/home/claude/work/spec_ui.png', clip={'x': 1120, 'y': 0, 'width': 380, 'height': 1000})
        # edit and save
        await pg.click('#specEditBtn'); await pg.wait_for_timeout(300)
        await pg.fill('#se_redline_rpm', '6800'); await pg.click('#specSave'); await pg.wait_for_timeout(800)
        out2 = await pg.evaluate("({ redline: P.redline, spec: document.getElementById('carSpec').innerText.slice(0, 200), review: document.getElementById('carReview').innerText })")
        print(json.dumps(out2, indent=1, ensure_ascii=False))
        await pg.screenshot(path='/home/claude/work/spec_ui2.png', clip={'x': 1120, 'y': 0, 'width': 380, 'height': 1000})
        # spec queue looks up the new car
        print(await pg.evaluate("JSON.stringify({busy: SPEC.busy, tried: [...SPEC.tried], saved: window.__saved.map(x => Object.keys(x))})")); print(await pg.evaluate("specQueue().then(() => document.getElementById('deskMsg').textContent + ' | ' + JSON.stringify(window.__saved.filter(x => x.invoke)), e => 'ERR ' + e.message + e.stack)"))
        print(await pg.evaluate("CARS.map(c => c.name + ': ' + ((c.details.engine||{}).name || '-') + ' / ' + reviewReasons(c).join(', '))"))
        print('errors', errs)
        await b.close()
asyncio.run(main())
