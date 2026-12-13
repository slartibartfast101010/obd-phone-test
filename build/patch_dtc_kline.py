"""R54: fault codes were mis-read on K-line cars (KWP/ISO 9141), e.g. the 2006 Impreza showed P0201 (injector) and P2801
that it doesn't have. While still searching, the adapter answered the protocol question with A6 (CAN), and a second later
A5 (KWP). The apps took the first answer and stripped a CAN "count byte" that K-line replies don't have, which shifted
every code by one byte: 43 03 28 01 02 01 13 is P0328 P0102 P0113, not count 3 + P2801 P0201.

Now each reply is judged by its own length: after the 43/47/4A byte a CAN reply is a count byte plus 2 bytes per code
(an odd number of bytes); a K-line or J1850 reply is always 6 bytes, 3 codes, no count. Both apps, live and recorded."""
def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:70], s.count(a)); return s.replace(a, b)

HELPER = """
/* A mode 03/07/0A reply after its 43/47/4A byte. CAN starts with a count byte (count + 2 bytes per code: an odd number of
   bytes); K-line and J1850 replies are always 6 bytes, 3 codes, no count. Judged from the reply itself, not the protocol
   reported: an adapter still searching can say CAN (A6) before settling on KWP (A5). */
function dtcBytes(f) { return (f.length / 2) % 2 === 1 ? f.slice(2) : f; }
"""
LIVE_OLD = """      if (this.isCan === true || (this.isCan == null && (f.length / 2) % 2 === 1)) f = f.slice(2);  // CAN count byte"""
LIVE_NEW = """      f = dtcBytes(f);  // CAN count byte, when there is one"""

for p in ('index.html', 'analysis.html'):
    s = open(p, encoding='utf-8').read()
    i = s.index('function dtcFrom(b0, b1) {'); j = s.index('\n}\n', i) + 3
    s = s[:j] + HELPER + s[j:]
    s = rep(s, LIVE_OLD, LIVE_NEW)
    if p == 'analysis.html':
        s = rep(s, """    const dpn = RP.rec.find(r => /^ATDPN$/i.test(String(r.a).trim()) && r.b), isCan = dpn ? /[6-9]\\s*$/.test(String(dpn.b).trim()) : null;
""", "")
        s = rep(s, """        if (isCan === true || (isCan == null && (f.length / 2) % 2 === 1)) f = f.slice(2);
""", """        f = dtcBytes(f);
""")
    open(p, 'w', encoding='utf-8').write(s)
    print('patched', p)
