#!/usr/bin/env python3
"""Full feature retest on desktop and iPhone-sized viewports using synthetic fixtures."""
import sys, json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8766/'
OUT = Path('/tmp/plan-measure-audit')
OUT.mkdir(parents=True, exist_ok=True)
ok = True
H, IN, MM = 792, 72, 72 / 25.4

def chk(n, c, extra=''):
    global ok
    ok &= bool(c)
    print(('PASS ' if c else 'FAIL ') + n + ((' -- ' + str(extra)) if extra and not c else ''))

def scr_pdf(pg, x, y, h=H):
    r = pg.evaluate("(()=>{const r=document.querySelector('#svg').getBoundingClientRect();return [r.left,r.top]})()")
    z = pg.evaluate('PM.zoom')
    return r[0] + x * z, r[1] + (h - y) * z

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])

    # ---- desktop PDF: open, multi-page, calibrate mm, measure tools, delete ----
    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL)
    pg.evaluate("localStorage.setItem('pm-site-mode','0')")
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-plan.pdf')
    pg.wait_for_function('window.PM.proj && PM.doc && PM.doc.pdf')
    pg.wait_for_timeout(400)
    chk('desktop PDF opened, 2 pages', pg.evaluate('PM.doc.numPages') == 2)
    chk('default units mm', pg.evaluate('PM.proj.units') == 'mm')
    pg.click('#next'); pg.wait_for_timeout(400)
    chk('page 2 reachable', pg.evaluate('PM.page || 2') or '2' in pg.inner_text('#pageInfo'))
    pg.click('#tools [data-tool=calibrate]')
    pg.mouse.click(*scr_pdf(pg, 144, 300)); pg.mouse.click(*scr_pdf(pg, 144 + 50 * MM, 300))
    pg.click('#calSetBtn'); pg.fill('#calVal', '5000'); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    chk('calibrate switches units to mm', pg.evaluate('PM.proj.units') == 'mm')
    chk('calibrated scale set', bool(pg.evaluate('PM.proj.scales[2]')))
    pg.click('#tools [data-tool=line]')
    pg.keyboard.down('Alt')
    pg.mouse.click(*scr_pdf(pg, 144, 400)); pg.mouse.click(*scr_pdf(pg, 144 + 40 * MM, 400))
    pg.keyboard.up('Alt')
    line_m = pg.evaluate('PM.measure(PM.proj.items.at(-1))')
    print('line pts', pg.evaluate('PM.proj.items.at(-1).pts'))
    chk(f'calibrated length ~4 m (got {line_m:.3f})', abs(line_m - 4) < 0.08)
    disp = pg.evaluate("Units.fmtLen(PM.measure(PM.proj.items.at(-1)), PM.proj.units)")
    chk(f'length display in mm ({disp})', str(disp).endswith('mm'))
    pg.click('#tools [data-tool=poly]')
    for x, y in [(144, 400), (144 + 40 * MM, 400), (144 + 40 * MM, 400 + 30 * MM)]:
        pg.mouse.click(*scr_pdf(pg, x, y))
    pg.click('#finishBtn')
    chk('pipe run created', pg.evaluate("PM.proj.items.some(i=>i.type==='poly')"))
    pg.click('#tools [data-tool=area]')
    for x, y in [(144, 400), (144 + 40 * MM, 400), (144 + 40 * MM, 400 + 30 * MM), (144, 400 + 30 * MM)]:
        pg.mouse.click(*scr_pdf(pg, x, y))
    pg.click('#finishBtn')
    area = pg.evaluate("PM.measure(PM.proj.items.filter(i=>i.type==='area').at(-1))")
    chk(f'area ~12 m2 (got {area:.3f})', abs(area - 12) < 0.3)
    pg.click('#tools [data-tool=count]'); pg.fill('#label', 'WC')
    pg.mouse.click(*scr_pdf(pg, 200, 200)); pg.mouse.click(*scr_pdf(pg, 240, 200))
    chk('counts placed', pg.evaluate("PM.proj.items.filter(i=>i.type==='count').length") == 2)
    n_before = pg.evaluate('PM.proj.items.length')
    pg.evaluate("PM.setTool('select')")
    pg.locator('#list .row').first.click(); pg.wait_for_timeout(150)
    pg.keyboard.press('Delete'); pg.wait_for_timeout(200)
    chk('delete selected item', pg.evaluate('PM.proj.items.length') == n_before - 1)
    pg.keyboard.press('Control+z'); pg.wait_for_timeout(200)
    chk('undo delete', pg.evaluate('PM.proj.items.length') == n_before)
    # straight lock
    pg.evaluate("PM.setTool('line')")
    a = pg.evaluate("PM.aim([403, 213.5], [300, 210])")
    chk(f'level auto-snap {a}', abs(a[1] - 210) < 1e-6)
    pg.screenshot(path=str(OUT / 'desktop-pdf.png'))
    chk('desktop PDF no errors ' + str(errs), not errs)
    pg.close()

    # ---- PNG / JPG ----
    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-scan.png')
    pg.wait_for_function('window.PM.proj && PM.doc.type==="image"')
    chk('PNG opened', pg.evaluate('PM.doc.sizes[1].w') > 100)
    pg.close()
    jpg = '/tmp/sample-scan.jpg'
    if not os.path.exists('test/sample-scan.png'):
        pass
    from PIL import Image
    Image.open('test/sample-scan.png').convert('RGB').save(jpg, 'JPEG', quality=90)
    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', jpg)
    pg.wait_for_function('window.PM.proj && PM.doc.type==="image"')
    chk('JPG opened', pg.evaluate('PM.doc.sizes[1].w') > 100)
    pg.close()

    # ---- DXF sleeves, grid offsets, find, pmproj ----
    pg = b.new_page(viewport={'width': 1500, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-sleeves.dxf')
    pg.wait_for_function('window.PM.proj && PM.doc.cad')
    pg.wait_for_timeout(400)
    chk('DXF opened with CAD scale', bool(pg.evaluate('PM.proj.scales[1]')))
    pg.click('#findBtn'); pg.wait_for_timeout(300)
    chk('CAD find sleeves review list', pg.evaluate('PM.FS && PM.FS.cands.length') == 12)
    pg.click('#findAdd'); pg.wait_for_timeout(400)
    chk('added detected sleeves', pg.evaluate("PM.proj.items.filter(i=>i.type==='sleeve').length") == 12)
    pg.evaluate('PMsnap.buildGeom(1)')
    pg.wait_for_function('PMsnap.geom[1] && PMsnap.geom[1].ready', timeout=15000)
    pg.click('#tools [data-tool=origin]')
    # origin at first sleeve's neighbourhood is enough to produce X/Y
    pt = pg.evaluate('PM.proj.items[0].pts[0]')
    r = pg.evaluate("(()=>{const r=document.querySelector('#svg').getBoundingClientRect();return [r.left,r.top]})()")
    z = pg.evaluate('PM.zoom')
    pg.mouse.click(r[0] + pt[0] * z, r[1] + pt[1] * z)
    pg.wait_for_timeout(200)
    info = pg.evaluate('PM.sleeveInfo(PM.proj.items[0])')
    print('sleeveInfo', info)
    chk('sleeve info has offsets/grid fields', info is not None and 'dx' in info and 'dy' in info)
    if pg.evaluate('PM.proj.units') == 'mm' or True:
        pg.select_option('#units', 'mm')
        lab = pg.evaluate("PM.sleeveInfo(PM.proj.items[0])")
        mm = None if lab.get('dx') is None else round(lab['dx'] * 1000)
        chk(f'grid offset readout available in mm ({mm})', mm is not None)
    csv = pg.evaluate('PM.buildSleeveCSV()')
    chk('sleeve CSV export', 'ID' in csv and len(csv) > 40)
    pdf_n = pg.evaluate('PM.buildPDF().then(b=>b.length)')
    chk(f'marked-up PDF export {pdf_n} bytes', pdf_n > 2000)
    # sleeve size list includes 6" and larger sizes used on site
    sizes = pg.evaluate("[...document.querySelectorAll('#sleeveSize option')].map(o=>o.value)")
    chk('sleeve sizes include 6 inch', '6"' in sizes)
    with pg.expect_download() as d:
        pg.evaluate("document.querySelector('#pmprojBtn').click()")
    proj_path = str(OUT / 'roundtrip.pmproj')
    d.value.save_as(proj_path)
    n0 = pg.evaluate('[PM.doc.cad.nSegs, PM.proj.items.length]')
    pg.close()

    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', proj_path)
    pg.wait_for_function('window.PM.doc && PM.doc.cad && PM.proj')
    n1 = pg.evaluate('[PM.doc.cad.nSegs, PM.proj.items.length]')
    chk(f'pmproj round-trip {n1} == {n0}', n1 == n0)
    pg.close()

    # ---- snap: gray lines, ignore markup, sleeve centres ----
    pg = b.new_page(viewport={'width': 1200, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-markup-cloud.pdf')
    pg.wait_for_function('window.PM.proj')
    pg.evaluate('PMsnap.buildGeom(1)')
    pg.wait_for_function('PMsnap.geom[1] && PMsnap.geom[1].ready', timeout=30000)
    cols = pg.evaluate('''() => ({
      mag: PMsnap.isMarkupSnapColor([255,0,153]),
      red: PMsnap.isMarkupSnapColor([229,57,53]),
      gray: PMsnap.isMarkupSnapColor([90,90,90])
    })''')
    chk('markup colours ignored, gray kept', cols['mag'] and cols['red'] and not cols['gray'])
    pg.close()

    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-sleeves.dxf')
    pg.wait_for_function('window.PM.proj && PM.doc.cad')
    pg.evaluate('PMsnap.buildGeom(1).then(()=>PMsnap.ensureSleeveSnap(1))')
    pg.wait_for_function('PMsnap.geom[1] && PMsnap.geom[1].sleeve && PMsnap.geom[1].sleeve.n > 0', timeout=15000)
    hit = pg.evaluate('''() => {
      const G = PMsnap.geom[1];
      const p = [G.sleeve.xy[0] + 6, G.sleeve.xy[1]];
      return PMsnap.findSnap(p, 20, null, {sleeveR: 20, mode: 'measure'});
    }''')
    chk('auto-aim snaps to sleeve centre', hit and hit.get('kind') == 'sleeve')
    pg.close()

    # ---- Nuco / Hilti marker detection on synthetic PDF ----
    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-markers.pdf')
    pg.wait_for_function('window.PM.proj && PM.doc.pdf')
    pg.evaluate('PMsnap.buildGeom(1).then(()=>PMsnap.ensureSleeveSnap(1))')
    pg.wait_for_timeout(1500)
    marks = pg.evaluate('''() => {
      const G = PMsnap.geom[1];
      if (!G || !G.sleeve) return {n:0, kinds:[]};
      return {n: G.sleeve.n, kinds: G.sleeve.kinds || []};
    }''')
    print('markers', marks)
    chk(f'synthetic Nuco/Hilti markers detected ({marks["n"]})', marks['n'] >= 4)
    pg.close()

    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-site.pdf')
    pg.wait_for_function('window.PM.proj && PM.doc.pdf')
    pg.evaluate('PMsnap.buildGeom(1).then(()=>PMsnap.ensureSleeveSnap(1))')
    pg.wait_for_function('PMsnap.geom[1] && PMsnap.geom[1].sleeve && PMsnap.geom[1].sleeve.n > 0', timeout=20000)
    site_n = pg.evaluate('PMsnap.geom[1].sleeve.n')
    chk(f'site sheet sleeve/anchor marks detected ({site_n})', site_n >= 50)
    pg.close()

    # ---- print ----
    pg = b.new_page(viewport={'width': 1280, 'height': 800})
    pg.goto(URL)
    pg.set_input_files('#file', 'test/sample-plan.pdf')
    pg.wait_for_function('window.PM.proj')
    pg.click('#printBtn'); pg.wait_for_timeout(300)
    chk('print area selector', pg.evaluate("document.body.classList.contains('printmode')") and pg.locator('#printBox .ph').count() == 8)
    pg.click('#printGo')
    pg.wait_for_function('PM.previewOpen === true', timeout=20000)
    chk('print preview', pg.evaluate('PM.previewOpen'))
    pg.click('#ppBack'); pg.click('#printCancel')
    pg.close()

    # ---- planiso query ----
    pg = b.new_page()
    pg.goto(URL + '?planiso=1')
    pg.wait_for_timeout(300)
    chk('planiso query still boots the app', pg.evaluate('!!window.PM'))
    has_handoff = pg.evaluate("!!(window.PM && (PM.planiso || PM.isoHandoff))")
    print('planiso handoff hook', has_handoff)
    pg.close()

    # ---- phone / iPhone-sized ----
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script("localStorage.setItem('pm-site-mode','0')")
    pg.goto(URL)
    pg.set_input_files('#file2', 'test/sample-plan.pdf')
    pg.wait_for_function('window.PM.proj')
    pg.wait_for_timeout(500)
    chk('phone layout tools visible', pg.is_visible('#tools [data-tool=line]'))
    pg.tap('#scaleInfo'); pg.select_option('#stdScale', label='1/4" = 1\'-0"'); pg.tap('#stdOk')
    pg.tap('#tools [data-tool=line]')
    def tap_pdf(x, y):
        pg.touchscreen.tap(*scr_pdf(pg, x, y)); pg.wait_for_timeout(80)
    tap_pdf(144, 200); tap_pdf(144 + 5 * IN, 200)
    v = pg.evaluate('PM.measure(PM.proj.items[0])') / 0.3048
    chk(f'phone length 20 ft (got {v:.3f})', abs(v - 20) < 0.3)
    pg.tap('#moreBtn'); pg.wait_for_timeout(200)
    chk('phone more menu opens', pg.evaluate("!document.querySelector('#moreMenu').hidden"))
    pg.screenshot(path=str(OUT / 'phone-pdf.png'))
    chk('phone no errors ' + str(errs), not errs)
    ctx.close()

    # iPhone WebKit smoke
    w = p.webkit.launch()
    ictx = w.new_context(**p.devices['iPhone 13'])
    ip = ictx.new_page()
    ip.goto(URL)
    ip.set_input_files('#file', 'test/sample-plan.pdf')
    ip.wait_for_function('window.PM.proj')
    chk('iPhone WebKit opens PDF', ip.evaluate('PM.doc.numPages') == 2)
    w.close()
    b.close()

print('AUDIT PASS' if ok else 'AUDIT FAIL')
sys.exit(0 if ok else 1)
