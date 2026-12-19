"""R62: the "Cars to check" list is gone from the analysis app (it took a lot of space and duplicated the car dropdown).
What it told the team stays: a car whose looked-up specs still want a person's check is marked "· check specs" in the car
dropdown, and the car's own Specs panel still says why and has "Mark checked"."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:80], s.count(a)); return s.replace(a, b)
p = 'analysis.html'; s = open(p, encoding='utf-8').read()
s = rep(s, """function renderReview() {
  const box = $('carReview'); if (!box) return;""", """function renderReview() {
  const box = $('carReview'); if (box) box.classList.add('hidden');   // R62: no list; the dropdown marks the cars instead
  const sel = $('carSel'); if (sel && STORE.kind === 'server') for (const o of sel.options) { const c = CARS.find(x => x.id === o.value); if (!c) continue;
    const base = ((c.fleet ? c.fleet + ' · ' : '') + c.name), r = reviewReasons(c); o.textContent = base + (r.length ? ' · check specs' : ''); o.title = r.join(' · '); }
  return;""")
s = rep(s, """'<button class="sm primary" id="specOk" title="Remove it from Cars to check">Mark checked</button>'""",
        """'<button class="sm primary" id="specOk" title="The specs are right: stop marking this car in the list">Mark checked</button>'""")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
