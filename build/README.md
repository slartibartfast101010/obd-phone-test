# Building a release

The earlier build scripts were lost, so the pages are their own source now. A release applies the patch modules here
to the pages at the previous release:

    python3 build/build.py --from <previous release commit> --release R46 --date "10 Dec 2026"

- `patch_common.py`: shared by both apps (car profile from the version-2 spec, maker-specific readings)
- `patch_phone.py`: phone app (spec lookup for a new car, testing and reading maker readings)
- `patch_analysis.py`: analysis app (per-car panels and alert limits, the spec box, Cars to check, automatic lookups)
- `test_*.py`: headless-Chrome checks with a simulated car (Playwright); run from this folder

For the next release, start from this release's commit and add new patch modules (or edit the pages directly and
commit them): the patches here only apply to the R45 pages.
