"""R66: Subaru mode (SSM) set up the way it last worked (5 Dec, old adapter: the second 01BF straight after a failed one
answered, with a 1 s reply timeout).
- reply timeout ATSTFF (1 s) instead of ATST7D (0.5 s), at init and after every wake-up, so reads get longer too
- after a 01BF with no answer, ask once more straight away before the next wake-up
- 6 tries instead of 4
- when standard OBD finds nothing and one of the account's cars has a Subaru-mode fingerprint, try SSM before the
  Toyota probe (about 40 s saved); the Toyota probe runs only if SSM didn't answer
- every SSM reply is logged raw, so a silent adapter can be told from a garbled one"""
def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:90], s.count(a)); return s.replace(a, b)
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "'ATSH8010F0', 'ATSRF0', 'ATST7D', 'ATSP3', 'ATIB48', 'ATBI']", "'ATSH8010F0', 'ATSRF0', 'ATSTFF', 'ATSP3', 'ATIB48', 'ATBI']")
s = rep(s, "'ATSH8010F0', 'ATSRF0', 'ATST7D', 'ATIB10', 'ATSP3']", "'ATSH8010F0', 'ATSRF0', 'ATSTFF', 'ATIB10', 'ATSP3']")
s = rep(s, """  for (let i = 0; i < 4 && !d; i++) {""", """  const N = 6;
  for (let i = 0; i < N && !d; i++) {""")
s = rep(s, """    const l = await at('01BF', 3000);
    d = l && ssmReply(l);
    if (!d || d[0] !== 0xFF) { d = null; this.log('  SSM: no init reply (try ' + (i + 1) + ' of 4)'); }""",
"""    for (let k = 0; k < 2 && !d; k++) {   // R66: on 5 Dec the second 01BF, straight after an unanswered one, got the reply
      const l = await at('01BF', 3000);
      this.log('  SSM: 01BF reply ' + (k ? '(asked again) ' : '') + JSON.stringify(l == null ? null : l.join(' | ')).slice(0, 200));
      d = l && ssmReply(l);
      if (d && d[0] !== 0xFF) d = null;
    }
    if (!d) this.log('  SSM: no init reply (try ' + (i + 1) + ' of ' + N + ')');""")
s = rep(s, """    if (!this.t.ssm) { try { await this.toyotaProbe(status); } catch (x) { this.log('Toyota probe: ' + x.message); } }
    if (await this.ssmInit(status)) return;""",
"""    // R66: a Subaru-mode car on this account: try SSM before the Toyota probe
    const ssmCar = (SRV_CARS || []).some(c => /SSM/.test((c.details && c.details.fingerprint && c.details.fingerprint.protocol) || ''));
    if (ssmCar && await this.ssmInit(status)) return;
    if (!this.t.ssm) { try { await this.toyotaProbe(status); } catch (x) { this.log('Toyota probe: ' + x.message); } }
    if (!ssmCar && await this.ssmInit(status)) return;""")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
