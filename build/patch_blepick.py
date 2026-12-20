"""R67: OBDLink CX (20 Dec). It offers FEF5 (Dialog SUOTA firmware update), 180A (device info) and FFF0 (FFF1 notify /
FFF2 write, the adapter). The app tried FEF5's characteristics first, took a stray backspace as a reply to ATI and used
the firmware-update channel. Now: services that are never a serial port (firmware update, device info, battery, generic)
are skipped; known adapter services are tried first, FFF0 first of all; and a probe counts only with a real ELM/STN reply
(the '>' prompt, ELM, STN, OK or '?')."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:90], s.count(a)); return s.replace(a, b)
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, """    const services = await server.getPrimaryServices().catch(() => []);
    const same = [], all = { rx: [], tx: [] };
    for (const s of services) {""",
"""    const services0 = await server.getPrimaryServices().catch(() => []);
    // R67: never a serial port: Dialog firmware update (FEF5), Nordic DFU (FE59), device info (180A), battery (180F),
    // generic access/attribute (1800/1801), immediate alert (1802), link loss (1803), tx power (1804)
    const NOT_SERIAL = ['FEF5', 'FE59', '180A', '180F', '1800', '1801', '1802', '1803', '1804'];
    const pref = u => { const k = shortUuid(u); const i = ['FFF0', 'E7810A71', 'FFE0', '18F0', '49535343', '6E400001', 'FFB0', 'AE30', 'BEEF'].indexOf(k.toUpperCase()); return i < 0 ? 99 : i; };
    const services = services0.slice().sort((a, b) => pref(a.uuid) - pref(b.uuid));
    const same = [], all = { rx: [], tx: [] };
    for (const s of services) {""")
s = rep(s, """      const rxs = chars.filter(c => c.properties.notify || c.properties.indicate);""",
"""      if (NOT_SERIAL.includes(shortUuid(s.uuid).toUpperCase())) continue;
      const rxs = chars.filter(c => c.properties.notify || c.properties.indicate);""")
s = rep(s, """    if (!got) { try { await p.rx.stopNotifications(); } catch {} }
    return !!got;""",
"""    const real = /[>?]|ELM|STN|OK/i.test(got);   // R67: a stray byte (the CX's firmware-update channel sent a backspace) is not a reply
    if (got && !real) this._log('BLE probe ' + tag + ': not an adapter reply, skipped');
    if (!real) { try { await p.rx.stopNotifications(); } catch {} }
    return real;""")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
