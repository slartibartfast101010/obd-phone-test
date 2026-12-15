"""R57: the analysis app goes to the sign-in page first when nobody is signed in, as the phone app does (it showed an empty page
with a browser-only car). Offline, or opened as a local file (tests, a saved copy), it still works signed out."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a)); return s.replace(a, b)
p = 'analysis.html'; s = open(p, encoding='utf-8').read()
s = rep(s, """    try { const { data } = await SB.auth.getSession(); USER = data.session ? data.session.user : null; } catch {}
    SB.auth.onAuthStateChange((ev, session) => {""", """    try { const { data } = await SB.auth.getSession(); USER = data.session ? data.session.user : null; } catch {}
    if (!USER && navigator.onLine !== false && location.protocol !== 'file:') { location.replace('signin.html?next=analysis.html'); return; }   // sign in first
    SB.auth.onAuthStateChange((ev, session) => {""")
s = rep(s, "  if (USER) { await SB.auth.signOut(); location.href = 'signin.html'; return; }",
           "  if (USER) { await SB.auth.signOut(); location.replace('signin.html?next=analysis.html'); return; }")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
