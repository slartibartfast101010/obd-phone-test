# R50: a car's specs are looked up whenever the phone meets a car without a version-2 spec (not only a brand-new one),
# and after a set-up is saved without one; the rev graph says when the max-torque band isn't known yet.
from patch_phone import rep

def patch_lookup_common(s):
    s = rep(s, "  if (P.torque) label(g, P.torqueLabel, GW - 4, Y(P.torque[1]) - 5, C.t2, 'right');",
               "  if (P.torque) label(g, P.torqueLabel, GW - 4, Y(P.torque[1]) - 5, C.t2, 'right');\n"
               "  else label(g, 'Max torque band not known for this car yet', GW - 4, Y(P.zones.high) - 5, C.t2, 'right');")
    return s

def patch_lookup_phone(s):
    has = "(e => !!(e && (e.spec_version >= 2 || e.edited)))"
    # every car chosen for a drive: look up its spec if it hasn't a version-2 one (the server skips it if a lookup is running)
    s = rep(s, "  await useCarForDrive(r.data, 'new car');\n  lookupSpec(r.data.id);\n", "  await useCarForDrive(r.data, 'new car');\n")
    s = rep(s, "  loadCars().then(() => testMaker(car.id)).catch(() => {}); pump();",
               "  loadCars().then(() => testMaker(car.id)).catch(() => {}); pump();\n"
               "  if (!" + has + "(car.details && car.details.engine)) lookupSpec(car.id);")
    # a set-up saved without a full spec (lookup failed, or the profile was picked by hand): the server looks it up
    s = rep(s, "    showMsg('Saved <b>' + esc(patch.name) + '</b>.', 'ok');",
               "    showMsg('Saved <b>' + esc(patch.name) + '</b>.', 'ok');\n"
               "    if (!" + has + "(patch.details.engine)) lookupSpec(car.id);")
    return s
