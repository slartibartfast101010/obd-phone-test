#!/usr/bin/env python3
"""Builds a release of the phone app (index.html) and the analysis app (analysis.html).

The earlier build scripts were lost, so the pages themselves are now the source: each release applies the patch
modules in this folder to the pages at the previous release (git tag or commit given as --from) and writes the new
pages over index.html and analysis.html. Every patch checks that the text it replaces occurs exactly once.

  python3 build/build.py --from e107453 --release R51 --date "10 Dec 2026"   (R45 pages + all patches)
"""
import argparse, re, subprocess, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from patch_common import patch_common
from patch_phone import patch_phone
from patch_analysis import patch_analysis, patch_analysis_html
from patch_trims import patch_trims_common, patch_trims_analysis
from patch_lookup import patch_lookup_common, patch_lookup_phone
import patch_params as PP
from patch_ev import patch_ev_common, patch_ev_phone, patch_ev_analysis, patch_ev_analysis_html

SCRIPT = re.compile(r'(<script[^>]*>)([\s\S]*?)(</script>)')

def app_script(html, fn):
    """Apply fn to the app's own script (the one starting with 'use strict'), not the bundled Supabase library."""
    parts, done = [], False
    def sub(m):
        nonlocal done
        if m.group(2).lstrip().startswith("'use strict'"):
            done = True
            return m.group(1) + fn(m.group(2)) + m.group(3)
        return m.group(0)
    out = SCRIPT.sub(sub, html)
    assert done, 'app script not found'
    return out

def relabel(html, rel, date):
    html = re.sub(r'title="Release R\d+, [^"]*">R\d+<', f'title="Release {rel}, {date}">{rel}<', html)
    html = re.sub(r'(Twofarms Telemetry · )R\d+(?=<)', r'\g<1>' + rel, html)
    html = re.sub(r'(margin-left:6px">)R\d+(?=</span>)', r'\g<1>' + rel, html)
    return html

def main():
    a = argparse.ArgumentParser(); a.add_argument('--from', dest='src', required=True); a.add_argument('--release', required=True); a.add_argument('--date', required=True)
    o = a.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    show = lambda f: subprocess.check_output(['git', '-C', root, 'show', o.src + ':' + f]).decode('utf8')
    phone = app_script(show('index.html'), lambda s: PP.phone(patch_lookup_phone(patch_ev_phone(patch_phone(PP.common(patch_lookup_common(patch_trims_common(patch_ev_common(patch_common(s))))))))))
    analysis = app_script(PP.analysis_html(patch_ev_analysis_html(patch_analysis_html(show('analysis.html')))), lambda s: PP.analysis(patch_trims_analysis(patch_ev_analysis(patch_analysis(PP.common(patch_lookup_common(patch_trims_common(patch_ev_common(patch_common(s))))))))))
    for name, html in [('index.html', phone), ('analysis.html', analysis)]:
        html = relabel(html, o.release, o.date)
        open(os.path.join(root, name), 'w').write(html)
        print(name, len(html), 'bytes')
    open(os.path.join(root, 'RELEASE'), 'w').write(o.release + '\n')

if __name__ == '__main__':
    main()
