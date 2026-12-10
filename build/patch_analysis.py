# Analysis app: each car's own profile drives the graphs, extra panels (oil, maker readings) and the alert rules;
# the Car section shows the spec, lets the team correct it, and lists new cars to check. Specs are looked up on the
# server automatically for any car without a version-2 spec.
from patch_phone import rep

CSS = """
#carSpec { margin-top: 8px; font-size: 12px; line-height: 1.45; }
#carSpec .conf { display: inline-block; padding: 0 6px; border-radius: 8px; font-size: 11px; font-weight: 600; margin-left: 4px; }
#carSpec .conf.high { background: rgba(80,200,120,.18); color: var(--good); } #carSpec .conf.medium { background: rgba(255,200,80,.18); color: var(--warning); } #carSpec .conf.low { background: rgba(255,110,90,.2); color: var(--critical); }
#carSpec details { margin-top: 6px; } #carSpec summary { cursor: pointer; color: var(--text-2, #C3CAD3); }
#carSpec ul { margin: 4px 0 0 16px; padding: 0; } #carSpec li { margin: 2px 0; }
#carSpec .btns { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
#carSpec .note { color: var(--warning); margin-top: 4px; }
#specEdit { display: grid; grid-template-columns: 1fr 90px; gap: 4px 8px; margin-top: 8px; align-items: center; }
#specEdit input, #specEdit select { width: 100%; box-sizing: border-box; background: #12161B; color: inherit; border: 1px solid #2A3139; border-radius: 4px; padding: 2px 4px; font: inherit; }
#carReview { margin: 8px 0 4px; font-size: 12px; } #carReview h4 { margin: 0 0 4px; }
#carReview .rv { display: flex; flex-direction: column; padding: 4px 6px; border-radius: 4px; cursor: pointer; align-items: baseline; }
#carReview .rv:hover { background: rgba(255,255,255,.05); } #carReview .rv.sel { background: rgba(255,255,255,.08); }
#carReview .rv b { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } #carReview .rv span { color: var(--text-4, #8A949F); }
"""

def patch_analysis_html(html):
    html = rep(html, ".side.xch.off { display: none; }", ".side.xch.off { display: none; }" + CSS)
    html = rep(html, '<div id="carInfo" class="hint" style="margin-top:6px"></div>',
                     '<div id="carInfo" class="hint" style="margin-top:6px"></div>\n        <div id="carSpec"></div>')
    html = rep(html, '    <div class="dhead"><h4>Drives', '    <div id="carReview" class="hidden"></div>\n    <div class="dhead"><h4>Drives')
    return html

def patch_analysis(s):
    # ---- maker readings in the raw log ----
    s = rep(s, "    else if (c === 'ATRV') {",
               "    else if (/^2[12][0-9A-F]{2,4}$/.test(c) && P.maker && P.maker.length) {   // a maker-specific reading from the car's spec\n"
               "      const m = P.maker.find(x => x.request === c), b = m ? makerBytes(m, (resp || '').split('|').map(l => l.replace(/\\s/g, '').toUpperCase())) : null, v = b ? m.f(b) : null;\n"
               "      if (v != null) { ev.push({ t, k: m.k, v }); dec = m.name + ' ' + (+v.toFixed(2)) + (m.unit ? ' ' + m.unit : ''); }\n"
               "    }\n    else if (c === 'ATRV') {")
    # ---- extra panels: zones and visibility from the car's profile ----
    s = rep(s, "  { id: 'Boost', key: 'boost', unit: 'kPa', Z: { low: 20, high: 90, warn: 160 }, max: () => 200, min: 0,",
               "  { id: 'Boost', key: 'boost', unit: 'kPa', Z: () => P.boostMax ? { low: 20, high: Math.round(P.boostMax * 0.5), warn: Math.round(P.boostMax * 1.12) } : { low: 20, high: 90, warn: 160 },\n"
               "    max: () => P.boostMax ? Math.max(100, Math.ceil(P.boostMax * 1.3 / 20) * 20) : 200, hide: () => P.aspiration === 'natural', min: 0,")
    s = rep(s, "    const off = !pts.length; if (panel.classList.contains('off') !== off) panel.classList.toggle('off', off);\n    if (off) continue;\n    drawLine('c' + x.id, pts, now, x.Z, x.max(), null, null, typeof x.min === 'function' ? x.min() : x.min);",
               "    const off = !pts.length || !!(x.hide && x.hide()); if (panel.classList.contains('off') !== off) panel.classList.toggle('off', off);\n    if (off) continue;\n    const Z = typeof x.Z === 'function' ? x.Z() : x.Z;\n    drawLine('c' + x.id, pts, now, Z, x.max(), null, null, typeof x.min === 'function' ? x.min() : x.min);")
    s = rep(s, "$('v' + x.id + 'Box').style.color = v != null ? zoneIn(v, x.Z) : C.text;", "$('v' + x.id + 'Box').style.color = v != null ? zoneIn(v, Z) : C.text;")
    s = rep(s, "cCat: S.hist.cat, cLam: S.hist.lambda }[id];", "cCat: S.hist.cat, cLam: S.hist.lambda }[id] ?? (XCH.find(x => x.dyn && 'c' + x.id === id) ? S.hist[XCH.find(x => 'c' + x.id === id).key] : null);")
    s = rep(s, "  RP.alerts = findAlerts(); RP.selAlert = null; renderAlerts();\n  applyView();",
               "  for (const x of XCH) if (x.dyn) RP.FULL['c' + x.id] = (S.hist[x.key] || []).slice();\n  RP.alerts = findAlerts(); RP.selAlert = null; renderAlerts();\n  applyView();")
    # ---- alert rules from the spec ----
    s = rep(s, "  add(episodes(H.coolant || [], p => p[1] >= P.cool.hot && p[1] < P.cool.tooHot, 10), C.yellow, 'Coolant hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e));\n",
               "  add(episodes(H.coolant || [], p => p[1] >= P.cool.hot && p[1] < P.cool.tooHot, 10), C.yellow, 'Coolant hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e));\n"
               "  // oil temperature (standard reading, or a maker reading with 'oil' in its key) against this engine's limits\n"
               "  { const oil = H.oil && H.oil.length ? H.oil : (P.maker || []).filter(m => /oil/.test(m.key) && /temp/.test(m.key)).map(m => H[m.k]).find(a => a && a.length) || [];\n"
               "    const O = P.oil || { hot: 125, tooHot: 140 };\n"
               "    add(episodes(oil, p => p[1] >= O.tooHot, 30), C.red, 'Oil too hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e));\n"
               "    add(episodes(oil, p => p[1] >= O.hot && p[1] < O.tooHot, 30), C.yellow, 'Oil hot', e => 'up to ' + fmt0(maxOf(e)) + ' °C' + dur(e)); }\n"
               "  // maker readings with limits in the spec\n"
               "  for (const m of P.maker || []) {\n"
               "    if (/oil/.test(m.key) && /temp/.test(m.key) && !(H.oil && H.oil.length)) continue;   // already covered above\n"
               "    const pts = H[m.k] || [], u = m.unit ? ' ' + m.unit : '', hot = m.hot != null ? +m.hot : null, too = m.too_hot != null ? +m.too_hot : null;\n"
               "    if (too != null) add(episodes(pts, p => p[1] >= too, 30), C.red, m.name + ' too high', e => 'up to ' + (+maxOf(e).toFixed(1)) + u + dur(e));\n"
               "    if (hot != null) add(episodes(pts, p => p[1] >= hot && (too == null || p[1] < too), 30), C.yellow, m.name + ' high', e => 'up to ' + (+maxOf(e).toFixed(1)) + u + dur(e));\n"
               "  }\n")
    s = rep(s, "  const diesel = P.fuel === 'diesel', turbo = map.some(p => p[1] > 135);",
               "  const diesel = P.fuel === 'diesel', turbo = P.aspiration ? P.aspiration !== 'natural' : map.some(p => p[1] > 135);\n"
               "  const baroK = (H.baro && H.baro.length) ? H.baro[H.baro.length >> 1][1] : 101, boostMin = P.boostMinFull != null ? P.boostMinFull : 40;")
    s = rep(s, "  const lugRpm = diesel ? 1400 : 1600;", "  const lugRpm = P.lugRpm || (diesel ? 1400 : 1600);")
    s = rep(s, "(at(map, p[0]) ?? 999) < 140, 4), C.yellow, 'Low boost at full load',\n    e => 'under 140 kPa at full throttle' + dur(e) + ': check for a boost leak', 3);",
               "(at(map, p[0]) ?? 999) < baroK + boostMin, 4), C.yellow, 'Low boost at full load',\n    e => 'boost under ' + fmt0(boostMin) + ' kPa at full throttle' + (P.boostMinFull != null ? ' (this engine should make more)' : '') + dur(e) + ': check for a boost leak', 3);")
    s = rep(s, "  // (no over-boost rule: the standard boost reading stops at 255 kPa, below where over-boost starts on most diesels)\n",
               "  // only when this engine's factory boost is known and over-boost would still be inside the standard reading (it stops at 255 kPa)\n"
               "  if (turbo && P.boostMax && baroK + P.boostMax * 1.15 < 250) add(episodes(map, p => p[1] - baroK > P.boostMax * 1.15, 10), C.red, 'Over-boost',\n"
               "    e => 'up to ' + fmt0(maxOf(e) - baroK) + ' kPa boost, factory peak about ' + fmt0(P.boostMax) + dur(e) + ': wastegate or boost control');\n")
    s = rep(s, "add(episodes(iat, p => p[1] >= 60 && (at(load, p[0]) ?? 0) >= 70, 20)", "add(episodes(iat, p => p[1] >= (P.intakeHot || 60) && (at(load, p[0]) ?? 0) >= 70, 20)")
    s = rep(s, "(DTC_TEXT[c] || 'not in our code list')", "(DTC_TEXT[c] || (P.dtc && P.dtc[c] ? P.dtc[c] + ' (maker code)' : 'not in our code list'))")
    # ---- the car's spec, its review, and lookups ----
    s = rep(s, "/* Runs one at a time: two overlapping starts (page load and a sign-in event) once created the default car twice. */", SPEC_UI +
               "\n/* Runs one at a time: two overlapping starts (page load and a sign-in event) once created the default car twice. */")
    s = rep(s, "  if (CAR) { $('aProf').value = CAR.profile; $('carInfo').textContent = PROFILES[CAR.profile] ? PROFILES[CAR.profile].note : ''; }\n}",
               "  if (CAR) { $('aProf').value = CAR.profile; $('carInfo').textContent = PROFILES[CAR.profile] ? PROFILES[CAR.profile].note : ''; }\n  renderSpec(); renderReview();\n}")
    s = rep(s, "  setProfile(CAR.profile, true); await renderCar(); RP.driveId = null; await renderDrives();",
               "  setProfile(CAR.profile, true); syncXch(); await renderCar(); RP.driveId = null; await renderDrives();")
    s = rep(s, "    offerCopy();\n  } catch (e) {", "    offerCopy(); specQueue();\n  } catch (e) {")
    return s

SPEC_UI = r"""/* =====================================================================
   The car's spec (version 2, looked up on the server: VIN, engine computer ID, readings offered, web search).
   Gauges, extra panels and alert limits come from it; the team can correct it, and new cars are listed to check.
   ===================================================================== */
const escH = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const SPEC = { busy: null, tried: new Set(), editing: false };
const specOf = c => (c && c.details && c.details.engine) || null;
const specV2 = e => !!(e && (e.spec_version >= 2 || e.edited));
/* Extra panels for this car: oil temperature, and each maker reading. Rebuilt whenever the profile changes. */
function syncXch() {
  for (let i = XCH.length - 1; i >= 0; i--) if (XCH[i].dyn) { const el = $('p' + XCH[i].id); if (el) el.remove(); XCH.splice(i, 1); }
  const defs = [{ id: 'Oil', key: 'oil', name: 'Oil temperature', unit: '°C', Z: P.oil ? { low: 70, high: P.oil.hot, warn: P.oil.tooHot } : { low: 70, high: 125, warn: 140 }, dp: 0,
    max: () => Math.max(140, (P.oil ? P.oil.tooHot : 140) + 10), min: 20, note: P.oil ? 'hot from ' + P.oil.hot + ' °C' : '' }];
  (P.maker || []).forEach((m, i) => {
    const series = () => (SRC ? SRC['cM' + i] : S.hist[m.k]) || [];
    const hot = m.hot != null ? +m.hot : null, too = m.too_hot != null ? +m.too_hot : null;
    defs.push({ id: 'M' + i, key: m.k, name: m.name, unit: m.unit || '', dp: Math.max(Math.abs(+m.min), Math.abs(+m.max)) >= 100 ? 0 : 1, note: m.why || '',
      Z: hot != null ? { low: -1e9, high: hot, warn: too != null ? too : hot * 1.1 } : { low: -1e9, high: 1e15, warn: 1e15 },
      max: () => { const a = series(); if (!a.length) return +m.max; let hi = -Infinity, lo = Infinity; for (const p of a) { if (p[1] > hi) hi = p[1]; if (p[1] < lo) lo = p[1]; } return hi + Math.max(1, (hi - lo) * 0.15); },
      min: () => { const a = series(); if (!a.length) return +m.min; let hi = -Infinity, lo = Infinity; for (const p of a) { if (p[1] > hi) hi = p[1]; if (p[1] < lo) lo = p[1]; } return lo >= 0 && lo < (hi - lo) ? 0 : lo - Math.max(1, (hi - lo) * 0.15); } });
  });
  let after = $('pLam');
  for (const d of defs) {
    const el = document.createElement('div'); el.className = 'panel side mini xch off'; el.id = 'p' + d.id;
    el.innerHTML = '<div class="head"><div><div class="lbl">' + escH(d.name) + '</div><div class="num val" id="v' + d.id + 'Box"><span id="v' + d.id + '">—</span><span class="unit">' + escH(d.unit) + '</span></div></div>' +
      '<div class="ref"><span id="r' + d.id + '1"></span><br><span id="r' + d.id + '2" style="font-weight:600"></span></div></div><div class="graph"><canvas id="c' + d.id + '"></canvas></div>';
    after.parentNode.insertBefore(el, after.nextSibling); after = el;
    XCH.push({ id: d.id, key: d.key, unit: d.unit, dyn: true, Z: d.Z, dp: d.dp, max: d.max, min: d.min, ref: v => 'Max ' + v, note: d.note });
  }
}
/* What still needs a person: no spec yet, not sure of the engine, missing facts, a note from the lookup, maker readings that failed. */
function reviewReasons(c) {
  const e = specOf(c), d = (c && c.details) || {};
  if (!specV2(e)) return [d.spec_pending && Date.now() - Date.parse(d.spec_pending) < 4 * 60000 ? 'looking up specs…' : d.spec_error ? 'spec lookup failed' : 'specs not looked up yet'];
  if (e.reviewed && (!e.edited || Date.parse(e.reviewed.at) >= Date.parse(e.edited.at))) return [];
  const r = [], NEEDS = { vin_photo: 'needs a VIN plate photo', engine_code: 'needs the engine code', model: 'model unknown', year: 'year unknown', fuel: 'fuel type unsure' };
  if (e.confidence && e.confidence !== 'high' && !e.edited) r.push(e.confidence + ' confidence');
  for (const n of e.needs || []) if (NEEDS[n]) r.push(NEEDS[n]);
  const t = d.maker_tested || {}, bad = Object.values(t).filter(x => x && x.ok === false).length; if (bad) r.push(bad + ' maker reading' + (bad > 1 ? 's' : '') + ' failed on the car');
  if (e.review_note) r.push('note from the lookup');
  if (!r.length) r.push('not checked yet');
  return r;
}
function renderReview() {
  const box = $('carReview'); if (!box) return;
  if (STORE.kind !== 'server') { box.classList.add('hidden'); return; }
  const list = CARS.map(c => [c, reviewReasons(c)]).filter(([, r]) => r.length);
  box.classList.toggle('hidden', !list.length); if (!list.length) return;
  box.innerHTML = '<h4>Cars to check <span class="hint" style="text-transform:none;letter-spacing:0">' + list.length + '</span></h4>' +
    list.map(([c, r]) => '<div class="rv' + (CAR && c.id === CAR.id ? ' sel' : '') + '" data-id="' + c.id + '"><b>' + escH(c.name) + '</b><span>' + escH(r.join(' · ')) + '</span></div>').join('');
}
$('carReview').addEventListener('click', e => { const r = e.target.closest('.rv'); if (r && (!CAR || r.dataset.id !== CAR.id)) useCar(r.dataset.id); });
const SPEC_FIELDS = [
  ['redline_rpm', 'Redline', 'rpm'], ['idle_rpm', 'Idle', 'rpm'], ['lug_rpm', 'Lugging below', 'rpm'], ['torque_rpm_low', 'Torque band from', 'rpm'], ['torque_rpm_high', 'Torque band to', 'rpm'],
  ['power_kw', 'Power', 'kW'], ['torque_nm', 'Torque', 'Nm'], ['coolant_hot_c', 'Coolant hot', '°C'], ['coolant_too_hot_c', 'Coolant too hot', '°C'], ['oil_hot_c', 'Oil hot', '°C'], ['oil_too_hot_c', 'Oil too hot', '°C'],
  ['intake_hot_c', 'Intake air hot (under load)', '°C'], ['boost_max_kpa', 'Factory peak boost', 'kPa'], ['boost_min_full_load_kpa', 'Least boost at full load', 'kPa'],
];
function renderSpec() {
  const box = $('carSpec'); if (!box) return;
  if (!CAR) { box.innerHTML = ''; return; }
  if (STORE.kind !== 'server') { box.innerHTML = '<div class="hint">Sign in to have this car’s specs looked up.</div>'; return; }
  const e = specOf(CAR), d = CAR.details || {}, why = reviewReasons(CAR);
  if (!specV2(e)) {
    box.innerHTML = '<div class="hint">' + escH(why[0][0].toUpperCase() + why[0].slice(1)) + (SPEC.busy === CAR.id ? ' This takes about a minute.' : '') + '</div>' +
      (SPEC.busy === CAR.id ? '' : '<div class="btns"><button class="sm" id="specLook">Look up specs now</button></div>');
    const b = $('specLook'); if (b) b.onclick = () => lookupNow(CAR.id, true);
    return;
  }
  const tested = d.maker_tested || {};
  const mk = makerReadings(e.maker_readings).map(m => { const t = tested[m.key]; return '<li>' + escH(m.name) + (m.unit ? ' (' + escH(m.unit) + ')' : '') + ' · ' +
    (t ? (t.ok ? '<span style="color:var(--good)">works</span>' : '<span style="color:var(--warning)">no valid answer, not read</span>') : '<span class="hint">tested at the next connect</span>') + '</li>'; }).join('');
  const wp = (e.weak_points || []).map(w => '<li><b>' + escH(w.title) + '</b>: ' + escH(w.detail) + '</li>').join('');
  const nd = Object.keys(e.dtc_meanings || {}).length;
  const src = (e.sources || []).slice(0, 8).map(u => { let h = u; try { h = new URL(u).hostname.replace(/^www\./, ''); } catch {} return '<a href="' + escH(u) + '" target="_blank" rel="noopener" style="color:var(--series-1)">' + escH(h) + '</a>'; }).join(' · ');
  box.innerHTML =
    '<div>Specs' + (e.confidence ? '<span class="conf ' + escH(e.confidence) + '">' + escH(e.confidence) + ' confidence</span>' : '') +
      (e.edited ? ' <span class="hint">· edited by ' + escH(e.edited.by || 'the team') + '</span>' : '') + (e.reviewed ? ' <span class="hint">· checked by ' + escH(e.reviewed.by || 'the team') + '</span>' : '') + '</div>' +
    (e.alternatives && e.confidence !== 'high' ? '<div class="hint">Could also be: ' + escH(e.alternatives) + '</div>' : '') +
    (e.review_note ? '<div class="note">' + escH(e.review_note) + '</div>' : '') +
    ((e.needs || []).includes('vin_photo') ? '<div class="note">A photo of the VIN plate (phone: ☰ → Cars → set up) would pin this car down.</div>' : '') +
    (wp ? '<details><summary>Known weak points (' + (e.weak_points || []).length + ')</summary><ul>' + wp + '</ul></details>' : '') +
    (mk ? '<details><summary>Maker-specific readings (' + makerReadings(e.maker_readings).length + ')</summary><ul>' + mk + '</ul></details>' : '') +
    (nd ? '<div class="hint" style="margin-top:4px">' + nd + ' maker fault code' + (nd > 1 ? 's' : '') + ' explained</div>' : '') +
    (src ? '<div class="hint" style="margin-top:4px">Sources: ' + src + '</div>' : '') +
    '<div class="btns"><button class="sm" id="specEditBtn">' + (SPEC.editing ? 'Cancel' : 'Edit limits') + '</button>' +
      (SPEC.busy === CAR.id ? '<span class="hint">Looking up…</span>' : '<button class="sm" id="specLook" title="Look the specs up again (replaces anything edited by hand)">Look up again</button>') +
      (why.length ? '<button class="sm primary" id="specOk" title="Remove it from Cars to check">Mark checked</button>' : '') + '</div>' +
    (SPEC.editing ? '<div id="specEdit">' + SPEC_FIELDS.map(([k, l, u]) => '<label for="se_' + k + '">' + l + ' <span class="hint">' + u + '</span></label><input id="se_' + k + '" type="number" value="' + (e[k] ?? '') + '">').join('') +
      '<label for="se_aspiration">Aspiration</label><select id="se_aspiration">' + ['natural', 'turbo', 'supercharged'].map(a => '<option' + (e.aspiration === a ? ' selected' : '') + '>' + a + '</option>').join('') + '</select>' +
      '<label for="se_fuel">Fuel</label><select id="se_fuel">' + ['petrol', 'diesel'].map(a => '<option' + (e.fuel === a ? ' selected' : '') + '>' + a + '</option>').join('') + '</select>' +
      '<span></span><button class="sm primary" id="specSave">Save</button></div>' : '');
  $('specEditBtn').onclick = () => { SPEC.editing = !SPEC.editing; renderSpec(); };
  const lk = $('specLook'); if (lk) lk.onclick = () => { if (!e.edited || confirm('Look the specs up again? This replaces the limits edited by hand.')) lookupNow(CAR.id, true); };
  const ok = $('specOk'); if (ok) ok.onclick = () => saveSpec(CAR.id, x => ({ ...x, reviewed: { by: USER.email, at: new Date().toISOString() } }));
  const sv = $('specSave'); if (sv) sv.onclick = () => {
    const ch = {}; for (const [k] of SPEC_FIELDS) { const v = $('se_' + k).value; ch[k] = v === '' ? null : +v; }
    ch.aspiration = $('se_aspiration').value; ch.fuel = $('se_fuel').value;
    SPEC.editing = false;
    saveSpec(CAR.id, x => ({ ...x, ...ch, edited: { by: USER.email, at: new Date().toISOString() } }));
  };
}
/* Change the spec on the server, merged into the car's latest details (the phone may have written meanwhile). */
async function saveSpec(carId, change) {
  try {
    const cur = sbErr(await SB.from('cars').select('details').eq('id', carId).single()).details || {};
    const details = { ...cur, engine: change(cur.engine || {}) };
    sbErr(await SB.from('cars').update({ details, profile: 'car:' + carId }).eq('id', carId));
    await refreshCar(carId);
  } catch (e) { deskMsg('Couldn’t save the specs: ' + (e.message || e), true); }
}
/* Read one car again; if it is the open one, apply its profile and redo the open drive (new panels, alerts). */
async function refreshCar(carId) {
  const r = await SB.from('cars').select('*, fleets(name)').eq('id', carId).single(); if (r.error) return;
  const c = await carFromRow(r.data), i = CARS.findIndex(x => x.id === carId);
  if (i >= 0) CARS[i] = c; else CARS.push(c);
  if (CAR && CAR.id === carId) {
    CAR = c; setProfile(c.profile, true); syncXch(); await renderCar();
    if (RP.driveId && !RP.playing) { const vt = RP.vt; await openDrive(RP.driveId); rpSeek(vt); }
  } else renderReview();
}
async function lookupNow(carId, force) {
  if (SPEC.busy) return;
  SPEC.busy = carId; SPEC.tried.add(carId); renderSpec(); renderReview();
  try {
    const { data, error } = await SB.functions.invoke('read-car-photo', { body: { mode: 'car', car_id: carId, force: !!force } });
    if (error) { let m = error.message; try { const j = await error.context.json(); if (j && j.error) m = j.error; } catch {} throw new Error(m); }
    if (data && data.skipped === 'lookup already running') await new Promise(r => setTimeout(r, 60000));
  } catch (e) { const c = CARS.find(x => x.id === carId); deskMsg('Couldn’t look up the specs for ' + (c ? c.name : 'the car') + ': ' + (e.message || e), true); }
  SPEC.busy = null;
  await refreshCar(carId); renderReview();
}
/* Every car this account can see that has no version-2 spec gets one, one at a time (each takes about a minute). */
async function specQueue() {
  if (STORE.kind !== 'server' || SPEC.busy) return;
  const fresh = c => { const d = c.details || {}; return (d.spec_pending && Date.now() - Date.parse(d.spec_pending) < 4 * 60000) || (d.spec_error && Date.now() - Date.parse(d.spec_error) < 30 * 60000); };
  const c = CARS.find(c => !specV2(specOf(c)) && !SPEC.tried.has(c.id) && !fresh(c));
  if (c) { await lookupNow(c.id, false); specQueue(); }
}
/* New cars from the phones, and specs finished elsewhere: check the car list every 30 s. */
setInterval(async () => {
  if (STORE.kind !== 'server' || document.hidden || SPEC.busy) return;
  try {
    const rows = sbErr(await SB.from('cars').select('id, details').order('created_at'));
    const stamp = d => JSON.stringify([d && d.engine && (d.engine.looked_up_at || ''), d && d.engine && d.engine.edited, d && d.engine && d.engine.reviewed, d && d.maker_tested, d && d.spec_pending, d && d.spec_error]);
    const changed = rows.filter(r => { const c = CARS.find(x => x.id === r.id); return !c || stamp(c.details) !== stamp(r.details); });
    if (rows.length !== CARS.length || changed.some(r => !CARS.find(x => x.id === r.id))) { CARS = await STORE.cars(); if (CAR) CAR = CARS.find(x => x.id === CAR.id) || CAR; await renderCar(); }
    else for (const r of changed) await refreshCar(r.id);
    renderReview(); specQueue();
  } catch (e) { console.error(e); }
}, 30000);
"""
