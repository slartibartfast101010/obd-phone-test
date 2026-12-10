import asyncio, datetime, sys
from playwright.async_api import async_playwright

def hx(*b): return ' '.join('%02X' % x for x in b)
def drive():
    rows = ['time,command,response']
    t0 = datetime.datetime(2026, 12, 10, 8, 0, 0)
    for i in range(0, 600):                      # 300 s, a reading every 0.5 s
        t = t0 + datetime.timedelta(seconds=i * 0.5); s = i * 0.5
        hard = 120 <= s <= 150                   # full load with over-boost
        rpm = 3500 if hard else (900 if s < 20 else 2200)
        spd = 0 if s < 20 else 80
        load = 95 if hard else 40
        mapk = 101 + (125 if hard else 30)
        oil = 90 + min(50, s / 4)                # climbs to 140 °C
        trans = 80 + min(35, s / 6)              # to 115 °C
        cool = 85 + min(10, s / 20)
        ts = t.isoformat(timespec='milliseconds') + 'Z'
        k = i % 8
        if k == 0: rows.append(f'{ts},010C,"{hx(0x41,0x0C,(rpm*4)>>8,(rpm*4)&255)}"')
        if k == 1: rows.append(f'{ts},010D,"{hx(0x41,0x0D,spd)}"')
        if k == 2: rows.append(f'{ts},0104,"{hx(0x41,0x04,round(load*255/100))}"')
        if k == 3: rows.append(f'{ts},010B,"{hx(0x41,0x0B,mapk)}"')
        if k == 4: rows.append(f'{ts},0105,"{hx(0x41,0x05,round(cool)+40)}"')
        if k == 5: rows.append(f'{ts},0133,"{hx(0x41,0x33,101)}"')
        if k == 6: rows.append(f'{ts},221310,"{hx(0x62,0x13,0x10,round(oil)+40)}"')
        if k == 7:
            rows.append(f'{ts},ATSH7E1,OK')
            v = round(trans * 10)
            rows.append(f'{ts},221940,"{hx(0x62,0x19,0x40,v>>8,v&255)}"')   # single frame
            rows.append(f'{ts},ATSH7DF,OK')
    return '\n'.join(rows)

SPEC = {
  'spec_version': 2, 'name': 'Test Turbo · T1', 'short': 'Test T1', 'fuel': 'petrol', 'aspiration': 'turbo', 'redline_rpm': 6500, 'idle_rpm': 800,
  'torque_rpm_low': 1900, 'torque_rpm_high': 4500, 'torque_nm': 250, 'power_kw': 130, 'power_rpm': 5500, 'lug_rpm': 1700,
  'coolant_hot_c': 105, 'coolant_too_hot_c': 112, 'oil_hot_c': 120, 'oil_too_hot_c': 135, 'intake_hot_c': 50,
  'boost_max_kpa': 100, 'boost_min_full_load_kpa': 60, 'confidence': 'medium', 'needs': ['vin_photo'], 'review_note': 'Check the boost figure.',
  'weak_points': [{'title': 'Coil packs', 'watch': 'other', 'detail': 'misfires under load'}],
  'dtc_meanings': {'P1234': 'test maker code'},
  'maker_readings': [
    {'key': 'oil_temp', 'name': 'Oil temperature (ECU)', 'unit': '°C', 'ecu': None, 'request': '221310', 'formula': 'A-40', 'min': -40, 'max': 200, 'hot': 120, 'too_hot': 135, 'why': 'oil'},
    {'key': 'gearbox_temp', 'name': 'Gearbox temperature', 'unit': '°C', 'ecu': '7E1', 'request': '221940', 'formula': '(A*256+B)/10', 'min': -40, 'max': 200, 'hot': 110, 'too_hot': None, 'why': 'gearbox'},
    {'key': 'evil', 'name': 'Bad', 'unit': '', 'ecu': None, 'request': '221111', 'formula': 'alert(1)', 'min': 0, 'max': 1},
  ],
}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1500, 'height': 1000})
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console: ' + m.text))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file:///home/claude/obd-phone-test/analysis.html')
        await pg.wait_for_timeout(2500)
        res = await pg.evaluate('''([spec, text]) => {
          PROFILES['car:t'] = profileFromSpec(spec); refreshProfileOptions(); setProfile('car:t', true); syncXch();
          const ok = openText(text, 'test.csv');
          return { ok, maker: P.maker.map(m => m.key), xch: XCH.map(x => x.id), alerts: RP.alerts.map(a => a.title + ' | ' + a.detail),
                   keys: Object.keys(RP.H).filter(k => k.startsWith('mk_')).map(k => k + ':' + RP.H[k].length + ':' + RP.H[k][RP.H[k].length-1][1]),
                   boostZ: XCH[0].Z(), lug: P.lugRpm, oil: P.oil };
        }''', [SPEC, drive()])
        for k, v in res.items(): print(k, '=', v)
        await pg.wait_for_timeout(1500)
        vis = await pg.evaluate("[...document.querySelectorAll('.xch')].map(e => e.id + (e.classList.contains('off') ? ':off' : ':on'))")
        print('panels', vis)
        await pg.screenshot(path='/home/claude/work/analysis_test.png', full_page=False)
        print('errors', errs[:10])
        await b.close()
if __name__ == '__main__': asyncio.run(main())
