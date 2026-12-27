#!/usr/bin/env python3
"""Regression: a small PDF with Nuco circles and Hilti squares must keep vector detections.

The old scanner discarded every vector hit unless at least 10 were found, so a sheet
with a handful of sleeves fell back to a weaker raster pass.
"""
import sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8766/'
ok = True

def chk(n, c):
    global ok
    ok &= bool(c)
    print(('PASS ' if c else 'FAIL ') + n)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-markers.pdf')
    pg.wait_for_function('window.PM.proj && PM.doc && PM.doc.pdf')
    pg.wait_for_timeout(600)
    pg.evaluate('PMsnap.buildGeom(1).then(()=>PMsnap.ensureSleeveSnap(1))')
    pg.wait_for_function('PMsnap.geom[1] && PMsnap.geom[1].sleeve && PMsnap.geom[1].sleeve.complete', timeout=20000)
    info = pg.evaluate('''() => {
      const s = PMsnap.geom[1].sleeve;
      const kinds = s.kinds || [];
      return { n: s.n, circles: kinds.filter(k => k === 'circle').length, squares: kinds.filter(k => k === 'square').length, kinds };
    }''')
    print(info)
    chk(f'vector circles detected ({info["circles"]})', info['circles'] >= 3)
    chk(f'vector squares detected ({info["squares"]})', info['squares'] >= 3)
    # Snap to the first Nuco circle centre (200, 292 in page coords: PDF y=500, H=792)
    hit = pg.evaluate("PMsnap.findSnap([200, 292], 16, null, {sleeveR: 16, mode: 'measure'})")
    chk('snap locks to a detected marker centre', hit and hit.get('kind') == 'sleeve')
    chk('no page errors ' + str(errs), not errs)
    b.close()

print('MARKER DETECT PASS' if ok else 'MARKER DETECT FAIL')
sys.exit(0 if ok else 1)
