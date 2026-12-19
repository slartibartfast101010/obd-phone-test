"""R61: (1) The new adapter returns after the first reply even when told to wait a full second (19 Dec: the ATSTFF 0100 came
back in 158 ms with the engine only), so waiting can't find the gearbox. When only the engine answers on 11-bit CAN, the phone
now asks the usual gearbox address directly once (ATSH7E1 + 0100, headers on) and keeps it if it answers.
(2) R60 rewrote the server label of drives recorded before R60 with their old local label (the 19 Dec Sprinter drive went back
to "Audi A4 1.8T"). The label is now only rewritten when this connection recognised the car."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:80], s.count(a)); return s.replace(a, b)
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, """        try { ids = ids.concat(parse(Elm.hex(await this.send('0100', 3000)))); } finally { await this.send('ATST32'); await this.send('ATAT1'); }
      }""", """        try { ids = ids.concat(parse(Elm.hex(await this.send('0100', 3000)))); } finally { await this.send('ATST32'); await this.send('ATAT1'); }
      }
      if (!ids.includes('7E9')) {   // some adapters pass on only the first reply however long they wait: ask the gearbox's usual address directly
        try { await this.send('ATSH7E1'); ids = ids.concat(parse(Elm.hex(await this.send('0100', 2000)))); } catch {}
        finally { try { await this.send('ATSH7DF'); } catch {} }
      }""")
s = rep(s, "  if (S.recording) { REC.label = car.name + ' · ' + (S.transport ? S.transport.label : 'phone'); REC.extra.label = REC.label; }",
        "  if (S.recording) { REC.label = car.name + ' · ' + (S.transport ? S.transport.label : 'phone'); REC.extra.label = REC.label; REC.extra.relabel = true; }")
s = rep(s, "      else if (s.label && s.label !== s.sentLabel) {   // R60: the label changed once the car was recognised",
        "      else if (s.relabel && s.label && s.label !== s.sentLabel) {   // R60/R61: the label changed once this connection recognised the car")
s = rep(s, "if (!todo.length && (s.serverEnded || !s.ended) && s.driveId && (!s.label || s.label === s.sentLabel)) continue;",
        "if (!todo.length && (s.serverEnded || !s.ended) && s.driveId && (!s.relabel || s.label === s.sentLabel)) continue;")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)

# Applied in the same release: the direct check covers both usual addresses (engine 7E0→7E8 and gearbox 7E1→7E9), since with a
# first-reply-only adapter either can be the one missing.
