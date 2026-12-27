#!/usr/bin/env python3
"""Regression: scanned/image plans must snap to the dimension line, not nearby label ink.

The sample sheet draws a 20 ft line and the label 20'-0" just above it. A click a few
pixels off the line used to lock onto the darker text pixels on raster images.
"""
import sys, subprocess
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8766/'
H = 792
ok = True

def chk(n, c):
    global ok
    ok &= bool(c)
    print(('PASS ' if c else 'FAIL ') + n)

subprocess.run(['pdftoppm', '-r', '72', '-png', '-singlefile', '-f', '1', '-l', '1',
                'test/sample-plan.pdf', 'test/sample-scan'], check=True)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1600, 'height': 950})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL)
    pg.evaluate('localStorage.clear()')
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-scan.png')
    pg.wait_for_function('window.PM.proj')
    pg.wait_for_timeout(600)
    pg.evaluate('PMsnap.buildGeom(1)')
    pg.wait_for_function('PMsnap.geom[1] && PMsnap.geom[1].ready', timeout=15000)
    nseg = pg.evaluate('PMsnap.geom[1].segs.length')
    chk(f'image plan indexed axis lines ({nseg})', nseg >= 4)

    # Aim 6 page-px above the 20 ft line (PDF y=200 -> image y=592). Label ink sits nearer the aim.
    hit = pg.evaluate('''() => {
      const p = [300, 585.83];
      const r = PMsnap.geomSnapRadius(false);
      return PMsnap.findSnap(p, r, null, {mode: 'measure'});
    }''')
    print('findSnap', hit)
    chk('near-miss snap lands on the dimension line y~592, not the label',
        hit and abs(hit['p'][1] - 592) <= 1.5)

    def scr(x, y):
        r = pg.evaluate("(()=>{const r=document.querySelector('#svg').getBoundingClientRect();return [r.left,r.top]})()")
        z = pg.evaluate('PM.zoom')
        return r[0] + x * z, r[1] + (H - y) * z

    pg.click('#tools [data-tool=count]')
    x, y = scr(300, 200)
    pg.mouse.click(x, y - 6)
    pg.wait_for_timeout(120)
    q = pg.evaluate('PM.proj.items.at(-1).pts[0]')
    print('placed', q)
    chk(f'placed count snapped to line y={q[1]:.3f}', abs(q[1] - (H - 200)) <= 1.5)
    chk('no page errors ' + str(errs), not errs)
    b.close()

print('IMAGE SNAP PASS' if ok else 'IMAGE SNAP FAIL')
sys.exit(0 if ok else 1)
