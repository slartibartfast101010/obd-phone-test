"""R67: Bluetooth channel choice. A stand-in OBDLink CX as seen on 20 Dec: 180A device info, FEF5 firmware update
(457871E8 answers any write with a backspace), FFF0 (FFF1 notify / FFF2 write = the adapter). Must use FFF1/FFF2 and
never write to FEF5. Plus a plain FFF0 clone and a Nordic UART adapter still work."""
import asyncio, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = r'''async (kind) => {
  const full = u => u.length === 4 ? '0000' + u.toLowerCase() + '-0000-1000-8000-00805f9b34fb' : u;
  const writes = [];
  const mk = (svc, uuid, props, answer) => { const c = { uuid: full(uuid), properties: Object.assign({ read: false, write: false, writeWithoutResponse: false, notify: false, indicate: false }, props), _l: [], svc };
    c.addEventListener = (n, f) => c._l.push(f); c.removeEventListener = (n, f) => { c._l = c._l.filter(x => x !== f); };
    c.startNotifications = async () => c; c.stopNotifications = async () => c; return c; };
  const say = (c, txt) => setTimeout(() => { const v = new DataView(new TextEncoder().encode(txt).buffer); c._l.forEach(f => f({ target: { value: v } })); }, 10);
  let svcs;
  if (kind === 'cx') {
    const dev = ['2A29', '2A24'].map(u => mk('180A', u, { read: true }));
    const n = mk('FEF5', '5F78DF94', { read: true, notify: true });
    const f = ['8082CAA8', '724249F0', '9D84B9A3'].map(u => mk('FEF5', u, { read: true, write: true }));
    const w = mk('FEF5', '457871E8', { read: true, write: true, writeWithoutResponse: true });
    const r1 = mk('FFF0', 'FFF1', { notify: true }), w2 = mk('FFF0', 'FFF2', { write: true, writeWithoutResponse: true });
    const hook = (c, fn) => { c.writeValue = c.writeValueWithoutResponse = async (b) => { writes.push(c.svc); fn(new TextDecoder().decode(b)); }; };
    [...f, w].forEach(c => hook(c, () => say(n, '\b')));
    hook(w2, t => { if (/ATI/.test(t)) say(r1, 'STN2255 v5.10.3\r\r>'); });
    svcs = [['180A', dev], ['FEF5', [n, ...f, w]], ['FFF0', [r1, w2]]];
  } else if (kind === 'clone') {
    const r1 = mk('FFF0', 'FFF1', { notify: true, read: true }), w2 = mk('FFF0', 'FFF2', { write: true, writeWithoutResponse: true });
    w2.writeValue = w2.writeValueWithoutResponse = async (b) => { writes.push('FFF0'); say(r1, '\rATI\rELM327 v1.5\r\r>'); };
    svcs = [['180F', [mk('180F', '2A19', { read: true, notify: true })]], ['FFF0', [r1, w2]]];
  } else {
    const U = '6e400001-b5a3-f393-e0a9-e50e24dcca9e';
    const r = mk(U, '6e400003-b5a3-f393-e0a9-e50e24dcca9e', { notify: true }), w = mk(U, '6e400002-b5a3-f393-e0a9-e50e24dcca9e', { write: true });
    w.writeValue = w.writeValueWithoutResponse = async () => { writes.push('NUS'); say(r, 'ELM327 v2.1\r>'); };
    svcs = [[U, [r, w]]];
  }
  const t = new BleTransport(); const logs = []; t.log = m => logs.push(m);
  t.device = { name: kind, gatt: { connect: async () => ({ getPrimaryServices: async () => svcs.map(([u, cs]) => ({ uuid: full(u), getCharacteristics: async () => cs })) }), disconnect() {} } };
  await t._setup();
  return { info: t.portInfo, fef5: writes.filter(x => x === 'FEF5').length, logs: logs.filter(l => /using|probe/.test(l)).slice(0, 6) };
}'''
async def main():
    fails = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page()
        await pg.goto('file://' + os.path.join(ROOT, 'index.html')); await pg.wait_for_timeout(1200)
        for kind, want in [('cx', 'FFF1/FFF2'), ('clone', 'FFF1/FFF2'), ('nus', '6e400003/6e400002')]:
            r = await pg.evaluate(JS, kind); print(kind, r)
            if not r['info'] or not r['info'].endswith(want): fails.append(kind + ' channel')
            if kind == 'cx' and r['fef5']: fails.append('cx: wrote to the firmware-update service')
        await b.close()
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
asyncio.run(main())
