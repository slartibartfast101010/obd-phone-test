"""R65: a graph whose colour zones had a missing threshold (NaN) made addColorStop throw on every frame (about 15 times a
second on 19 Dec, 2,500 log lines in 10 minutes on the 2006 Impreza and the Sprinter). Missing thresholds now collapse that
band instead of throwing."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:80], s.count(a)); return s.replace(a, b)
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "const gr = g.createLinearGradient(0, top, 0, bottom), H = bottom - top, f = v => Math.max(0, Math.min(1, (Y(v) - top) / H)), col = c => a == null ? c : c + a;",
        "const gr = g.createLinearGradient(0, top, 0, bottom), H = bottom - top, f = v => { const x = (Y(v) - top) / H; return Number.isFinite(x) ? Math.max(0, Math.min(1, x)) : 0; }, col = c => a == null ? c : c + a;")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
# the analysis app has the same zoneGrad: same guard there
