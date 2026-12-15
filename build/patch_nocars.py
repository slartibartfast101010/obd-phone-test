"""R56: no made-up default car. A signed-in user with no cars (own or shared through a fleet) sees "No cars registered yet"
instead of a car being created for them (the analysis app made "Audi A4 Cabriolet 2008", profile a4bfb, for a new tester on
11 Dec). Cars are created only by car set-up and by recognising a car when connecting. The default engine profile, when no
car has chosen one, is the generic petrol one, not the Audi's."""
def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:70], s.count(a)); return s.replace(a, b)

# ---------- phone ----------
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "#browserBanner { font-size: 13px;", """#noCars { flex: none; margin: 8px 0; padding: 14px; border: 1px solid #2E3742; border-radius: 10px; background: #141A22; }
#noCars h3 { margin: 0 0 6px; font-size: 18px; } #noCars p { margin: 0 0 10px; }
#noCars button { width: 100%; font-size: 17px; padding: 12px 16px; }
#browserBanner { font-size: 13px;""")
s = rep(s, '<div id="browserBanner" class="hidden"></div>', '''<div id="browserBanner" class="hidden"></div>
<div id="noCars" class="hidden">
  <h3>No cars registered yet</h3>
  <p>Plug the OBD2 adapter into the car and turn the ignition on, then add the car: a photo of its VIN plate and one of the car.</p>
  <p id="noCarsBt" class="muted hidden">This browser can’t talk to Bluetooth adapters, so it can’t record. To record, open this page in Bluefy on iPhone, or in Chrome on Android or a laptop. You can still add the car from here.</p>
  <button id="noCarsAdd" class="primary">Add your first car</button>
</div>''')
s = rep(s, "  renderServer(); renderCars();\n}", """  renderServer(); renderCars(); renderNoCars();
}
/* A signed-in user with no cars (own or shared through a fleet): say so and offer set-up. Nothing is created for them. */
function renderNoCars() {
  const none = !!USER && SRV_OK && !SRV_CARS.length;
  $('noCars').classList.toggle('hidden', !none);
  $('noCarsBt').classList.toggle('hidden', !!(navigator.bluetooth && navigator.bluetooth.requestDevice));
}""")
s = rep(s, "$('carsClose').onclick = () => $('carsSheet').classList.add('hidden');",
        "$('carsClose').onclick = () => $('carsSheet').classList.add('hidden');\n$('noCarsAdd').onclick = () => openSetup(draftCar());")
s = rep(s, "  if (!SRV_CARS.length) { box.innerHTML = '<p class=\"muted\">No cars yet. Connect to a car and it’s added automatically.</p>'; return; }",
        "  if (!SRV_CARS.length) { box.innerHTML = '<p class=\"muted\">No cars registered yet. Add one with + New car, or connect to a car and it’s added automatically.</p>'; return; }")
s = rep(s, "{ let saved = 'a4bfb'; try { saved = localStorage.getItem('obdProfile') || 'a4bfb'; } catch {} setProfile(saved, true); }",
        "{ let saved = 'petrol'; try { saved = localStorage.getItem('obdProfile') || 'petrol'; } catch {} setProfile(saved, true); }")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)

# ---------- analysis ----------
p = 'analysis.html'; s = open(p, encoding='utf-8').read()
s = rep(s, '<div id="deskMsg" class="hidden"></div>', '''<div id="deskMsg" class="hidden"></div>
  <div id="noCarsDesk" class="hidden" style="margin:10px 0;padding:14px;border:1px solid #2E3742;border-radius:10px;background:#141A22">
    <div style="font-size:17px;font-weight:600;margin-bottom:6px">No cars registered yet</div>
    <div class="hint" style="margin-bottom:10px">Cars are added from the phone app: plug the OBD2 adapter into the car, turn the ignition on, then add the car there with a photo of its VIN plate and one of the car. It shows up here by itself.</div>
    <a href="index.html" style="display:inline-block;padding:8px 14px;border-radius:8px;background:#1F6FEB;color:#fff;text-decoration:none;font-weight:600">Open the phone app</a>
  </div>''')
s = rep(s, """    if (!CARS.length) { const f = FLEETS[0]; const c = await STORE.saveCar({ name: 'Audi A4 Cabriolet 2008', profile: 'a4bfb', photo: null, fleet_id: f ? f.fleet_id : null }); c.fleet = f ? f.name : null; CARS = [c]; }""",
"""    // signed in with no cars: say so, create nothing (cars come from the phone's set-up or from connecting to a car)
    showNoCarsDesk(STORE.kind === 'server' && !CARS.length);
    if (STORE.kind === 'server' && !CARS.length) { CAR = null; return; }
    // signed out, this browser only: a local car to hold drives dropped onto the page
    if (!CARS.length) { const c = await STORE.saveCar({ name: 'My car', profile: 'petrol', photo: null, fleet_id: null }); c.fleet = null; CARS = [c]; }""")
s = rep(s, "/* ---------- account: sign in to keep drives on the server ---------- */", """function showNoCarsDesk(on) {
  $('noCarsDesk').classList.toggle('hidden', !on);
  document.querySelector('#s3 .nav').classList.toggle('hidden', on);
  $('aOpen').classList.toggle('hidden', on); $('carNew').classList.toggle('hidden', STORE.kind === 'server');
}

/* ---------- account: sign in to keep drives on the server ---------- */""")
s = rep(s, """async function openFiles(files) {
""", """async function openFiles(files) {
  if (!CAR) { $('drop').classList.add('hidden'); deskMsg('Add a car from the phone app first: drives belong to a car.', true); return; }
""")
s = rep(s, """  try {
    const rows = sbErr(await SB.from('cars').select('id, details').order('created_at'));
""", """  try {
    const rows = sbErr(await SB.from('cars').select('id, details').order('created_at'));
    if (!CAR) { if (rows.length) await startDesk(); return; }   // the first car arrived: leave the empty state
""")
s = rep(s, "{ let saved = 'a4bfb'; try { saved = localStorage.getItem('obdProfile') || 'a4bfb'; } catch {} setProfile(saved, true); }",
        "{ let saved = 'petrol'; try { saved = localStorage.getItem('obdProfile') || 'petrol'; } catch {} setProfile(saved, true); }")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
