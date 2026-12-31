# Captures beside the artifact pictures (QAT-008)

Needs Python 3 with numpy and Pillow. From the repository root:

    python3 tools/check/captures/compare.py --captures <dir> --reference <dir> --out <dir>
    python3 -m unittest discover -s tools/check/captures

- **Captures** are named after the shot ids in `shots.json` (`hangar.png`, `cockpit.png` and so on), 1920 x 1080. Change `size` there if the game captures at another size.
- **References** are named as in section 12 of the style guide (`b_hangar.png`; `.jpg` and `.webp` also work). Never commit them.
- **Out** must be outside any git checkout, because the sheets contain the reference pictures. The tool refuses otherwise.

You get one `<shot>_compare.png` per shot, `index.html`, and `review.json` with the measures. Fill in the verdict and fix list on the page and press Save, which downloads a completed `review.json`. A folder whose `review.json` is filled in is never overwritten.

Exit code: 0, every capture is present and unflagged; 1, at least one is missing or flagged; 2, wrong use. A missing reference is reported but does not fail the run. `--only pad,street` checks some shots.

A capture is flagged when it is missing, unreadable, the wrong size, at least 97% one colour, at least 0.05% missing-texture magenta, partly see-through, the same frame as another shot, or the reference picture itself.

**Exit code 0 does not mean the picture looks right.** The tool cannot see bad shapes, wrong scale, missing objects, unreadable text, or a wrong camera. Near-black, blown-out, contrast and colour figures are shown but never fail a shot, since space is meant to be black. Milestone 1 also needs the clinic, but the guide has no picture of it. `b_cutaway` is a room plan, so check the layout against it by hand.
