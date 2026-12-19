"""R60: a drive is labelled 'Car not recognised yet · <connection>' until the car is known, then '<car name> · <connection>',
also on the server once the drive is there; never after the profile last chosen on the phone (the old Audi default)."""
import asyncio, os, sys
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
async def main():
    fails = []
    def check(n, ok, info=''):
        print(('PASS ' if ok else 'FAIL ') + n + (' · ' + str(info) if info else '')); ok or fails.append(n)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); errs = []
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file://' + os.path.join(ROOT, 'index.html')); await pg.wait_for_timeout(1500)
        await pg.add_script_tag(path=os.path.join(HERE, 'fake_sb.js'))
        r = await pg.evaluate('''async () => {
          try { localStorage.setItem('obdProfile', 'a4bfb'); } catch {}
          const car = { id: 'car-sprinter', name: 'Mercedes-Benz Sprinter NCV3 2013', profile: 'diesel', details: {} };
          window.__T = fakeSB({ cars: [car], drives: [], batches: [], fleet_members: [], car_params: [], alert_rules: [], device_logs: [] });
          USER = { id: 'u1', email: 'u@test' }; S.transport = { label: 'Bluetooth LE' };
          const label0 = (() => { startRec('Car not recognised yet · ' + S.transport.label); return REC.label; })();
          S.values = {}; S.hist = {}; S.session = { dist: 0, lastT: performance.now(), vmax: 0, rmax: 0, fuel: 0 };
          await flushRec(); await new Promise(r => setTimeout(r, 200));
          IDENT.fp = { calid: 'X', protocol: 'P', pids: '0C' };
          await useCarForDrive(car, 'test');
          await flushRec(); await new Promise(r => setTimeout(r, 300));
          STREAM.busy = false; await pump(); await new Promise(r => setTimeout(r, 800));
          const d1 = (__T.drives[0] || {}).source;
          return { label0, label1: REC.label, server: d1, drives: __T.drives.length };
        }''')
        check('before the car is known: neutral label, not the Audi', r['label0'] == 'Car not recognised yet · Bluetooth LE', r['label0'])
        check('once recognised: named after the car', r['label1'] == 'Mercedes-Benz Sprinter NCV3 2013 · Bluetooth LE', r['label1'])
        check('server drive carries the car name', r['server'] == 'Mercedes-Benz Sprinter NCV3 2013 · Bluetooth LE', r)
        check('no page errors', not errs, errs[:3])
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
asyncio.run(main())
