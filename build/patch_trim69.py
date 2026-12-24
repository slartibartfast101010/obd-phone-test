"""R69: fuel-mixture alert that needs the condition to last, and readings to judge it with (21 Dec Audi: 12 of 548 trim
readings past -10 %, all single short-term spikes, long-term trim within +/-2.3 %; trims read only every ~20 s).
Phone: fuel system status (03, open/closed loop) in the middle tier; fuel trims (06/07, bank 2 08/09) one per cycle on
petrol cars; under load (load or throttle >= 60 %) timing (0E) and lambda (34/24) every cycle.
Analysis: 03 decoded as 'fuelsys'; 'Fuel mixture off' only with the engine warm, in closed loop (where 03 is known),
not within 5 s of a load change of 25 points or in fuel cut (lambda > 1.3), lasting min_s (default 60 s); plus long-term
trim alone beyond ltft_pct (default 8 %) for min_s. Knowledge base: fuel_mixture version 2 (car settings regenerate)."""
import json
def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:90], s.count(a)); return s.replace(a, b)
FM2 = {"id": "fuel_mixture", "version": 2, "title": "Fuel mixture off", "category": "fuel", "severity": "yellow",
  "description": "Total fuel trim (short + long term) far from this car's normal for a sustained time with the engine warm and correcting from the oxygen sensor (not at lift-off, fuel cut or full-throttle enrichment), or long-term trim alone well off: vacuum leaks, injectors, airflow sensor, fuel pressure.",
  "applies": {"fuel": ["petrol"]},
  "params": [{"key": "max_pct", "label": "Total trim beyond ±", "unit": "%", "default": 10},
             {"key": "ltft_pct", "label": "or long-term trim beyond ±", "unit": "%", "default": 8},
             {"key": "baseline_pct", "label": "This car's normal total trim", "unit": "%", "default": 0, "learn": "trim_baseline", "step": 0.1},
             {"key": "min_s", "label": "For at least", "unit": "s", "default": 60},
             {"key": "warm_c", "label": "Only with coolant from", "unit": "°C", "default": 70}]}
for p in ['index.html', 'analysis.html']:
    s = open(p, encoding='utf-8').read()
    i = s.index('const KB_LOCAL = '); j = s.index('\n', i); kb = json.loads(s[i + len('const KB_LOCAL = '):j].rstrip(';'))
    kb = [FM2 if r['id'] == 'fuel_mixture' else r for r in kb]
    s = s[:i] + 'const KB_LOCAL = ' + json.dumps(kb, ensure_ascii=False) + ';' + s[j:]
    if p == 'index.html':
        s = rep(s, "const SKIP = new Set(['00', '20', '40', '60', '80', 'A0', 'C0', '01', '02', '03', '12',", "const SKIP = new Set(['00', '20', '40', '60', '80', 'A0', 'C0', '01', '02', '12',")
        s = rep(s, "  const MID = ['23', '24', '34', '3C', '3D', '3E', '3F', '49', '0B', '04'].filter(p => S.supported.has(p) && !core.includes(p));",
"""  const MID = ['03', '23', '24', '34', '3C', '3D', '3E', '3F', '49', '0B', '04'].filter(p => S.supported.has(p) && !core.includes(p));
  // R69: fuel trims one per cycle on a petrol car (were every ~20 s); timing and lambda every cycle under load
  const TRIM = elm.diesel || P.fuel === 'diesel' ? [] : ['06', '07', '08', '09'].filter(p => S.supported.has(p));
  const LOADX = ['0E', '34', '24'].filter(p => S.supported.has(p) && !core.includes(p));""")
        s = rep(s, "  const others = [...S.supported].filter(p => !SKIP.has(p) && !ONCE.includes(p) && !core.includes(p) && !MID.includes(p) && p !== '11').sort();",
                   "  const others = [...S.supported].filter(p => !SKIP.has(p) && !ONCE.includes(p) && !core.includes(p) && !MID.includes(p) && !TRIM.includes(p) && p !== '11').sort();")
        s = rep(s, "    if (rot.length) list.push(rot[cycle % rot.length]);\n",
"""    if (rot.length) list.push(rot[cycle % rot.length]);
    if (TRIM.length) list.push(TRIM[cycle % TRIM.length]);
    if (LOADX.length && Math.max(S.values.load ?? 0, S.values.throttle ?? 0) >= 60) for (const p of LOADX) if (!list.includes(p)) list.push(p);
""")
    else:
        s = rep(s, "    else if (c === 'ATRV') { const m = (resp || '').match(",
"""    else if (/^0103/.test(c)) {   // R69: fuel system status (1 open loop cold, 2 closed loop, 4 open loop load/decel, 8 open loop fault, 16 closed loop with a fault)
      const m = String(resp || '').replace(/\\s/g, '').toUpperCase().match(/4103([0-9A-F]{2})/);
      if (m) { const a = parseInt(m[1], 16); ev.push({ t, k: 'fuelsys', v: a }); dec = 'Fuel system: ' + (a & 18 ? 'closed loop' : a & 1 ? 'open loop (warming up)' : a & 4 ? 'open loop (load or fuel cut)' : a & 8 ? 'open loop (fault)' : 'code ' + a); }
    }
    else if (c === 'ATRV') { const m = (resp || '').match(""")
        old_a = s.index("  if ((q = R('fuel_mixture'))) {"); old_b = s.index("  if ((q = R('banks_differ'))", old_a)
        s = s[:old_a] + r"""  if ((q = R('fuel_mixture'))) {
    // R69: only readings where the trim means something, and only when it lasts
    const b0 = +q.baseline_pct || 0, lim = q.max_pct, ltLim = q.ltft_pct ?? 8, warmC = q.warm_c ?? 70, minS = q.min_s ?? 60;
    const fs = H.fuelsys || [], lam = H.lambda || [];
    const usable = t => {
      const c = at(cool, t, 120000); if (c != null && c < warmC) return false;
      const f = at(fs, t, 30000); if (f != null && !(f & 18)) return false;               // known to be open loop
      const l = at(lam, t, 4000); if (l != null && l > 1.3) return false;                  // fuel cut on lift-off
      const now = at(load, t, 3000); if (now != null) for (let k = 1; k <= 5; k++) { const b = at(load, t - k * 1000, 3000); if (b != null && Math.abs(now - b) >= 25) return false; }
      return true;
    };
    for (const [tot, bank] of [[tot1, tot2 ? ' (bank 1)' : ''], [tot2, ' (bank 2)']]) if (tot)
      add(episodes(tot, p => Math.abs(p[1] - b0) > lim && usable(p[0]), 8), C.yellow, 'Fuel mixture off' + bank, e => 'total trim ' + (maxOf(e) - b0 > lim ? '+' + maxOf(e).toFixed(1) : minOf(e).toFixed(1)) + ' %' + (b0 ? ' (this car’s normal is ' + (b0 > 0 ? '+' : '') + b0 + ' %)' : '') + dur(e) + ' with the engine warm' + (maxOf(e) - b0 > lim ? ': running lean (air leak, airflow sensor, fuel pressure)' : ': running rich (injector, fuel pressure, purge valve)'), minS);
    for (const [lt, bank] of [[H.ltft, H.ltft2 ? ' (bank 1)' : ''], [H.ltft2, ' (bank 2)']]) if (lt && lt.length)
      add(episodes(lt, p => Math.abs(p[1]) > ltLim && usable(p[0]), 30), C.yellow, 'Long-term fuel trim off' + bank, e => 'long-term trim ' + (maxOf(e) > ltLim ? '+' + maxOf(e).toFixed(1) : minOf(e).toFixed(1)) + ' %' + dur(e) + ': the engine computer is correcting a lasting ' + (maxOf(e) > ltLim ? 'lean' : 'rich') + ' mixture', minS);
  }
""" + s[old_b:]
    open(p, 'w', encoding='utf-8').write(s); print('patched', p)

# follow-up (applied directly): episodes replaced by sustained(): usable readings only, a reading back in range ends it, skipped ones do not
# follow-up: long-term episodes judged first; total-trim episodes overlapping one are dropped (same cause)
