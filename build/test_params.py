"""Per-car parameter sets: generation at start, sources, editing re-judges drives, same-engine template, learning, reset."""
import asyncio, datetime, json, os
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))

def hx(*b): return ' '.join('%02X' % x for x in b)
def drive_coolant_106():
    rows = ['time,command,response']; t0 = datetime.datetime(2026, 12, 11, 8, 0, 0)
    for i in range(400):
        t = t0 + datetime.timedelta(seconds=i * 0.5); s = i * 0.5; ts = t.isoformat(timespec='milliseconds') + 'Z'
        k = i % 3
        if k == 0: rows.append(f'{ts},010C,"{hx(0x41,0x0C,(2000*4)>>8,(2000*4)&255)}"')
        if k == 1: rows.append(f'{ts},010D,"{hx(0x41,0x0D,60)}"')
        if k == 2: rows.append(f'{ts},0105,"{hx(0x41,0x05,(106 if 60 <= s <= 150 else 92)+40)}"')
    return '\n'.join(rows)

E350 = {'spec_version': 2, 'looked_up_at': '2026-12-10T09:40:40Z', 'name': 'Mercedes-Benz E 350 · M276', 'engine_code': 'M276.957', 'fuel': 'petrol', 'aspiration': 'natural',
        'redline_rpm': 7000, 'idle_rpm': 650, 'lug_rpm': 1500, 'torque_rpm_low': 3500, 'torque_rpm_high': 5250, 'torque_nm': 370, 'power_kw': 225, 'power_rpm': 6500,
        'coolant_hot_c': 108, 'coolant_too_hot_c': 118, 'oil_hot_c': 130, 'oil_too_hot_c': 145, 'intake_hot_c': 60, 'confidence': 'high'}
CARS = [
  {'id': '11111111-1111-1111-1111-111111111111', 'name': 'Mercedes E350', 'profile': 'car:11111111-1111-1111-1111-111111111111', 'details': {'engine': E350}, 'fleets': {'name': 'Twofarms'}, 'fleet_id': 'f'},
  {'id': '22222222-2222-2222-2222-222222222222', 'name': 'Second E350 (no spec yet)', 'profile': 'petrol', 'details': {'engine_code': 'M276', 'fingerprint': {'diesel': False}}, 'fleets': {'name': 'Twofarms'}, 'fleet_id': 'f'},
  {'id': '33333333-3333-3333-3333-333333333333', 'name': 'Land Cruiser 200', 'profile': 'diesel', 'details': {'fuel': 'diesel', 'engine_code': '1VD-FTV', 'fingerprint': {'diesel': True}}, 'fleets': {'name': 'Twofarms'}, 'fleet_id': 'f'},
  {'id': '44444444-4444-4444-4444-444444444444', 'name': 'New car', 'profile': 'petrol', 'details': {}, 'fleets': None, 'fleet_id': None},
]
DRIVES = [{'id': 'd%d' % i, 'car_id': CARS[0]['id'], 'summary': {'dur': 900, 'coolMax': 107 + (i % 2), 'ltft': 3.1}} for i in range(6)]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1500, 'height': 1100}); errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror ' + str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console ' + m.text[:300]))
        pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file://' + os.path.join(os.path.dirname(HERE), 'analysis.html')); await pg.wait_for_timeout(2000)
        await pg.add_script_tag(path=os.path.join(HERE, 'fake_sb.js'))
        KB = json.load(open(os.path.join(HERE, 'alert_rules.json')))
        out = await pg.evaluate('''async ([cars, drives, kb]) => {
          const T = fakeSB({ cars, drives, alert_rules: kb, car_params: [], fleet_members: [] });
          window.__T = T;
          USER = { id: 'u', email: 'andreas@test' };
          await startDesk(); await new Promise(r => setTimeout(r, 1500));
          const P_ = id => T.car_params.find(x => x.car_id === id);
          const brief = id => { const p = P_(id); if (!p) return null; return { v: p.version, redline: p.spec.redline_rpm + ' (' + p.sources['spec.redline_rpm'] + ')', torque: (p.spec.torque_rpm_low || '-') + '-' + (p.spec.torque_rpm_high || '-'),
            coolant_hot: p.rules.coolant.v.hot_c + ' (' + p.sources['coolant.hot_c'] + ')', trim_base: p.rules.fuel_mixture.v.baseline_pct + ' (' + p.sources['fuel_mixture.baseline_pct'] + ')',
            on: Object.entries(p.rules).filter(([, r]) => r.on).map(([k]) => k).length, off: Object.entries(p.rules).filter(([, r]) => !r.on).map(([k, r]) => k + (r.why ? ':' + r.why : '')) }; };
          return { cars: cars.map(c => [c.name, brief(c.id)]), history: T.car_params_history.length };
        }''', [CARS, DRIVES, KB])
        print(json.dumps(out, indent=1, ensure_ascii=False))
        # open a drive with coolant at 106 °C on the E350: its own-drive threshold (111) means no alert
        r1 = await pg.evaluate('''async (text) => { await useCar('11111111-1111-1111-1111-111111111111'); openText(text, 'c.csv'); return RP.alerts.map(a => a.title + ' [' + a.rule + ']'); }''', drive_coolant_106())
        print('E350 alerts with generated parameters:', r1)
        # edit coolant hot to 100 °C in the Parameters panel: the drive is re-judged
        await pg.click('#peToggle'); await pg.wait_for_timeout(300)
        await pg.evaluate("document.querySelectorAll('#carParams details').forEach(d => d.open = true)")
        await pg.fill('[data-k="coolant.hot_c"]', '100'); await pg.fill('[data-k="spec.torque_rpm_low"]', '3400')
        await pg.screenshot(path='/home/claude/work/params_panel.png', clip={'x': 1100, 'y': 0, 'width': 400, 'height': 1100})
        await pg.click('#peSave'); await pg.wait_for_timeout(800)
        r2 = await pg.evaluate('''() => { const p = __T.car_params.find(x => x.car_id === CAR.id);
          return { alerts: RP.alerts.map(a => a.title + ' | ' + a.detail), v: p.version, hot: p.rules.coolant.v.hot_c, src: p.sources['coolant.hot_c'], tq: P.torqueLabel, gauge: P.cool, msg: document.getElementById('deskMsg').textContent }; }''')
        print('after edit:', json.dumps(r2, ensure_ascii=False))
        # mark it checked: the second M276 car regenerates from it
        r3 = await pg.evaluate('''async () => {
          await ensureParams(CAR, { prev: PARAMS[CAR.id], edited: PARAMS[CAR.id], reviewed: { by: 'andreas@test', at: new Date().toISOString() }, cars: CARS, by: 'test' });
          const c2 = CARS.find(c => c.id.startsWith('2222'));
          const p2 = await ensureParams(c2, { cars: CARS, force: true });
          return { trim: p2.rules.fuel_mixture.v.baseline_pct + ' (' + p2.sources['fuel_mixture.baseline_pct'] + ')', hot: p2.rules.coolant.v.hot_c + ' (' + p2.sources['coolant.hot_c'] + ')', redline: p2.spec.redline_rpm + ' (' + p2.sources['spec.redline_rpm'] + ')', torque: p2.spec.torque_rpm_low + ' (' + p2.sources['spec.torque_rpm_low'] + ')' };
        }''')
        print('second M276 from the checked E350:', r3)
        # reset all edits on the E350
        await pg.evaluate("PE.open = true; renderParams()"); await pg.click('#peReset'); await pg.wait_for_timeout(800)
        r4 = await pg.evaluate("(() => { const p = __T.car_params.find(x => x.car_id === CAR.id); return { hot: p.rules.coolant.v.hot_c + ' (' + p.sources['coolant.hot_c'] + ')', alerts: RP.alerts.map(a => a.title), history: __T.car_params_history.length }; })()")
        print('after reset:', r4)
        print('errors', errs)
        await b.close()
if __name__ == "__main__": asyncio.run(main())
