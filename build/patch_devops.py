"""R63: review information about looked-up specs is for the team's agents, not for users. The analysis app no longer shows
the "· check specs" marker (R62), the confidence badge, "Could also be …", the lookup's note for the team, "checked by" or the
"Mark checked" button. Agents find the cars to check in the database view public.ops_spec_review (see the project doc
devops.md) and mark a car checked by setting cars.details.engine.reviewed = {by, at}, as the button used to.
What helps the user stays: the specs, weak points, maker readings, sources, editing, "Look up again", and the VIN-photo hint."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:80], s.count(a)); return s.replace(a, b)
p = 'analysis.html'; s = open(p, encoding='utf-8').read()
s = rep(s, """  const sel = $('carSel'); if (sel && STORE.kind === 'server') for (const o of sel.options) { const c = CARS.find(x => x.id === o.value); if (!c) continue;
    const base = ((c.fleet ? c.fleet + ' · ' : '') + c.name), r = reviewReasons(c); o.textContent = base + (r.length ? ' · check specs' : ''); o.title = r.join(' · '); }
  return;""", """  return;   // R63: which cars need checking is for agents (database view ops_spec_review), not shown to users""")
s = rep(s, """    '<div>Specs' + (e.confidence ? '<span class="conf ' + escH(e.confidence) + '">' + escH(e.confidence) + ' confidence</span>' : '') +
      (e.edited ? ' <span class="hint">· edited by ' + escH(e.edited.by || 'the team') + '</span>' : '') + (e.reviewed ? ' <span class="hint">· checked by ' + escH(e.reviewed.by || 'the team') + '</span>' : '') + '</div>' +""",
"""    '<div>Specs' + (e.edited ? ' <span class="hint">· edited by ' + escH(e.edited.by || 'the team') + '</span>' : '') + '</div>' +""")
s = rep(s, """    (e.alternatives && e.confidence !== 'high' ? '<div class="hint">Could also be: ' + escH(e.alternatives) + '</div>' : '') +
    (e.review_note ? '<div class="note">' + escH(e.review_note) + '</div>' : '') +
""", "")
s = rep(s, """      (why.length ? '<button class="sm primary" id="specOk" title="The specs are right: stop marking this car in the list">Mark checked</button>' : '') + '</div>' +""",
        """      '</div>' +""")
open(p, 'w', encoding='utf-8').write(s); print('patched', p)
