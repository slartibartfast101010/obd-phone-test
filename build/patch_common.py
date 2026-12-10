# Shared by the phone and analysis apps: the car profile built from a version-2 spec (cars.details.engine),
# and maker-specific readings (mode 21/22) decoded with a formula from the spec.
def patch_common(s):
    old = "  if (p.zones.high <= p.zones.low) p.zones.high = r100((p.zones.low + p.zones.warn) / 2);\n  return p;\n}"
    assert s.count(old) == 1, 'profileFromSpec end'
    s = s.replace(old, """  if (p.zones.high <= p.zones.low) p.zones.high = r100((p.zones.low + p.zones.warn) / 2);
  // version-2 spec: limits for oil, intake air and boost, the engine's weak points, maker readings and fault-code meanings
  const num = v => (v === null || v === undefined || v === '' || !isFinite(+v)) ? null : +v;
  p.aspiration = e.aspiration || null; p.lugRpm = num(e.lug_rpm); p.intakeHot = num(e.intake_hot_c);
  p.oil = num(e.oil_hot_c) ? { hot: num(e.oil_hot_c), tooHot: num(e.oil_too_hot_c) || num(e.oil_hot_c) + 10 } : null;
  p.boostMax = num(e.boost_max_kpa); p.boostMinFull = num(e.boost_min_full_load_kpa);
  p.weak = Array.isArray(e.weak_points) ? e.weak_points : []; p.dtc = e.dtc_meanings && typeof e.dtc_meanings === 'object' ? e.dtc_meanings : {};
  p.maker = makerReadings(e.maker_readings); p.spec = e;
  return p;
}
/* Maker-specific readings from the spec: only a mode 21/22 request in hex, a 3-digit CAN header and a formula of A-D,
   numbers and arithmetic are accepted, so nothing else can run. f(bytes) gives the value, or null when out of range. */
function makerReadings(list) {
  return (Array.isArray(list) ? list : []).filter(m => m && /^2[12][0-9A-F]{2,4}$/.test(m.request || '') && /^[A-D0-9+\\-*/(). ]+$/.test(m.formula || '') && (!m.ecu || /^[0-9A-F]{3}$/.test(m.ecu)))
    .map(m => {
      let fn = null; try { fn = new Function('A', 'B', 'C', 'D', '"use strict"; return (' + m.formula + ');'); } catch {}
      const lo = +m.min, hi = +m.max;
      return { ...m, k: 'mk_' + m.key, reply: (parseInt(m.request.slice(0, 2), 16) + 0x40).toString(16).toUpperCase() + m.request.slice(2),
        f: b => { if (!fn) return null; const v = fn(b[0] ?? 0, b[1] ?? 0, b[2] ?? 0, b[3] ?? 0); return Number.isFinite(v) && v >= lo && v <= hi ? v : null; } };
    });
}
/* The data bytes of a maker reading's reply (after the echoed request), from a reply line or a CAN multi-frame reply. */
function makerBytes(m, lines) {
  for (const f of Elm.frames(lines)) { const i = f.indexOf(m.reply); if (i < 0) continue; const h = f.slice(i + m.reply.length), b = []; for (let j = 0; j + 2 <= h.length; j += 2) b.push(parseInt(h.slice(j, j + 2), 16)); if (b.length) return b; }
  return null;
}""")
    return s
