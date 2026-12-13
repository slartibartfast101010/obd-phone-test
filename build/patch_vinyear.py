"""R52: the VIN's 10th character is the model year only in North American VINs.
Cars built in Japan for Australia (WMI starting with J) don't code it there: JF1GG9KW4LG... is a 2006 Impreza, not 2020."""
import sys
def rep(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a)); return s.replace(a, b)
p = 'index.html'
s = open(p, encoding='utf-8').read()
s = rep(s, """function vinDecode(v) {
  if (!VIN_RE.test(v)) return null;
  const make = WMI[v.slice(0, 3)] || null;
  return { make, year: make === 'Mercedes-Benz' ? null : vinYear(v), check: vinCheckOk(v) };   // Mercedes doesn't code the year in position 10
}""", """/* Position 10 is the model year only in VINs built to the North American rules (which also have a valid check digit).
   Cars built in Japan for Australia don't code it there: JF1GG9KW4LG... is a 2006 Impreza, not 2020, and JTMHV05J204... is a
   2018 LandCruiser whose check digit happens to work out but whose position 10 says 2004. Their year comes from the build date,
   the compliance plate or the engine spec instead. The VW group codes it everywhere; Mercedes never does. */
const YEAR_ANYWHERE = new Set(['Audi', 'Volkswagen', 'Porsche']);
function vinDecode(v) {
  if (!VIN_RE.test(v)) return null;
  const make = WMI[v.slice(0, 3)] || null, check = vinCheckOk(v);
  const year = make === 'Mercedes-Benz' || v[0] === 'J' ? null : (check || YEAR_ANYWHERE.has(make)) ? vinYear(v) : null;
  return { make, year, check };
}""")
s = rep(s, """  if (F.vin && !F.model_year) { const d = vinDecode(F.vin);""", """  if (F.vin && F.model_year) {   // the photo reader may have taken the year from position 10 of a VIN that doesn't code it there
    const d = vinDecode(F.vin); if (d && !d.year && +F.model_year === vinYear(F.vin) && !F.build_date) delete F.model_year;
  }
  if (F.vin && !F.model_year) { const d = vinDecode(F.vin);""")
s = rep(s, """d.year ? 'model year ' + d.year + ' (likely)' : '',""", """d.year ? 'model year ' + d.year + ' (likely)' : 'this VIN doesn\\u2019t code the model year: the build date gives it',""")
s = rep(s, """    if (F.model_year || (d && d.year)) patch.model_year = +(F.model_year || d.year) || null;""",
        """    const yr = F.model_year || (d && d.year) || (SET.engine && !SET.dirty.profile && SET.engine.model_year);   // R52: else the spec's year
    if (yr) patch.model_year = +yr || null;""")
open(p, 'w', encoding='utf-8').write(s)
print('patched', p)
