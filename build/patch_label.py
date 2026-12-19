"""R60: the drive's label comes from the car, not from the engine profile last chosen on the phone. Until the car is
recognised the drive is labelled "Car not recognised yet · <connection>"; when the phone recognises (or creates) the car it
rewrites the label to "<car name> · <connection>", also on the server if the drive is already there. The phone uses the
generic petrol or diesel profile until the car is known, so another car's profile (e.g. the old Audi default) is never used."""
def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:80], s.count(a)); return s.replace(a, b)
p = 'index.html'; s = open(p, encoding='utf-8').read()
s = rep(s, "  startRec(P.short + ' · ' + tr.label);", "  startRec('Car not recognised yet · ' + tr.label);")
s = rep(s, "$('btnRec').onclick = () => S.recording ? stopRec(true) : startRec(P.short + ' · ' + (S.transport ? S.transport.label : ''));",
        "$('btnRec').onclick = () => S.recording ? stopRec(true) : startRec((REC.extra && REC.extra.carName ? REC.extra.carName : 'Car not recognised yet') + ' · ' + (S.transport ? S.transport.label : ''));")
# until the car is known: the generic profile for the engine type the car reports
s = rep(s, "  S.supported = elm.supported; S.otherEcus", "  { const g = elm.diesel ? 'diesel' : 'petrol'; if (PROFILES[g] && P !== PROFILES[g]) setProfile(g, true); }   // R60: generic until the car is known\n  S.supported = elm.supported; S.otherEcus")
s = rep(s, "  REC.extra = { carId: car.id, carName: car.name }; IDENT.state = 'done'; IDENT.how = how; IDENT.warned = false;",
        "  REC.extra = { carId: car.id, carName: car.name }; IDENT.state = 'done'; IDENT.how = how; IDENT.warned = false;\n"
        "  if (S.recording) { REC.label = car.name + ' · ' + (S.transport ? S.transport.label : 'phone'); REC.extra.label = REC.label; }   // R60: the drive is named after the car")
s = rep(s, "        s.driveId = r.data.id; await patchSession(s.id, { driveId: s.driveId });\n      }",
        "        s.driveId = r.data.id; s.sentLabel = s.label; await patchSession(s.id, { driveId: s.driveId, sentLabel: s.label });\n      }\n"
        "      else if (s.label && s.label !== s.sentLabel) {   // R60: the label changed once the car was recognised\n"
        "        const r = await SB.from('drives').update({ source: s.label }).eq('id', s.driveId);\n"
        "        if (!r.error) { s.sentLabel = s.label; await patchSession(s.id, { sentLabel: s.label }); }\n      }")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
s = rep(s, "      if (!todo.length && (s.serverEnded || !s.ended) && s.driveId) continue;", "      if (!todo.length && (s.serverEnded || !s.ended) && s.driveId && (!s.label || s.label === s.sentLabel)) continue;")  # applied by sed in R60
