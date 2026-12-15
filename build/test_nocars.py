"""R56: no made-up default car. A new user with no cars sees "No cars registered yet" (phone and analysis), nothing is inserted,
"Add your first car" opens set-up, saving it shows the car; a user who only shares fleet cars sees no empty state."""
import asyncio, json, os
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FLEET_CAR = {'id': '55555555-5555-5555-5555-555555555555', 'name': 'Fleet Sprinter', 'profile': 'diesel', 'details': {'fuel': 'diesel'}, 'fleets': {'name': 'Twofarms'}, 'fleet_id': 'f', 'owner': 'someone-else'}
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name + (' · ' + str(info) if info else '')); ok or fails.append(name)

async def page(b, file, errs):
    ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(file + ' pageerror ' + str(e)))
    pg.on('console', lambda m: m.type == 'error' and errs.append(file + ' console ' + m.text[:200]))
    pg.on('dialog', lambda d: asyncio.ensure_future(d.dismiss()))
    await pg.route('**/*supabase.co/**', lambda r: r.abort())
    await pg.goto('file://' + os.path.join(ROOT, file)); await pg.wait_for_timeout(1500)
    await pg.add_script_tag(path=os.path.join(HERE, 'fake_sb.js'))
    return pg

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); errs = []
        # ---- phone: new user, no cars ----
        pg = await page(b, 'index.html', errs)
        r = await pg.evaluate('''async () => { window.__T = fakeSB({ cars: [], fleet_members: [], car_params: [], alert_rules: [] });
          USER = { id: 'peter', email: 'peter@test' }; await loadCars(); await new Promise(r => setTimeout(r, 300));
          return { shown: !$('noCars').classList.contains('hidden'), text: $('noCars').innerText, inserts: (__T.__inserts || []).slice(), cars: __T.cars.length }; }''')
        check('phone: empty state shown', r['shown'] and 'No cars registered yet' in r['text'], r['text'][:60].replace('\n', ' '))
        check('phone: nothing inserted into cars', 'cars' not in r['inserts'] and r['cars'] == 0, r['inserts'])
        await pg.click('#noCarsAdd'); await pg.wait_for_timeout(300)
        r = await pg.evaluate("() => ({ setup: !$('setup').classList.contains('hidden'), title: $('suTitle').textContent })")
        check('phone: "Add your first car" opens set-up', r['setup'], r['title'])
        await pg.evaluate("() => { $('suName').value = 'Peter test car'; }"); await pg.click('#suSave'); await pg.wait_for_timeout(1500)
        r = await pg.evaluate('''() => ({ cars: __T.cars.map(c => c.name), shown: !$('noCars').classList.contains('hidden'), list: $('carList').innerText })''')
        check('phone: after set-up the car is there and the empty state has gone', r['cars'] == ['Peter test car'] and not r['shown'] and 'Peter test car' in r['list'], r['cars'])
        # ---- phone: only a fleet car ----
        pg2 = await page(b, 'index.html', errs)
        r = await pg2.evaluate('''async (car) => { fakeSB({ cars: [car], fleet_members: [{ fleet_id: 'f', user_id: 'dylan' }], car_params: [], alert_rules: [] });
          USER = { id: 'dylan', email: 'dylan@test' }; await loadCars(); return !$('noCars').classList.contains('hidden'); }''', FLEET_CAR)
        check('phone: fleet-only user sees no empty state', not r)
        # ---- phone: signed out shows nothing ----
        r = await pg2.evaluate("async () => { USER = null; await loadCars(); return !$('noCars').classList.contains('hidden'); }")
        check('phone: signed out, no empty state', not r)
        # ---- analysis: new user, no cars ----
        pa = await page(b, 'analysis.html', errs)
        r = await pa.evaluate('''async () => { window.__T = fakeSB({ cars: [], drives: [], fleet_members: [], car_params: [], alert_rules: [] });
          USER = { id: 'peter', email: 'peter@test' }; await startDesk(); await new Promise(r => setTimeout(r, 800));
          return { shown: !$('noCarsDesk').classList.contains('hidden'), text: $('noCarsDesk').innerText, link: $('noCarsDesk').querySelector('a').getAttribute('href'),
            inserts: (__T.__inserts || []).slice(), car: CAR, navHidden: document.querySelector('#s3 .nav').classList.contains('hidden') }; }''')
        check('analysis: empty state with a link to the phone app', r['shown'] and 'No cars registered yet' in r['text'] and r['link'] == 'index.html', r['link'])
        check('analysis: nothing created', r['inserts'] == [] and r['car'] is None and r['navHidden'], r['inserts'])
        r = await pa.evaluate('''async () => { await openFiles([new File(['time,command,response'], 'x.csv', { type: 'text/csv' })]); return { inserts: (__T.__inserts || []).slice(), msg: $('deskMsg').innerText }; }''')
        check('analysis: dropping a drive with no car creates nothing', r['inserts'] == [] and 'phone app' in r['msg'], r['msg'][:60])
        # the first car arrives from a phone: the analysis app picks it up
        r = await pa.evaluate('''async (car) => { __T.cars.push(car); await startDesk(); await new Promise(r => setTimeout(r, 500));
          return { shown: !$('noCarsDesk').classList.contains('hidden'), car: CAR && CAR.name }; }''', FLEET_CAR)
        check('analysis: once a car exists the empty state goes', not r['shown'] and r['car'] == 'Fleet Sprinter', r['car'])
        # ---- analysis: fleet-only user ----
        pb = await page(b, 'analysis.html', errs)
        r = await pb.evaluate('''async (car) => { window.__T = fakeSB({ cars: [car], drives: [], fleet_members: [{ fleet_id: 'f', role: 'member', fleets: { name: 'Twofarms' }, user_id: 'dylan' }], car_params: [], alert_rules: [] });
          USER = { id: 'dylan', email: 'dylan@test' }; await startDesk(); await new Promise(r => setTimeout(r, 800));
          return { shown: !$('noCarsDesk').classList.contains('hidden'), car: CAR && CAR.name, carInserts: (__T.__inserts || []).filter(t => t === 'cars').length }; }''', FLEET_CAR)
        check('analysis: fleet-only user sees the car, no empty state', not r['shown'] and r['car'] == 'Fleet Sprinter' and r['carInserts'] == 0, r)
        errs = [e for e in errs if 'net::ERR' not in e and 'Failed to load resource' not in e]
        check('no page errors', not errs, errs[:5])
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS')
asyncio.run(main())
