"""R55: the analysis app is the authority on alerts. Each drive's stored summary (and its alert count in the drive list) is
stamped with the release, the car's parameter version and the alert knowledge base it was judged with; when any of them has
changed since (a decoder fix like R54, new parameters, new rules) it is shown as out of date and recounted when the drive is opened."""
def rep(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a)); return s.replace(a, b)
p = 'analysis.html'
s = open(p, encoding='utf-8').read()
s = rep(s, "function driveSummary() {", """/* What a drive's alerts were judged with: release, the car's parameter version, the alert knowledge base (hashed) */
function judgeStamp() {
  const kb = kbStamp(); let h = 0; for (let i = 0; i < kb.length; i++) h = (h * 31 + kb.charCodeAt(i)) | 0;
  return [($('rel') && $('rel').textContent) || '', 'p' + ((typeof P !== 'undefined' && P && P.paramsVersion) || 0), 'k' + (h >>> 0).toString(36)].join('·');
}
function driveSummary() {""")
s = rep(s, "    alerts: RP.alerts.filter(a => !/^No data/.test(a.title)).length,",
           "    alerts: RP.alerts.filter(a => !/^No data/.test(a.title)).length, judged: judgeStamp(),")
s = rep(s, "if (!d.summary || d.summary.v !== 2 || (d.kind === 'stream'", "if (!d.summary || d.summary.v !== 2 || d.summary.judged !== judgeStamp() || (d.kind === 'stream'")
s = rep(s, """<span class="m">${s.alerts ? '<span class="al-n">' + s.alerts + ' !</span>' : ''}</span>""",
           """<span class="m">${s.alerts ? (s.judged === judgeStamp() ? '<span class="al-n">' + s.alerts + ' !</span>'
        : '<span class="al-n" style="opacity:.45" title="Counted with ' + escH(s.judged || 'an older release') + '. The release, the car\\u2019s parameters or the alert rules have changed since: open the drive to recount.">' + s.alerts + ' ?</span>') : ''}</span>""")
open(p, 'w', encoding='utf-8').write(s)
print('patched', p)
