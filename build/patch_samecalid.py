"""R53: a calibration ID (or a sensor set) identifies the engine computer's software, not the car: two 2006 Imprezas share
D5464KA5, and a new one was recorded to a team member's car in Tasmania. An engine match is now used by itself only for a car
this phone has already been told is this one; otherwise the driver is asked once, with the matching cars first."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a)); return s.replace(a, b)
p = 'index.html'
s = open(p, encoding='utf-8').read()
s = rep(s, """async function identifyCar() {""", """/* Which car an engine fingerprint was on, as told on this phone (an engine match alone can't tell two cars of the same model apart) */
const fpKey = f => f ? [f.calid || '', f.protocol || '', f.pids || ''].join('|') : '';
function fpRemembered(f) { try { return (JSON.parse(localStorage.getItem('fpCars') || '{}'))[fpKey(f)] || null; } catch { return null; } }
function fpRemember(f, carId) { try { const m = JSON.parse(localStorage.getItem('fpCars') || '{}'); m[fpKey(f)] = carId; localStorage.setItem('fpCars', JSON.stringify(m)); } catch {} }
async function identifyCar() {""")
s = rep(s, """  if (!car) { const m = SRV_CARS.filter(c => sameEngine(c.details && c.details.fingerprint, id.fp) && (!c.vin || !id.vin)); if (m.length === 1) { car = m[0]; how = 'recognised by its engine'; } }""",
"""  let lookalikes = [];
  if (!car) { const m = SRV_CARS.filter(c => sameEngine(c.details && c.details.fingerprint, id.fp) && (!c.vin || !id.vin)); lookalikes = m;
    const known = m.find(c => c.id === fpRemembered(id.fp)); if (known) { car = known; how = 'recognised by its engine'; } }""")
s = rep(s, """f && f.protocol === id.fp.protocol && f.pids === id.fp.pids && (!c.vin || !id.vin || c.vin === id.vin); }); if (m.length === 1) { car = m[0]; how = 'recognised by its sensor set'; } }
  if (car) return useCarForDrive(car, how);""",
"""f && f.protocol === id.fp.protocol && f.pids === id.fp.pids && (!c.vin || !id.vin || c.vin === id.vin); }); if (!lookalikes.length) lookalikes = m;
    const known = m.find(c => c.id === fpRemembered(id.fp)); if (known) { car = known; how = 'recognised by its sensor set'; } }
  if (car) return useCarForDrive(car, how);
  // the engine matches a car this phone hasn't been told about: the same model with the same software, or the same car? Ask once.
  if (lookalikes.length) { IDENT.state = 'asking'; askWhichCar(lookalikes, true); return; }""")
s = rep(s, """function askWhichCar(list) {
  const box = $('whichCar');""", """function askWhichCar(list, sameEngineOnly) {
  const box = $('whichCar');
  const h = box.querySelector('h2, h3, b, p'); if (h && sameEngineOnly) h.textContent = 'This engine matches a car you know. Is it the same car?';""")
s = rep(s, """  const car = SRV_CARS.find(c => c.id === b.dataset.id); if (car) useCarForDrive(car, 'chosen by you, remembered for next time');""",
"""  const car = SRV_CARS.find(c => c.id === b.dataset.id); if (car) { fpRemember(IDENT.fp, car.id); useCarForDrive(car, 'chosen by you, remembered for next time'); }""")
# a new car made for this drive is remembered too, so its look-alike isn't asked about every time
s = rep(s, """  await useCarForDrive(r.data, 'new car');""", """  fpRemember(IDENT.fp, r.data.id);
  await useCarForDrive(r.data, 'new car');""")
open(p, 'w', encoding='utf-8').write(s)
print('patched', p)
