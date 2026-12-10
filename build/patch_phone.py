# Phone app: look up a new car's spec at once, test the spec's maker-specific readings on the car, and read the ones
# that answer correctly (about every third polling cycle). Nothing else changes on the phone.
def rep(s, old, new, n=1):
    assert s.count(old) == n, ('not found once', old[:80], s.count(old))
    return s.replace(old, new)

def patch_phone(s):
    s = rep(s, "  S.values = {}; S.hist = {}; S.shown = {};\n  onConnected(elm, kind);",
               "  S.values = {}; S.hist = {}; S.shown = {}; S.maker = [];\n  onConnected(elm, kind);")
    # polling: a maker reading every third cycle
    s = rep(s, "    if (rot.length) list.push(rot[cycle % rot.length]);\n    for (const pid of list) {\n      if (!S.running || S.elm !== elm) return;\n      if (S.dtcBusy) await S.dtcBusy;\n",
               "    if (rot.length) list.push(rot[cycle % rot.length]);\n    if (S.maker && S.maker.length && cycle % 3 === 0) list.push(S.maker[Math.floor(cycle / 3) % S.maker.length]);\n    for (const pid of list) {\n      if (!S.running || S.elm !== elm) return;\n      if (S.dtcBusy) await S.dtcBusy;\n      if (typeof pid === 'object') { try { await readMaker(pid); } catch {} continue; }   // a maker-specific reading\n")
    # after a car is chosen for the drive: test its maker readings
    s = rep(s, "  showMsg('Recording to <b>' + car.name.replace(/</g, '&lt;') + '</b> (' + how + ').', 'ok');\n  loadCars(); pump();\n}",
               "  showMsg('Recording to <b>' + car.name.replace(/</g, '&lt;') + '</b> (' + how + ').', 'ok');\n  loadCars().then(() => testMaker(car.id)).catch(() => {}); pump();\n}")
    # a new car: look up its spec straight away (server: VIN, engine computer ID, readings offered, web search)
    s = rep(s, "  await useCarForDrive(r.data, 'new car');\n",
               "  await useCarForDrive(r.data, 'new car');\n  lookupSpec(r.data.id);\n")
    s = rep(s, "function askWhichCar(list) {", r"""/* The car's spec, worked out on the server for a car we haven't seen: then the profile, and its maker readings tested. */
async function lookupSpec(carId) {
  logLine('Looking up this car’s specs on the server…');
  try {
    const { data, error } = await SB.functions.invoke('read-car-photo', { body: { mode: 'car', car_id: carId } });
    if (error) throw error;
    const e = data && data.engine;
    logLine('Car specs: ' + (e ? e.name + ' (' + (e.confidence || '?') + ' confidence' + (e.maker_readings && e.maker_readings.length ? ', ' + e.maker_readings.length + ' maker readings to test' : '') + ')' : data && data.skipped || 'none'));
    await loadCars();
    if (REC.extra.carId === carId) { const c = SRV_CARS.find(x => x.id === carId); if (c && PROFILES[c.profile]) setProfile(c.profile, true); await testMaker(carId); }
  } catch (e) { logLine('Couldn’t look up the car’s specs: ' + (e.message || e)); }
}
/* One maker-specific reading: switch to the computer's own address if the spec gives one (11-bit CAN only), ask, switch back. */
async function readMaker(m) {
  const elm = S.elm; if (!elm) return null;
  const hdr = m.ecu && elm.isCan && !/29/.test(elm.protocol || '');
  if (m.ecu && !hdr) return null;   // a computer address on a non-CAN or 29-bit car: not supported yet
  let lines;
  try {
    if (hdr) await elm.send('ATSH' + m.ecu, 1500);
    lines = Elm.hex(await elm.send(m.request, 2000));
  } finally { if (hdr) { try { await elm.send('ATSH7DF', 1500); } catch {} } }
  const b = makerBytes(m, lines), v = b ? m.f(b) : null;
  if (v != null) setValue(m.k, v);
  return v;
}
/* Test each of the car's maker readings once (again if the spec changed): keep the ones that answer within their range. */
async function testMaker(carId) {
  const car = SRV_CARS.find(x => x.id === carId), e = car && car.details && car.details.engine;
  if (!e || !S.elm || REC.extra.carId !== carId) return;
  const list = makerReadings(e.maker_readings); if (!list.length) { S.maker = []; return; }
  const tested = { ...((car.details && car.details.maker_tested) || {}) }; let changed = false;
  for (const m of list) {
    const t = tested[m.key];
    if (t && t.request === m.request && t.formula === m.formula && t.ecu === (m.ecu || null)) continue;
    let v = null, err = null;
    try { v = await withExclusive(() => readMaker(m)); } catch (x) { err = x.message; }
    if (v == null) { try { v = await withExclusive(() => readMaker(m)); } catch {} }   // one retry: the first request after a header change can be lost
    tested[m.key] = { ok: v != null, value: v, request: m.request, formula: m.formula, ecu: m.ecu || null, at: new Date().toISOString(), ...(err ? { error: err } : {}) };
    logLine('Maker reading ' + m.name + ': ' + (v != null ? 'works (' + (+v.toFixed(2)) + ' ' + (m.unit || '') + ')' : 'no valid answer, left out'));
    changed = true;
  }
  S.maker = list.filter(m => tested[m.key] && tested[m.key].ok);
  if (S.maker.length) logLine('Reading ' + S.maker.length + ' maker-specific value' + (S.maker.length > 1 ? 's' : '') + ': ' + S.maker.map(m => m.name).join(', '));
  if (changed) {   // merge into the car's latest details, so nothing written meanwhile is lost
    const r = await SB.from('cars').select('details').eq('id', carId).single();
    if (!r.error) { const u = await SB.from('cars').update({ details: { ...(r.data.details || {}), maker_tested: tested } }).eq('id', carId); if (u.error) logLine('Couldn’t save the maker-reading test: ' + u.error.message); }
  }
}
function askWhichCar(list) {""")
    return s
