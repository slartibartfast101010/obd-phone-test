# R47: electric and hybrid cars are recognised at onboarding and told apart from engines.
# EV features themselves (battery, charging, efficiency) are not built yet: the apps say so, record what the car
# reports, and the analysis app leaves out the engine rules for an electric car.
from patch_phone import rep

# shared: the profile knows the powertrain
def patch_ev_common(s):
    s = rep(s, "  p.maker = makerReadings(e.maker_readings); p.spec = e;\n  return p;",
               "  p.maker = makerReadings(e.maker_readings); p.spec = e;\n"
               "  p.powertrain = e.powertrain || (e.fuel === 'electric' ? 'electric' : null); if (e.fuel === 'electric') p.fuel = 'electric';\n  return p;")
    return s

PHONE_EV = r"""/* Electric or hybrid? From the standard fuel-type reading (J1979: 8 electric; 15-22 bi-fuel/hybrid electric), else
   from the readings offered: an electric car reports speed but no engine speed, airflow or manifold pressure. */
function powertrainOf(fuelCode, sp, diesel) {
  if (fuelCode === 8) return { power: 'electric', how: 'the car reports its fuel type as electric' };
  if (fuelCode >= 15 && fuelCode <= 22) return { power: 'hybrid', how: 'the car reports a hybrid fuel type' };
  if (sp.size && !sp.has('0C') && !sp.has('10') && !sp.has('0B') && !sp.has('04') && !diesel) return { power: 'electric', how: 'it reports no engine speed, airflow or engine load' };
  if (sp.has('5B') || sp.has('9A')) return { power: 'hybrid', how: 'it reports a hybrid battery' };
  return { power: null, how: '' };
}
const EV_NOTE = { electric: 'This is an <b>electric car</b>. For now we record what it reports (speed and a few standard readings); battery, charging and range features are under development.',
  hybrid: 'This is a <b>hybrid</b>. Engine readings work as usual; hybrid battery features are under development.' };
/* The car gave no standard data at all: many electric cars don't. The driver can say so; the team sees the car. */
async function evNoData() {
  showMsg('Thanks. Electric car support is under development: this car doesn’t report the standard readings we use yet, so nothing can be recorded for now. ' + (USER ? 'We’ve noted the car for the team.' : 'Sign in so the team can see it.'), 'ok');
  logLine('Driver says this is an electric car; it gave no standard OBD data (adapter: ' + ((S.lastInitErr || '').slice(0, 120)) + ')');
  if (!USER) return;
  try {
    let id = null; try { id = localStorage.getItem('evNoDataCar'); } catch {}
    if (id) { const r = await SB.from('cars').select('id').eq('id', id).maybeSingle(); if (r.data) return; }
    const name = 'Electric car (no data yet) · ' + new Date().toLocaleDateString('en-AU', { day: 'numeric', month: 'short' });
    const r = await SB.from('cars').insert({ name, profile: 'petrol', fleet_id: MY_FLEETS[0] || null,
      details: { needsSetup: true, powertrain: 'electric', ev: { reported_by_driver: true, no_standard_data: true, at: new Date().toISOString() } } }).select('id').single();
    if (!r.error) { try { localStorage.setItem('evNoDataCar', r.data.id); } catch {} loadCars(); } else logLine('Couldn’t note the electric car: ' + r.error.message);
  } catch (e) { logLine('Couldn’t note the electric car: ' + e.message); }
}
$('msgBanner').addEventListener('click', e => { if (e.target.closest('#evYes')) evNoData(); });
"""

def patch_ev_phone(s):
    # identity: read the fuel type and decide the powertrain; it goes into the fingerprint (the server sees it too)
    s = rep(s, "  return { vin: VIN_RE.test(vin) ? vin : '', fp: { calid, protocol: elm.protocol || '', pids: [...S.supported].sort().join(' '), diesel: !!elm.diesel } };",
               "  let fuelCode = null;\n"
               "  if (sp.has('51')) { const l = (await q('0151')).find(x => x.startsWith('4151')); if (l) fuelCode = parseInt(l.slice(4, 6), 16); }\n"
               "  const pt = powertrainOf(fuelCode, sp, !!elm.diesel);\n"
               "  if (pt.power) logLine('Powertrain: ' + pt.power + ' (' + pt.how + ')');\n"
               "  return { vin: VIN_RE.test(vin) ? vin : '', fp: { calid, protocol: elm.protocol || '', pids: [...S.supported].sort().join(' '), diesel: !!elm.diesel, ...(pt.power ? { power: pt.power } : {}), ...(fuelCode != null ? { fuel_code: fuelCode } : {}) } };")
    # the car's powertrain: from the fingerprint now, or its spec; the recording message says what works
    s = rep(s, "  showMsg('Recording to <b>' + car.name.replace(/</g, '&lt;') + '</b> (' + how + ').', 'ok');\n  loadCars().then(() => testMaker(car.id)).catch(() => {}); pump();",
               "  const power = (IDENT.fp && IDENT.fp.power) || (car.details && (car.details.powertrain || (car.details.engine && (car.details.engine.powertrain || (car.details.engine.fuel === 'electric' ? 'electric' : null))))) || null;\n"
               "  if (power && power !== 'combustion' && EV_NOTE[power === 'plug-in hybrid' ? 'hybrid' : power]) { S.power = power; showMsg('Recording to <b>' + car.name.replace(/</g, '&lt;') + '</b> (' + how + '). ' + EV_NOTE[power === 'plug-in hybrid' ? 'hybrid' : power], 'warn'); }\n"
               "  else showMsg('Recording to <b>' + car.name.replace(/</g, '&lt;') + '</b> (' + how + ').', 'ok');\n"
               "  loadCars().then(() => testMaker(car.id)).catch(() => {}); pump();")
    # a new car that is electric or hybrid: say so when it is created, and keep it on the car
    s = rep(s, "    make: d ? d.make : null, model_year: d ? d.year : null, details: { fingerprint: IDENT.fp, needsSetup: true } };",
               "    make: d ? d.make : null, model_year: d ? d.year : null, details: { fingerprint: IDENT.fp, needsSetup: true, ...(IDENT.fp && IDENT.fp.power ? { powertrain: IDENT.fp.power } : {}) } };")
    s = rep(s, "  showMsg('A new car: recording to <b>' + name.replace(/</g, '&lt;') + '</b>. When you’re parked, set it up in ☰ → Cars (name, photo, VIN plate).', 'ok');",
               "  const pw = IDENT.fp && IDENT.fp.power;\n"
               "  showMsg('A new car: recording to <b>' + name.replace(/</g, '&lt;') + '</b>. ' + (pw && EV_NOTE[pw] ? EV_NOTE[pw] + ' ' : '') + 'When you’re parked, set it up in ☰ → Cars (name, photo, VIN plate).', pw ? 'warn' : 'ok');")
    # the spec found it is electric though the readings didn't show it
    s = rep(s, "    if (REC.extra.carId === carId) { const c = SRV_CARS.find(x => x.id === carId); if (c && PROFILES[c.profile]) setProfile(c.profile, true); await testMaker(carId); }",
               "    if (REC.extra.carId === carId) { const c = SRV_CARS.find(x => x.id === carId); if (c && PROFILES[c.profile]) setProfile(c.profile, true);\n"
               "      const pw = e && (e.powertrain || (e.fuel === 'electric' ? 'electric' : null)); if (pw && pw !== 'combustion' && !S.power && EV_NOTE[pw === 'plug-in hybrid' ? 'hybrid' : pw]) { S.power = pw; showMsg(EV_NOTE[pw === 'plug-in hybrid' ? 'hybrid' : pw], 'warn'); }\n"
               "      await testMaker(carId); }")
    s = rep(s, "  S.values = {}; S.hist = {}; S.shown = {}; S.maker = [];", "  S.values = {}; S.hist = {}; S.shown = {}; S.maker = []; S.power = null;")
    # the car answered nothing: offer the electric-car branch
    s = rep(s, "    showMsg('<b>Opened the port, but setup didn’t finish.</b> ' + e.message + tips, 'err');",
               "    S.lastInitErr = e.message;\n"
               "    const ev = /car isn’t answering/.test(e.message) ? '<br><b>Is this an electric car?</b> Many electric cars don’t report the standard readings. <button id=\"evYes\" class=\"sm\">Yes, it’s electric</button>' : '';\n"
               "    showMsg('<b>Opened the port, but setup didn’t finish.</b> ' + e.message + tips + ev, 'err');")
    s = rep(s, "function askWhichCar(list) {", PHONE_EV + "function askWhichCar(list) {")
    return s

ANALYSIS_EV = r"""/* Electric and hybrid cars: recognised from the spec, the fingerprint or the driver. EV features are under development. */
function powerOf(c) {
  const d = (c && c.details) || {}, e = d.engine || {};
  return e.powertrain || (e.fuel === 'electric' ? 'electric' : null) || d.powertrain || (d.fingerprint && d.fingerprint.power) || null;
}
const isElectric = () => !!(CAR && powerOf(CAR) === 'electric') || P.fuel === 'electric';
const _findAlertsAll = findAlerts;
findAlerts = () => {   // an electric car: only the rules that don't assume an engine
  const a = _findAlertsAll();
  return isElectric() ? a.filter(x => /^Fault code|^Harsh braking|^Hard acceleration/.test(x.title) || (P.maker || []).some(m => x.title.startsWith(m.name))) : a;
};
function evBanner(c) {
  const p = powerOf(c);
  if (p === 'electric') return '<div class="evb"><b>Electric car.</b> Battery, charging and efficiency features are under development. For now you see speed and the standard readings this car reports; engine warnings are switched off.' +
    (c.details && c.details.ev && c.details.ev.no_standard_data ? ' This car gave no standard data when connected, so nothing could be recorded yet.' : '') + '</div>';
  if (p === 'hybrid' || p === 'plug-in hybrid') return '<div class="evb"><b>' + (p === 'hybrid' ? 'Hybrid' : 'Plug-in hybrid') + '.</b> Engine readings and warnings work as usual; hybrid battery features are under development.</div>';
  return '';
}
"""

def patch_ev_analysis_html(html):
    html = rep(html, "#carReview { margin: 8px 0 4px;", "#carSpec .evb { margin: 0 0 8px; padding: 6px 8px; border-left: 3px solid var(--series-1, #4EA8FF); background: rgba(78,168,255,.08); border-radius: 3px; }\n#carReview { margin: 8px 0 4px;")
    return html

def patch_ev_analysis(s):
    s = rep(s, "function renderSpec() {", ANALYSIS_EV + "function renderSpec() {")
    # banner on top of the spec box, in every state
    s = rep(s, "  const e = specOf(CAR), d = CAR.details || {}, why = reviewReasons(CAR);\n  if (!specV2(e)) {\n    box.innerHTML = '<div class=\"hint\">'",
               "  const e = specOf(CAR), d = CAR.details || {}, why = reviewReasons(CAR), evb = evBanner(CAR);\n  if (!specV2(e)) {\n    box.innerHTML = evb + '<div class=\"hint\">'")
    s = rep(s, "  box.innerHTML =\n    '<div>Specs'", "  box.innerHTML = evb +\n    '<div>Specs'")
    s = rep(s, "escH(why[0][0].toUpperCase() + why[0].slice(1))", "escH(why[why.length - 1][0].toUpperCase() + why[why.length - 1].slice(1))")
    # Cars to check: say it's electric (the team will want to know)
    s = rep(s, "  if (!specV2(e)) return [d.spec_pending", "  const pw = powerOf(c), tag = pw === 'electric' ? ['electric car'] : pw && pw !== 'combustion' ? [pw] : [];\n  if (!specV2(e)) return [...tag, d.spec_pending")
    s = rep(s, "  if (!r.length) r.push('not checked yet');\n  return r;", "  if (!r.length) r.push('not checked yet');\n  return [...tag, ...r];")
    # the limits editor and the engine figures make no sense for an electric car: hide the editor's engine fields
    s = rep(s, "(SPEC.editing ? '<div id=\"specEdit\">' + SPEC_FIELDS.map(",
               "(SPEC.editing ? '<div id=\"specEdit\">' + SPEC_FIELDS.filter(([k]) => !isElectric() || /^(coolant|power_kw|torque_nm)/.test(k)).map(")
    s = rep(s, "    const ch = {}; for (const [k] of SPEC_FIELDS) { const v = $('se_' + k).value; ch[k] = v === '' ? null : +v; }",
               "    const ch = {}; for (const [k] of SPEC_FIELDS) { const el = $('se_' + k); if (!el) continue; const v = el.value; ch[k] = v === '' ? null : +v; }")
    s = rep(s, "'<label for=\"se_fuel\">Fuel</label><select id=\"se_fuel\">' + ['petrol', 'diesel'].map(",
               "'<label for=\"se_fuel\">Fuel</label><select id=\"se_fuel\">' + ['petrol', 'diesel', 'electric'].map(")
    return s

# server: the spec knows electric and hybrid cars
def patch_ev_server(ts):
    ts = rep(ts, '"fuel": "petrol" or "diesel", "displacement_l": number,',
                 '"powertrain": "combustion", "hybrid", "plug-in hybrid" or "electric",\n"fuel": "petrol", "diesel" or "electric" (for an electric car leave every engine figure below null), "displacement_l": number,')
    ts = rep(ts, '"weak_points": up to 5 known problems',
                 '"battery_kwh", "usable_kwh": traction battery size for an electric car or hybrid, else null, "battery_chemistry": e.g. "NMC", "LFP", or null,\n'
                 '"motor_kw": total motor power for an electric car, else null, "max_ac_kw", "max_dc_kw": charging limits, else null, "range_km": rated range (WLTP if known), else null,\n'
                 '"weak_points": up to 5 known problems')
    ts = rep(ts, 'engine_computer: fp.protocol ? { calibration_or_rom_id: fp.calid || null, protocol: fp.protocol, standard_readings_offered: fp.pids || null, ignition: fp.diesel ? "compression (diesel)" : "spark (petrol)" } : null,',
                 'engine_computer: fp.protocol ? { calibration_or_rom_id: fp.calid || null, protocol: fp.protocol, standard_readings_offered: fp.pids || null, ignition: fp.power === "electric" ? "none reported (likely electric)" : fp.diesel ? "compression (diesel)" : "spark (petrol)", ...(fp.fuel_code != null ? { j1979_fuel_type_code: fp.fuel_code } : {}) } : null,\n'
                 '    powertrain_seen: d.powertrain || fp.power || null, ...(d.ev && d.ev.reported_by_driver ? { driver_says: "electric car; gave no standard OBD data" } : {}),')
    return ts
