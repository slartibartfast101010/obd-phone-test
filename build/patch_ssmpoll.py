"""R68: Subaru-mode readings (20 Dec, OBDLink CX on Dylan's 2005 Impreza RS: the ECU answered 01BF, SSM ID A11001,
ROM 3D52103005, then no reading request was ever answered). On 5 Dec (old clone, the other 2005) the same: the first
request after a successful init was the block read A0, then nothing. Likely: this ECU doesn't support A0 and goes quiet
after it, and the poll kept alternating A0 with single reads.
New loop: single-address reads (A8) only, no block read; first read straight after init with no wake-up; after 3
unanswered reads, a K-line wake-up before each read, back to direct after 3 more; every 8th failure re-sends 01BF (known
to be answered) and reads straight after. Addresses rotate (rpm, coolant, speed, load, throttle, intake temp), each value
kept, so readings build up. Every reply is logged raw for the first answered reads and every failure."""
import re
p = 'index.html'; s = open(p, encoding='utf-8').read()
a = s.index('async function ssmPollLoop() {'); b = s.index('// car identity: an SSM car has no VIN', a)
new = r'''async function ssmPollLoop() {
  // R68: single-address reads only (A8); see build/patch_ssmpoll.py for the reasoning
  const elm = S.elm, cur = {}, order = [0x0E, 0x0F, 0x08, 0x10, 0x0E, 0x0F, 0x07, 0x15, 0x12];
  let i = 0, fails = 0, okN = 0, wake = false, logged = 0;
  const put = obj => { for (const [k, v] of Object.entries(obj)) if (Number.isFinite(v)) setValue(k, v); };
  const raw = async (c, t) => { try { return (await elm.send(c, t)).join(' | '); } catch (e) { return 'error: ' + e.message; } };
  while (S.running && S.elm === elm) {
    if (S.dtcBusy) await S.dtcBusy;
    let ok = false;
    try {
      if (fails > 0 && fails % 8 === 0) {
        const r = await raw('01BF', 3000);
        logLine('SSM: re-identify 01BF → ' + (ssmReply(r) ? 'answered' : JSON.stringify(r.slice(0, 80))));
      } else if (wake) await elm.ssmWake();
      const a = order[i % order.length], t = Date.now();
      const r = await raw('05A800' + ssmHex(a, 6), 1500), d = ssmReply(r);
      if (d && d[0] === 0xE8 && d.length >= 2) { cur[a] = d[1]; ok = true; i++; put(ssmDecode(cur)); }
      if (!ok || okN < 5) { if (logged++ < 200) logLine('SSM: read 0x' + ssmHex(a, 2) + (wake ? ' after a wake-up' : ' direct') + ' → ' + JSON.stringify(String(r).slice(0, 80)) + ' (' + (Date.now() - t) + ' ms)'); }
    } catch (e) { logLine('SSM: ' + e.message); }
    if (ok) { if (fails) logLine('SSM: reads answered again (' + (wake ? 'with' : 'without') + ' wake-ups)'); fails = 0; okN++; S.errStreak = 0; }
    else {
      fails++; S.errStreak = (S.errStreak || 0) + 1;
      if (fails % 3 === 0 && fails % 8 !== 0) { wake = !wake; logLine('SSM: ' + fails + ' reads unanswered, now ' + (wake ? 'with a wake-up before each' : 'without wake-ups')); }
    }
    if (S.errStreak === 15) showMsg('<b>The car has stopped answering.</b> Is the ignition still on? Still trying.', 'err');
    if (S.errStreak >= 40) { recover(false); return; }
    if (S.errStreak === 0 && $('msgBanner').textContent.startsWith('The car has stopped')) showMsg('');
    await new Promise(r => setTimeout(r, 0));
  }
}

'''
s = s[:a] + new + s[b:]
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
