# R51: per-car parameter sets (table car_params) built from the alert knowledge base (table alert_rules).
# Every car gets its own set: the car's figures and every alert rule on/off with its thresholds, each value with its
# source. Generated at onboarding (phone) and when the analysis app starts; regenerated when the spec, the knowledge
# base or the car's own drives change, never touching values edited by hand. Alerts and gauges read the set, so a
# change re-judges every drive, old ones included.
import json, os
from patch_phone import rep

KB = json.load(open(os.path.join(os.path.dirname(__file__), 'alert_rules.json')))

COMMON = r"""/* =====================================================================
   Per-car parameter sets (car_params) and the alert knowledge base (alert_rules).
   Value sources, best first: edited by hand > the car's own drives > a checked car with the same engine >
   the car's spec > the knowledge base default.
   ===================================================================== */
const KB_LOCAL = __KB__;
var KB = KB_LOCAL, PARAMS = {};          // PARAMS: car id → its parameter set
const SPEC_KEYS = ['name', 'short', 'engine', 'engine_code', 'fuel', 'powertrain', 'aspiration', 'displacement_l', 'cylinders', 'power_kw', 'power_rpm', 'torque_nm',
  'torque_rpm_low', 'torque_rpm_high', 'redline_rpm', 'idle_rpm', 'lug_rpm', 'gears', 'transmission', 'coolant_hot_c', 'coolant_too_hot_c', 'oil_hot_c', 'oil_too_hot_c',
  'intake_hot_c', 'boost_max_kpa', 'boost_min_full_load_kpa', 'battery_kwh', 'usable_kwh', 'motor_kw', 'max_ac_kw', 'max_dc_kw'];
const kbStamp = () => KB.map(r => r.id + ':' + r.version).sort().join(',');
async function loadKB() {
  if (!USER || loadKB.done) return KB;
  try { const r = await SB.from('alert_rules').select('id, version, title, category, severity, description, applies, params, enabled_default'); if (!r.error && r.data && r.data.length) { KB = r.data; loadKB.done = true; } } catch {}
  return KB;
}
const engKey = c => { const d = (c && c.details) || {}, x = String((d.engine && d.engine.engine_code) || d.engine_code || '').toUpperCase().replace(/[^A-Z0-9]/g, ''); return x.length >= 3 ? x : null; };
const sameEngineCode = (a, b) => !!(a && b && Math.min(a.length, b.length) >= 3 && (a.startsWith(b) || b.startsWith(a)));
function carFeatures(c, spec) {
  const d = (c && c.details) || {}, e = d.engine || {}, fp = d.fingerprint || {};
  const powertrain = spec.powertrain || e.powertrain || d.powertrain || fp.power || null;
  const fuel = spec.fuel || e.fuel || d.fuel || (fp.diesel ? 'diesel' : null) || (PROFILES[c.profile] && PROFILES[c.profile].fuel) || 'petrol';
  const asp = spec.aspiration || e.aspiration || null;
  return { fuel: powertrain === 'electric' || fuel === 'electric' ? 'electric' : fuel, turbo: asp ? asp !== 'natural' : fuel === 'diesel', engine: powertrain !== 'electric' && fuel !== 'electric', powertrain };
}
function ruleApplies(rule, f) {   // '' if it applies, else why not
  const a = rule.applies || {};
  if (a.engine && !f.engine) return 'not for an electric car';
  if (a.turbo && !f.turbo) return 'engine isn’t turbocharged';
  if (a.fuel && !a.fuel.includes(f.fuel)) return 'only for ' + a.fuel.join(' / ') + ' engines';
  return '';
}
/* The car's own normal, from drives of 10 min or more (5 at least): its usual coolant peak and long-term fuel trim. */
function learnFrom(drives) {
  const ok = (drives || []).filter(d => d.summary && (+d.summary.dur || 0) >= 600);
  const med = a => { a = a.filter(x => x != null && isFinite(x)).map(Number).sort((x, y) => x - y); return a.length ? a[a.length >> 1] : null; };
  const L = { n: ok.length };
  if (ok.length >= 5) { L.coolant_normal_c = med(ok.map(d => d.summary.coolMax)); L.trim_baseline = med(ok.map(d => d.summary.ltft)); }
  return L;
}
function generateParams(car, prev, ctx) {
  const e = (car.details && car.details.engine) || {}, f0 = carFeatures(car, {}), kb = ctx.kb || KB;
  const sib = (ctx.siblings || [])[0] || null;
  const generic = PROFILES[f0.fuel === 'diesel' ? 'diesel' : 'petrol'];
  const out = { spec: {}, rules: {}, sources: {}, learned: ctx.learned || (prev && prev.learned) || {} };
  const kept = k => !!(prev && prev.sources && /^edited/.test(prev.sources[k] || ''));
  const specSrc = e.spec_version >= 2 ? 'spec lookup' : e.name ? 'earlier lookup' : null;
  const GEN = { redline_rpm: generic.redline, idle_rpm: f0.fuel === 'diesel' ? 750 : 800, coolant_hot_c: generic.cool.hot, coolant_too_hot_c: generic.cool.tooHot, fuel: f0.fuel };
  for (const k of SPEC_KEYS) {
    const sk = 'spec.' + k;
    if (kept(sk)) { out.spec[k] = prev.spec[k]; out.sources[sk] = prev.sources[sk]; continue; }
    let v = e[k], src = specSrc || 'set-up';
    if ((v == null || v === '') && sib && sib.params.spec && sib.params.spec[k] != null) { v = sib.params.spec[k]; src = 'same engine: ' + sib.car.name; }
    if ((v == null || v === '') && GEN[k] != null) { v = GEN[k]; src = 'generic ' + (f0.fuel === 'diesel' ? 'diesel' : 'petrol'); }
    if (v == null || v === '') continue;
    out.spec[k] = v; out.sources[sk] = src;
  }
  const f = carFeatures(car, out.spec), L = out.learned;
  for (const rule of kb) {
    const id = rule.id, pr = prev && prev.rules && prev.rules[id], why = ruleApplies(rule, f);
    const r = { on: !why && rule.enabled_default !== false, v: {} };
    if (why) r.why = why;
    if (kept(id + '.on') && pr) { r.on = pr.on; out.sources[id + '.on'] = prev.sources[id + '.on']; }
    for (const p of rule.params || []) {
      const pk = id + '.' + p.key;
      if (kept(pk) && pr && pr.v && p.key in pr.v) { r.v[p.key] = pr.v[p.key]; out.sources[pk] = prev.sources[pk]; continue; }
      const sibOwn = sib && sib.params.sources && /^own/.test(sib.params.sources[pk] || '');   // the other car's own-drive values stay with that car
      const sv = !sibOwn && sib && sib.params.rules && sib.params.rules[id] && sib.params.rules[id].v ? sib.params.rules[id].v[p.key] : null;
      let v, src;
      if (sv != null) { v = sv; src = 'same engine: ' + sib.car.name; }
      else if (p.spec && out.spec[p.spec] != null && out.spec[p.spec] !== '') { v = +out.spec[p.spec]; src = out.sources['spec.' + p.spec]; }
      else { v = f.fuel === 'diesel' && p.diesel != null ? p.diesel : p.default; src = 'knowledge base'; }
      r.v[p.key] = v; out.sources[pk] = src;
    }
    // the car's own drives: only to stop false alarms, inside safe bounds
    if (id === 'coolant' && L.coolant_normal_c != null && !kept('coolant.hot_c') && r.v.too_hot_c != null) {
      const cand = Math.min(Math.round(L.coolant_normal_c + 4), r.v.too_hot_c - 2);
      if (cand > r.v.hot_c) { r.v.hot_c = cand; out.sources['coolant.hot_c'] = 'own drives'; }
    }
    if (id === 'fuel_mixture' && L.trim_baseline != null && !kept('fuel_mixture.baseline_pct')) {
      r.v.baseline_pct = Math.max(-8, Math.min(8, Math.round(L.trim_baseline * 10) / 10)); out.sources['fuel_mixture.baseline_pct'] = 'own drives';
    }
    out.rules[id] = r;
  }
  return out;
}
const specStampOf = c => { const e = c && c.details && c.details.engine; return e ? String(e.looked_up_at || (e.edited && e.edited.at) || e.worked_out || 'set-up') : 'none'; };
const learnedStamp = L => JSON.stringify([L && L.coolant_normal_c, L && L.trim_baseline]);
/* A checked car in the fleet with the same engine, for a car being generated. */
async function siblingsFor(car, cars) {
  const k = engKey(car); if (!k) return [];
  const others = (cars || []).filter(c => c.id !== car.id && sameEngineCode(engKey(c), k)); if (!others.length) return [];
  const r = await SB.from('car_params').select('car_id, spec, rules, sources, reviewed_at').in('car_id', others.map(c => c.id)).not('reviewed_at', 'is', null);
  return r.error ? [] : r.data.sort((a, b) => Date.parse(b.reviewed_at) - Date.parse(a.reviewed_at)).map(p => ({ car: others.find(c => c.id === p.car_id), params: p }));
}
/* Make sure the car has a current parameter set: generate it if missing, or if its spec, the knowledge base or what
   its drives taught us changed (values edited by hand are kept). Returns the set. */
async function ensureParams(car, opt = {}) {
  if (!USER || !car || !/^[0-9a-f-]{36}$/.test(car.id || '')) return null;
  await loadKB();
  let prev = opt.prev !== undefined ? opt.prev : PARAMS[car.id];
  if (prev === undefined) { const r = await SB.from('car_params').select('*').eq('car_id', car.id).maybeSingle(); if (r.error) return null; prev = r.data; }
  const learned = opt.drives ? learnFrom(opt.drives) : (prev && prev.learned) || {};
  const stale = !prev || prev.kb_stamp !== kbStamp() || prev.spec_stamp !== specStampOf(car) || learnedStamp(prev.learned) !== learnedStamp(learned) || opt.force;
  if (!stale && !opt.edited) { PARAMS[car.id] = prev; return prev; }
  const base = opt.edited || prev;
  const g = generateParams(car, base, { learned, siblings: await siblingsFor(car, opt.cars) });
  const row = { car_id: car.id, version: ((prev && prev.version) || 0) + 1, kb_stamp: kbStamp(), spec_stamp: specStampOf(car), ...g,
    reviewed_by: prev ? prev.reviewed_by : null, reviewed_at: prev ? prev.reviewed_at : null,
    generated_at: new Date().toISOString(), updated_at: new Date().toISOString(), updated_by: opt.by || 'generated automatically' };
  if (opt.reviewed) { row.reviewed_by = opt.reviewed.by; row.reviewed_at = opt.reviewed.at; }
  const r = await SB.from('car_params').upsert(row).select().single();
  if (r.error) { console.error('car_params', r.error); return prev || null; }
  PARAMS[car.id] = r.data; return r.data;
}
async function loadParams(cars) {
  if (!USER || !cars || !cars.length) return;
  const ids = cars.map(c => c.id).filter(id => /^[0-9a-f-]{36}$/.test(id));
  if (!ids.length) return;
  const r = await SB.from('car_params').select('*').in('car_id', ids);
  if (!r.error) for (const p of r.data) PARAMS[p.car_id] = p;
}
/* The gauges and alert limits of a car, from its parameter set. */
function profileFromParams(car, prm) {
  const e = (car.details && car.details.engine) || {};
  const p = profileFromSpec({ ...e, ...prm.spec, maker_readings: e.maker_readings, dtc_meanings: e.dtc_meanings, weak_points: e.weak_points });
  const R = prm.rules || {}, v = (id, k) => (R[id] && R[id].v && R[id].v[k] != null) ? +R[id].v[k] : null;
  if (v('coolant', 'hot_c') != null) p.cool = { hot: v('coolant', 'hot_c'), tooHot: v('coolant', 'too_hot_c') ?? p.cool.tooHot };
  if (v('oil_temp', 'hot_c') != null) p.oil = { hot: v('oil_temp', 'hot_c'), tooHot: v('oil_temp', 'too_hot_c') ?? v('oil_temp', 'hot_c') + 10 };
  if (v('red_zone', 'margin_rpm') != null) p.zones.warn = r100(p.redline - v('red_zone', 'margin_rpm'));
  if (p.zones.high >= p.zones.warn) p.zones.high = r100((p.zones.low + p.zones.warn) / 2);
  p.lugRpm = v('lugging', 'below_rpm') ?? p.lugRpm; p.intakeHot = v('hot_intake', 'hot_c') ?? p.intakeHot;
  p.boostMax = v('over_boost', 'max_kpa') ?? p.boostMax; p.boostMinFull = v('low_boost', 'min_kpa') ?? p.boostMinFull;
  p.rules = R; p.paramsVersion = prm.version;
  return p;
}
const profKey = c => (c && PROFILES['car:' + c.id]) ? 'car:' + c.id : (c ? c.profile : 'petrol');
"""

def common(s):
    s = rep(s, "/* Diesel power from engine load:", COMMON.replace('__KB__', json.dumps(KB, ensure_ascii=False)) + "\n/* Diesel power from engine load:")
    # a car's profile comes from its parameter set when it has one
    s = rep(s, "function registerCarProfile(car) {\n  const e = car && car.details && car.details.engine; if (!e) return false;",
               "function registerCarProfile(car) {\n  if (car && PARAMS[car.id]) { PROFILES['car:' + car.id] = profileFromParams(car, PARAMS[car.id]); return true; }\n  const e = car && car.details && car.details.engine; if (!e) return false;")
    return s

def phone(s):
    s = rep(s, "    if (!r.error) SRV_CARS = r.data; else logLine('Couldn’t load cars: ' + r.error.message);\n",
               "    if (!r.error) SRV_CARS = r.data; else logLine('Couldn’t load cars: ' + r.error.message);\n    try { await loadParams(SRV_CARS); } catch {}\n")
    s = rep(s, "if (c && PROFILES[c.profile]) setProfile(c.profile, true); } }\n    const f = await SB.from('fleet_members')",
               "if (c && PROFILES[profKey(c)]) setProfile(profKey(c), true); } }\n    const f = await SB.from('fleet_members')")
    # onboarding: the parameter set is made with the spec (or without it, from the knowledge base, until the spec arrives)
    s = rep(s, "async function lookupSpec(carId) {\n",
               "/* The car's parameter set: made or brought up to date, then used for this drive's gauges. */\n"
               "async function paramsFor(carId) {\n"
               "  const c = SRV_CARS.find(x => x.id === carId); if (!c) return;\n"
               "  try { const p = await ensureParams(c, { cars: SRV_CARS }); if (p) { registerCarProfile(c); refreshProfileOptions(); if (REC.extra.carId === carId) setProfile(profKey(c), true); } }\n"
               "  catch (e) { logLine('Couldn’t set up the car’s parameters: ' + (e.message || e)); }\n"
               "}\n"
               "async function lookupSpec(carId) {\n")
    s = rep(s, "    await loadCars();\n    if (REC.extra.carId === carId) { const c = SRV_CARS.find(x => x.id === carId); if (c && PROFILES[c.profile]) setProfile(c.profile, true);",
               "    await loadCars(); await paramsFor(carId);\n    if (REC.extra.carId === carId) { const c = SRV_CARS.find(x => x.id === carId); if (c && PROFILES[profKey(c)]) setProfile(profKey(c), true);")
    s = rep(s, "  loadCars().then(() => testMaker(car.id)).catch(() => {}); pump();",
               "  loadCars().then(() => paramsFor(car.id)).then(() => testMaker(car.id)).catch(() => {}); pump();")
    s = rep(s, "    showMsg('Saved <b>' + esc(patch.name) + '</b>.', 'ok');\n",
               "    showMsg('Saved <b>' + esc(patch.name) + '</b>.', 'ok');\n    paramsFor(car.id);\n")
    return s

EDITOR = r"""/* =====================================================================
   The car's parameters: figures and every alert rule, with where each value came from. Saving re-judges all drives.
   ===================================================================== */
const PE = { open: false, busy: false };
const SPEC_EDIT = [['redline_rpm', 'Redline', 'rpm'], ['idle_rpm', 'Idle', 'rpm'], ['torque_rpm_low', 'Max torque from', 'rpm'], ['torque_rpm_high', 'Max torque to', 'rpm'],
  ['torque_nm', 'Max torque', 'Nm'], ['power_kw', 'Power', 'kW'], ['power_rpm', 'Power at', 'rpm']];
const CAT_NAMES = { engine: 'Engine', cooling: 'Cooling', boost: 'Boost', fuel: 'Fuel', exhaust: 'Exhaust', electrical: 'Electrical', driving: 'Driving', faults: 'Fault codes', data: 'Recording' };
const srcTag = s => s ? '<span class="psrc' + (/^edited/.test(s) ? ' ed' : /^own/.test(s) ? ' own' : '') + '">' + escH(s) + '</span>' : '';
function renderParams() {
  const box = $('carParams'); if (!box) return;
  if (!CAR || STORE.kind !== 'server') { box.innerHTML = ''; return; }
  const prm = PARAMS[CAR.id];
  if (!prm) { box.innerHTML = '<div class="hint" style="margin-top:8px">Setting up this car’s parameters…</div>'; return; }
  const src = prm.sources || {}, nEd = Object.values(src).filter(x => /^edited/.test(x)).length, nOn = Object.values(prm.rules || {}).filter(r => r.on).length;
  let h = '<div class="phead"><button class="sm" id="peToggle">' + (PE.open ? 'Close parameters' : 'Parameters') + '</button>' +
    '<span class="hint">v' + prm.version + ' · ' + nOn + ' alert rules on' + (nEd ? ' · ' + nEd + ' edited' : '') + (prm.reviewed_at ? ' · checked' : '') + '</span></div>';
  if (PE.open) {
    h += '<div class="hint" style="margin:6px 0">Each value shows where it came from. Changes apply to every drive of this car, old ones included. Clear a box to go back to the generated value.</div>';
    h += '<details open><summary>Car figures</summary><div class="pgrid">' + SPEC_EDIT.map(([k, l, u]) =>
      '<label for="ps_' + k + '">' + l + ' <span class="hint">' + u + '</span>' + srcTag(src['spec.' + k]) + '</label><input id="ps_' + k + '" data-k="spec.' + k + '" type="number" value="' + (prm.spec[k] ?? '') + '">').join('') +
      '<label for="ps_fuel">Fuel' + srcTag(src['spec.fuel']) + '</label><select id="ps_fuel" data-k="spec.fuel">' + ['petrol', 'diesel', 'electric'].map(x => '<option' + (prm.spec.fuel === x ? ' selected' : '') + '>' + x + '</option>').join('') + '</select>' +
      '<label for="ps_aspiration">Aspiration' + srcTag(src['spec.aspiration']) + '</label><select id="ps_aspiration" data-k="spec.aspiration"><option value=""></option>' + ['natural', 'turbo', 'supercharged'].map(x => '<option' + (prm.spec.aspiration === x ? ' selected' : '') + '>' + x + '</option>').join('') + '</select>' +
      '</div></details>';
    const cats = [...new Set(KB.map(r => r.category))];
    for (const cat of cats) {
      h += '<details><summary>' + escH(CAT_NAMES[cat] || cat) + ' alerts</summary>';
      for (const rule of KB.filter(r => r.category === cat)) {
        const r = (prm.rules || {})[rule.id] || { on: false, v: {} };
        h += '<div class="prule' + (r.on ? '' : ' off') + '"><label class="ptitle"><input type="checkbox" data-k="' + rule.id + '.on"' + (r.on ? ' checked' : '') + '> ' + escH(rule.title) + srcTag(src[rule.id + '.on']) + '</label>' +
          '<div class="hint">' + escH(rule.description) + (r.why ? ' <i>(' + escH(r.why) + ')</i>' : '') + '</div>';
        if ((rule.params || []).length) h += '<div class="pgrid">' + rule.params.map(p => '<label>' + escH(p.label) + ' <span class="hint">' + escH(p.unit || '') + '</span>' + srcTag(src[rule.id + '.' + p.key]) + '</label>' +
          '<input type="number" step="' + (p.step || 1) + '" data-k="' + rule.id + '.' + p.key + '" value="' + (r.v[p.key] ?? '') + '">').join('') + '</div>';
        h += '</div>';
      }
      h += '</details>';
    }
    h += '<div class="btns"><button class="sm primary" id="peSave">Save</button><button class="sm" id="peRegen" title="Build the set again from the spec, the same-engine cars and the knowledge base; your edits stay">Regenerate</button>' +
      '<button class="sm" id="peReset" title="Drop every hand edit and regenerate">Reset all edits</button></div>';
  }
  box.innerHTML = h;
  $('peToggle').onclick = () => { PE.open = !PE.open; renderParams(); };
  if (!PE.open) return;
  $('peSave').onclick = () => saveParamsEdits();
  $('peRegen').onclick = () => applyParamsChange(prm => ensureParams(CAR, { prev: prm, force: true, cars: CARS, drives: DRIVES, by: USER.email + ' (regenerated)' }));
  $('peReset').onclick = () => { if (confirm('Drop every value edited by hand for this car and regenerate?')) applyParamsChange(prm => { const clean = { ...prm, sources: Object.fromEntries(Object.entries(prm.sources || {}).filter(([, v]) => !/^edited/.test(v))) };
    return ensureParams(CAR, { prev: prm, edited: clean, cars: CARS, drives: DRIVES, by: USER.email + ' (edits reset)' }); }); };
}
/* Read the editor: changed values become 'edited by', cleared boxes go back to generated values. */
function saveParamsEdits() {
  const prm = PARAMS[CAR.id], ed = JSON.parse(JSON.stringify(prm)), tag = 'edited by ' + USER.email + ' · ' + new Date().toLocaleDateString('en-AU', { day: 'numeric', month: 'short' });
  for (const el of document.querySelectorAll('#carParams [data-k]')) {
    const k = el.dataset.k, [a, b] = k.split('.');
    if (a === 'spec') {
      const cur = ed.spec[b] ?? '', nv = el.tagName === 'SELECT' ? el.value : el.value === '' ? '' : +el.value;
      if (nv === '' && el.tagName !== 'SELECT') { if (/^edited/.test(ed.sources[k] || '')) delete ed.sources[k]; continue; }
      if (String(nv) !== String(cur)) { ed.spec[b] = nv === '' ? null : nv; ed.sources[k] = tag; }
    } else if (b === 'on') {
      if (!!el.checked !== !!(ed.rules[a] && ed.rules[a].on)) { ed.rules[a] = { ...(ed.rules[a] || { v: {} }), on: el.checked }; ed.sources[k] = tag; }
    } else {
      const cur = ed.rules[a] && ed.rules[a].v ? ed.rules[a].v[b] : null;
      if (el.value === '') { if (/^edited/.test(ed.sources[k] || '')) delete ed.sources[k]; continue; }
      if (+el.value !== cur) { ed.rules[a] = ed.rules[a] || { on: true, v: {} }; ed.rules[a].v = { ...(ed.rules[a].v || {}), [b]: +el.value }; ed.sources[k] = tag; }
    }
  }
  applyParamsChange(() => ensureParams(CAR, { prev: prm, edited: ed, cars: CARS, drives: DRIVES, by: USER.email }));
}
/* Save, then use the new set: gauges, panels and every alert of the open drive. */
async function applyParamsChange(fn) {
  if (PE.busy) return; PE.busy = true;
  try {
    const before = PARAMS[CAR.id], p = await fn(before);
    if (!p || p === before) throw new Error('nothing was saved');
    registerCarProfile(CAR); refreshProfileOptions(); setProfile(profKey(CAR), true); syncXch(); await renderCar();
    if (RP.driveId && !RP.playing) { const vt = RP.vt; await openDrive(RP.driveId); rpSeek(vt); }
    else if (RP.ev && RP.ev.length) { RP.alerts = findAlerts(); RP.selAlert = null; renderAlerts(); applyView(); }   // a drive opened from a file
    deskMsg('Parameters saved (version ' + p.version + '). Every drive of this car now uses them.'); setTimeout(() => deskMsg(''), 4000);
  } catch (e) { deskMsg('Couldn’t save the parameters: ' + (e.message || e), true); }
  PE.busy = false;
}
/* Every car on the server has a current parameter set: made when missing, brought up to date when stale. */
let paramsRun = null;
async function ensureAllParams() {
  if (STORE.kind !== 'server') return;
  if (paramsRun) return paramsRun;
  paramsRun = (async () => {
    await loadKB(); await loadParams(CARS);
    let sums = [];
    try { const r = await SB.from('drives').select('car_id, summary').in('car_id', CARS.map(c => c.id)); if (!r.error) sums = r.data; } catch {}
    for (const c of CARS) {
      try { await ensureParams(c, { cars: CARS, drives: sums.filter(d => d.car_id === c.id) }); } catch (e) { console.error(e); }
      registerCarProfile(c);
    }
    refreshProfileOptions();
    if (CAR) { setProfile(profKey(CAR), true); syncXch(); renderParams(); }
  })();
  try { await paramsRun; } finally { paramsRun = null; }
}
"""

CSS = """
#carParams { margin-top: 10px; font-size: 12px; }
#carParams .phead { display: flex; gap: 8px; align-items: center; }
#carParams details { margin-top: 6px; } #carParams summary { cursor: pointer; color: var(--text-2, #C3CAD3); }
#carParams .pgrid { display: grid; grid-template-columns: 1fr 78px; gap: 3px 8px; margin: 4px 0 2px; align-items: center; }
#carParams input[type=number], #carParams select { width: 100%; box-sizing: border-box; background: #12161B; color: inherit; border: 1px solid #2A3139; border-radius: 4px; padding: 2px 4px; font: inherit; }
#carParams .prule { padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,.06); } #carParams .prule.off .pgrid { opacity: .5; }
#carParams .ptitle { font-weight: 600; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
#carParams .psrc { display: inline-block; margin-left: 6px; font-size: 10px; font-weight: 400; color: var(--text-4, #8A949F); } #carParams .psrc.ed { color: var(--warning); } #carParams .psrc.own { color: var(--good); }
#carParams .btns { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
"""

FIND_ALERTS = r"""function findAlerts() {
  const H = RP.H, out = [], sec = p => (p[0] - RP.base) / 1000;
  const episodes = (pts, test, gap = 3) => {
    const eps = []; let cur = null;
    for (const p of pts) {
      if (test(p)) { const s = sec(p); if (cur && s - cur.b <= gap) { cur.b = s; cur.pts.push(p); } else { cur = { a: s, b: s, pts: [p] }; eps.push(cur); } }
    }
    return eps;
  };
  let RULE = '';
  const add = (eps, c, title, detail, minDur = 0) => eps.filter(e => e.b - e.a >= minDur).forEach(e => out.push({ a: e.a, b: e.b, c, title, detail: detail(e), rule: RULE }));
  const push = o => out.push({ ...o, rule: RULE });
  const maxOf = e => Math.max(...e.pts.map(p => p[1])), minOf = e => Math.min(...e.pts.map(p => p[1]));
  const dur = e => e.b > e.a ? ' for ' + Math.round(e.b - e.a) + ' s' : '';
  const at = (pts, t, maxAge = 12000) => { let lo = 0, hi = pts.length - 1, r = null; while (lo <= hi) { const m = (lo + hi) >> 1; if (pts[m][0] <= t) { r = pts[m]; lo = m + 1; } else hi = m - 1; } return r && t - r[0] <= maxAge ? r[1] : null; };
  const rpm = H.rpm || [], spd = H.speed || [], load = H.load || [], map = H.map || [], iat = H.iat || [], cool = H.coolant || [];
  /* This car's rule settings: from its parameter set, or (no set: signed out, or a file) the knowledge base defaults */
  const SPECV = { coolant_hot_c: P.cool && P.cool.hot, coolant_too_hot_c: P.cool && P.cool.tooHot, oil_hot_c: P.oil && P.oil.hot, oil_too_hot_c: P.oil && P.oil.tooHot,
    lug_rpm: P.lugRpm, intake_hot_c: P.intakeHot, boost_max_kpa: P.boostMax, boost_min_full_load_kpa: P.boostMinFull };
  const feat = { fuel: P.fuel === 'electric' ? 'electric' : P.fuel, turbo: P.aspiration ? P.aspiration !== 'natural' : map.some(p => p[1] > 135), engine: P.fuel !== 'electric' };
  const R = id => {
    RULE = id;
    const r = P.rules && P.rules[id]; if (r) return r.on ? (r.v || {}) : null;
    const k = KB.find(x => x.id === id) || KB_LOCAL.find(x => x.id === id); if (!k) return {};
    if (ruleApplies(k, feat)) return null;
    const v = {}; for (const p of k.params || []) v[p.key] = p.spec && SPECV[p.spec] != null ? SPECV[p.spec] : feat.fuel === 'diesel' && p.diesel != null ? p.diesel : p.default;
    return v;
  };
  let q;
  if ((q = R('red_zone'))) add(episodes(rpm, p => p[1] >= P.zones.warn), C.red, 'Revs in the red zone', e => 'up to ' + fmt0(maxOf(e)) + ' rpm' + dur(e));
  if ((q = R('coolant'))) {
    add(episodes(cool, p => p[1] >= q.too_hot_c), C.red, 'Coolant too hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e));
    add(episodes(cool, p => p[1] >= q.hot_c && p[1] < q.too_hot_c, 10), C.yellow, 'Coolant hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e), q.min_s || 0);
  }
  const oilH = H.oil && H.oil.length ? H.oil : (P.maker || []).filter(m => /oil/.test(m.key) && /temp/.test(m.key)).map(m => H[m.k]).find(a => a && a.length) || [];
  if ((q = R('oil_temp'))) {
    add(episodes(oilH, p => p[1] >= q.too_hot_c, 30), C.red, 'Oil too hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e));
    add(episodes(oilH, p => p[1] >= q.hot_c && p[1] < q.too_hot_c, 30), C.yellow, 'Oil hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e));
  }
  if ((q = R('maker_limits'))) for (const m of P.maker || []) {
    if (/oil/.test(m.key) && /temp/.test(m.key) && !(H.oil && H.oil.length)) continue;   // judged as oil temperature above
    const pts = H[m.k] || [], u = m.unit ? ' ' + m.unit : '', hot = m.hot != null ? +m.hot : null, too = m.too_hot != null ? +m.too_hot : null;
    if (too != null) add(episodes(pts, p => p[1] >= too, 30), C.red, m.name + ' too high', e => 'up to ' + (+maxOf(e).toFixed(1)) + u + dur(e));
    if (hot != null) add(episodes(pts, p => p[1] >= hot && (too == null || p[1] < too), 30), C.yellow, m.name + ' high', e => 'up to ' + (+maxOf(e).toFixed(1)) + u + dur(e));
  }
  if ((q = R('battery'))) {
    const running = s => { const r = rpm.filter(p => Math.abs(sec(p) - s) < 5); return r.length && r.every(p => p[1] > 600); };
    add(episodes((H.battery || []).filter(p => running(sec(p))), p => p[1] < q.min_v, 30), C.yellow, 'Battery not charging', e => 'down to ' + minOf(e).toFixed(1) + ' V with the engine running' + dur(e), q.min_s);
  }
  const totTrim = (st, lt = []) => st.map(p => { let l = 0; for (let i = lt.length - 1; i >= 0; i--) if (lt[i][0] <= p[0]) { l = lt[i][1]; break; } return [p[0], p[1] + l]; });
  const tot1 = H.stft ? totTrim(H.stft, H.ltft) : null, tot2 = H.stft2 ? totTrim(H.stft2, H.ltft2) : null;
  if ((q = R('fuel_mixture'))) {
    const b0 = +q.baseline_pct || 0, lim = q.max_pct;
    for (const [tot, bank] of [[tot1, tot2 ? ' (bank 1)' : ''], [tot2, ' (bank 2)']]) if (tot)
      add(episodes(tot, p => Math.abs(p[1] - b0) > lim, 10), C.yellow, 'Fuel mixture off' + bank, e => 'total trim ' + (maxOf(e) - b0 > lim ? '+' + maxOf(e).toFixed(1) : minOf(e).toFixed(1)) + ' %' + (b0 ? ' (this car’s normal is ' + (b0 > 0 ? '+' : '') + b0 + ' %)' : '') + dur(e), q.min_s || 0);
  }
  if ((q = R('banks_differ')) && tot1 && tot2) {
    const diff = tot1.map(p => { const b = at(tot2, p[0], 15000), r = at(rpm, p[0], 15000), c = at(cool, p[0], 15000); return b == null || r == null || r < 900 || (c != null && c < 70) ? null : [p[0], p[1] - b]; }).filter(Boolean);
    add(episodes(diff, p => Math.abs(p[1]) >= q.diff_pct, 20), C.yellow, 'Engine banks running differently',
      e => { const m = Math.abs(maxOf(e)) > Math.abs(minOf(e)) ? maxOf(e) : minOf(e); return 'bank ' + (m > 0 ? 1 : 2) + ' up to ' + Math.abs(m).toFixed(1) + ' % leaner than bank ' + (m > 0 ? 2 : 1) + dur(e) + ': a vacuum leak, injector or sensor on that side'; }, q.min_s);
  }
  const baroK = (H.baro && H.baro.length) ? H.baro[H.baro.length >> 1][1] : 101;
  if ((q = R('lugging'))) add(episodes(rpm, p => p[1] > 500 && p[1] < q.below_rpm && (at(load, p[0]) ?? 0) >= q.load_pct && (at(spd, p[0], 3000) ?? 0) > 5, 3), C.yellow, 'Lugging the engine',
    e => 'full load below ' + fmt0(q.below_rpm) + ' rpm' + dur(e) + ': change down a gear', q.min_s);
  if ((q = R('low_boost'))) add(episodes(rpm, p => p[1] >= q.from_rpm && (at(load, p[0]) ?? 0) >= q.load_pct && (at(map, p[0]) ?? 999) < baroK + q.min_kpa, 4), C.yellow, 'Low boost at full load',
    e => 'boost under ' + fmt0(q.min_kpa) + ' kPa at full throttle' + dur(e) + ': check for a boost leak', q.min_s);
  if ((q = R('over_boost')) && q.max_kpa && baroK + q.max_kpa * (1 + q.over_pct / 100) < 250)
    add(episodes(map, p => p[1] - baroK > q.max_kpa * (1 + q.over_pct / 100), 10), C.red, 'Over-boost',
      e => 'up to ' + fmt0(maxOf(e) - baroK) + ' kPa boost, factory peak about ' + fmt0(q.max_kpa) + dur(e) + ': wastegate or boost control');
  if ((q = R('hot_intake'))) add(episodes(iat, p => p[1] >= q.hot_c && (at(load, p[0]) ?? 0) >= q.load_pct, 20), C.yellow, 'Hot intake air under load', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e), q.min_s || 0);
  if ((q = R('cold_work'))) add(episodes(rpm, p => (at(cool, p[0], 20000) ?? 99) < q.cold_c && (p[1] >= q.rpm || (at(load, p[0]) ?? 0) >= q.load_pct), 3), C.yellow, 'Worked hard while cold',
    e => 'coolant under ' + fmt0(q.cold_c) + ' °C, up to ' + fmt0(maxOf(e)) + ' rpm' + dur(e), q.min_s);
  if ((q = R('long_idle'))) add(episodes(rpm, p => p[1] > 400 && p[1] < 1100 && (at(spd, p[0], 3000) ?? 1) === 0, 15), C.blue, 'Long idle',
    e => Math.round((e.b - e.a) / 60) + ' min standing with the engine running', q.min_s);
  const qb = R('harsh_braking'), qa = R('hard_accel');
  if (qb || qa) {
    const harsh = [];
    for (let i = 1; i < spd.length; i++) {
      const dt = (spd[i][0] - spd[i - 1][0]) / 1000; if (dt <= 0 || dt > 2.5) continue;
      const r = (spd[i][1] - spd[i - 1][1]) / dt;
      if (Math.abs(r) > 40) continue;   // faster than any car can change speed: a glitch or a gap in the data
      if (qb && r <= -qb.kmh_s && spd[i - 1][1] > 20) harsh.push([spd[i][0], r, 'b']); else if (qa && r >= qa.kmh_s && r <= 25) harsh.push([spd[i][0], r, 'a']);
    }
    for (const k of ['b', 'a']) { RULE = k === 'b' ? 'harsh_braking' : 'hard_accel'; add(episodes(harsh.filter(h => h[2] === k), () => true, 3), C.yellow, k === 'b' ? 'Harsh braking' : 'Hard acceleration',
      e => (k === 'b' ? 'slowing at ' : 'gaining ') + Math.abs(k === 'b' ? minOf(e) : maxOf(e)).toFixed(0) + ' km/h per second'); }
  }
  if ((q = R('stopped_hot'))) for (let i = 1; i <= rpm.length; i++) {
    const prev = rpm[i - 1], next = rpm[i], stopped = prev[1] > 400 && (next ? next[1] < 300 || next[0] - prev[0] > 20000 : (at(spd, prev[0], 5000) ?? 1) === 0);
    if (!stopped) continue;
    const recent = load.filter(p => p[0] <= prev[0] && prev[0] - p[0] <= q.window_s * 1000);
    if (recent.length && recent.some(p => p[1] >= q.load_pct)) push({ a: sec(prev), b: sec(prev), c: C.yellow, title: 'Stopped straight after hard work', detail: 'heavy load in the last ' + fmt0(q.window_s) + ' s before switching off: idle 30–60 s first to cool the turbo' });
  }
  const cat = H.cat || [], rail = H.railbar || [], lam = H.lambda || [], ped = H.pedal || [], ped2 = H.pedal2 || [], lvl = H.fuel || [];
  RP.regens = 0;
  if ((q = R('dpf_regen'))) {
    const regens = episodes(cat, p => p[1] >= q.temp_c, 60).filter(e => e.b - e.a >= q.min_s);
    for (const e of regens) {
      const stopAfter = rpm.find(p => p[0] > e.pts[e.pts.length - 1][0] && p[1] < 300), dataEnd = RP.dur - e.b < 60;
      const cut = (stopAfter && sec(stopAfter) - e.b < 60) || (dataEnd && cat.length && cat[cat.length - 1][1] >= q.temp_c - 50);
      push({ a: e.a, b: e.b, c: cut ? C.yellow : C.blue, title: cut ? 'DPF regeneration interrupted' : 'DPF regeneration',
        detail: 'exhaust up to ' + fmt0(maxOf(e)) + ' °C for ' + Math.round((e.b - e.a) / 60 * 10) / 10 + ' min' + (cut ? ': the engine was switched off during the burn; let it finish (keep driving) next time' : '') });
    }
    RP.regens = regens.length;
  }
  if ((q = R('rail_low')) && rail.length) add(episodes(rpm, p => p[1] >= q.from_rpm && (at(load, p[0]) ?? 0) >= q.load_pct && (at(rail, p[0], 15000) ?? 9999) < q.min_bar, 10), C.yellow, 'Fuel rail pressure low under load', e => 'under ' + fmt0(q.min_bar) + ' bar at full load' + dur(e) + ': fuel filter, pump or pressure regulator', q.min_s);
  if ((q = R('rich_load')) && lam.length) add(episodes(lam, p => p[1] < q.lambda && (at(load, p[0]) ?? 0) >= q.load_pct, 20), C.yellow, 'Rich mixture under load (smoke)', e => 'lambda down to ' + minOf(e).toFixed(2) + dur(e) + ': air leak, turbo or injector issue');
  if ((q = R('pedal_sensors')) && ped.length > 20 && ped2.length > 20) {
    const pairs = ped.map(p => [p[0], p[1], at(ped2, p[0], 4000)]).filter(x => x[2] != null && x[1] > 10);
    if (pairs.length > 10) {
      const k = pairs.map(x => x[2] / x[1]).sort((a, b) => a - b)[pairs.length >> 1];
      add(episodes(ped.map(p => [p[0], Math.abs((at(ped2, p[0], 4000) ?? p[1] * k) - p[1] * k)]), p => p[1] > q.diff_pct, 5), C.red, 'Accelerator pedal sensors disagree', e => 'the two sensors differ by up to ' + fmt0(maxOf(e)) + ' %: have the pedal checked', q.min_s);
    }
  }
  if ((q = R('fuel_level'))) {
    for (let i = 1; i < lvl.length; i++) if (lvl[i][1] - lvl[i - 1][1] >= q.refuel_pct && lvl[i][0] - lvl[i - 1][0] < 600000) push({ a: sec(lvl[i]), b: sec(lvl[i]), c: C.blue, title: 'Refuelled', detail: 'fuel level ' + fmt0(lvl[i - 1][1]) + ' → ' + fmt0(lvl[i][1]) + ' %' });
    if (lvl.length) { const prev = (typeof DRIVES !== 'undefined' ? DRIVES : []).filter(d => d.t0 < RP.t0 && d.summary && d.summary.fuelEnd != null).sort((a, b) => b.t0 - a.t0)[0];
      if (prev && prev.summary.fuelEnd - lvl[0][1] >= q.drop_pct) push({ a: 0, b: 0, c: C.red, title: 'Fuel level dropped while parked', detail: fmt0(prev.summary.fuelEnd) + ' % at the end of the last drive, ' + fmt0(lvl[0][1]) + ' % now' });
      else if (prev && lvl[0][1] - prev.summary.fuelEnd >= q.refuel_pct) push({ a: 0, b: 0, c: C.blue, title: 'Refuelled since the last drive', detail: fmt0(prev.summary.fuelEnd) + ' → ' + fmt0(lvl[0][1]) + ' %' }); }
  }
  if ((q = R('boost_range'))) { const top = map.find(p => p[1] >= 254); if (top) push({ a: sec(top), b: sec(top), c: C.blue, title: 'Boost above the reading’s range', detail: 'the standard boost reading tops out at 255 kPa (about 1.5 bar boost); real boost was higher' }); }
  if ((q = R('fault_codes'))) {
    const dpn = RP.rec.find(r => /^ATDPN$/i.test(String(r.a).trim()) && r.b), isCan = dpn ? /[6-9]\s*$/.test(String(dpn.b).trim()) : null;
    const seenCodes = new Set();
    for (const r of RP.rec) {
      const m = String(r.a).trim().toUpperCase(); if (!['03', '07', '0A'].includes(m) || !r.b) continue;
      const tag = (0x40 + parseInt(m, 16)).toString(16).toUpperCase(), codes = [];
      for (let f of Elm.frames(Elm.hex(String(r.b).split('|')))) {
        if (!f.startsWith(tag)) continue; f = f.slice(2);
        if (isCan === true || (isCan == null && (f.length / 2) % 2 === 1)) f = f.slice(2);
        for (let i = 0; i + 4 <= f.length; i += 4) { const c = dtcFrom(parseInt(f.slice(i, i + 2), 16), parseInt(f.slice(i + 2, i + 4), 16)); if (c && !codes.includes(c)) codes.push(c); }
      }
      const kind = { '03': 'stored', '07': 'pending', '0A': 'permanent' }[m];
      for (const c of codes) {
        if (seenCodes.has(kind + c)) continue; seenCodes.add(kind + c);
        push({ a: r.s, b: r.s, c: kind === 'pending' ? C.yellow : C.red, title: 'Fault code ' + c + ' (' + kind + ')', detail: (DTC_TEXT[c] || (P.dtc && P.dtc[c] ? P.dtc[c] + ' (maker code)' : 'not in our code list')) + ', read when connecting · <a href="https://www.google.com/search?q=' + c + '+fault+code" target="_blank" rel="noopener" style="color:var(--series-1)">look up</a>' });
      }
    }
  }
  if ((q = R('mil_distance'))) { const mil = (H.distmil || []).find(p => p[1] > 0);
    if (mil) push({ a: sec(mil), b: sec(mil), c: C.blue, title: 'Driven ' + fmt0(mil[1]) + ' km with the warning light on', detail: 'since the fault codes were last cleared' + ((H.distclr || []).length ? ' (' + fmt0(H.distclr[H.distclr.length - 1][1]) + ' km ago)' : '') }); }
  if ((q = R('data_gap'))) for (let i = 1; i < RP.ev.length; i++) { const g = RP.ev[i].s - RP.ev[i - 1].s; if (g > q.gap_s) push({ a: RP.ev[i - 1].s, b: RP.ev[i].s, c: C.t4, title: 'No data for ' + Math.round(g) + ' s', detail: 'adapter dropout, or the engine was off' }); }
  return out.sort((x, y) => x.a - y.a);
}
"""

def analysis_html(html):
    html = rep(html, "#carReview { margin: 8px 0 4px;", CSS.strip() + "\n#carReview { margin: 8px 0 4px;")
    html = rep(html, '        <div id="carSpec"></div>', '        <div id="carSpec"></div>\n        <div id="carParams"></div>')
    return html

def analysis(s):
    # alerts read the car's parameter set
    i = s.index('function findAlerts() {'); j = s.index('\nfunction ', i + 20)
    s = s[:i] + FIND_ALERTS.rstrip('\n') + s[j:]
    s = rep(s, "function renderSpec() {", EDITOR + "function renderSpec() {", 1) if s.count("function renderSpec() {") == 1 else s
    # the old 'Edit limits' button is replaced by the Parameters panel
    s = rep(s, "'<div class=\"btns\"><button class=\"sm\" id=\"specEditBtn\">' + (SPEC.editing ? 'Cancel' : 'Edit limits') + '</button>' +", "'<div class=\"btns\">' +")
    s = rep(s, "  $('specEditBtn').onclick = () => { SPEC.editing = !SPEC.editing; renderSpec(); };\n", "")
    s = rep(s, "  renderSpec(); renderReview();\n}", "  renderSpec(); renderReview(); renderParams();\n}")
    # which profile a car uses: its parameter set's
    s = rep(s, "  setProfile(CAR.profile, true); syncXch(); await renderCar(); RP.driveId = null; await renderDrives();",
               "  setProfile(profKey(CAR), true); syncXch(); await renderCar(); RP.driveId = null; await renderDrives();")
    s = rep(s, "    CAR = c; setProfile(c.profile, true); syncXch(); await renderCar();",
               "    CAR = c; await ensureParams(c, { cars: CARS, drives: DRIVES }).catch(() => null); registerCarProfile(c); setProfile(profKey(c), true); syncXch(); await renderCar();")
    # start-up and the 30-second car check: every car has its set
    s = rep(s, "    CARS = await STORE.cars();\n    if (!CARS.length) {", "    CARS = await STORE.cars();\n    if (STORE.kind === 'server') { await loadParams(CARS); for (const c of CARS) registerCarProfile(c); }\n    if (!CARS.length) {")
    s = rep(s, "    offerCopy(); specQueue();\n", "    offerCopy(); ensureAllParams().then(specQueue);\n")
    s = rep(s, "    renderReview(); specQueue();\n  } catch (e) { console.error(e); }\n}, 30000);",
               "    if (CARS.some(c => !PARAMS[c.id])) await ensureAllParams();\n    renderReview(); specQueue();\n  } catch (e) { console.error(e); }\n}, 30000);")
    # 'Mark checked' also marks the parameter set checked: it becomes the template for cars with the same engine
    s = rep(s, "  const ok = $('specOk'); if (ok) ok.onclick = () => saveSpec(CAR.id, x => ({ ...x, reviewed: { by: USER.email, at: new Date().toISOString() } }));",
               "  const ok = $('specOk'); if (ok) ok.onclick = async () => { const rv = { by: USER.email, at: new Date().toISOString() };\n"
               "    if (PARAMS[CAR.id]) await ensureParams(CAR, { prev: PARAMS[CAR.id], edited: PARAMS[CAR.id], reviewed: rv, cars: CARS, by: USER.email + ' (checked)' }).catch(() => null);\n"
               "    saveSpec(CAR.id, x => ({ ...x, reviewed: rv })); };")
    return s
