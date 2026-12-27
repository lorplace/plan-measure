#!/usr/bin/env python3
"""Offline PWA: service worker registers, precaches every runtime asset, and the
app reloads + measures a synthetic plan with the browser offline."""
import sys, json
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8766/'
ok = True

def chk(n, c, extra=''):
    global ok
    ok &= bool(c)
    print(('PASS ' if c else 'FAIL ') + n + ((' -- ' + extra) if extra and not c else ''))

PRECACHE = [
    './', './index.html', './style.css', './app.js', './units.js', './cad.js', './cadworker.js',
    './sw.js', './manifest.webmanifest', './icon.svg', './icon-180.png', './icon-192.png', './icon-512.png',
    './fonts/barlow-semi-condensed-latin-400-normal.woff2',
    './fonts/barlow-semi-condensed-latin-500-normal.woff2',
    './fonts/barlow-semi-condensed-latin-600-normal.woff2',
    './fonts/barlow-semi-condensed-latin-700-normal.woff2',
    './lib/pdf.min.js', './lib/pdf-lib.min.js', './lib/pdf.worker.min.js', './lib/dxf-parser.js',
    './lib/dwg/dist/libredwg-web.js', './lib/dwg/wasm/libredwg-web.js', './lib/dwg/wasm/libredwg-web.wasm',
    './lib/dwg/NOTICE.txt',
]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1280, 'height': 800})
    pg = ctx.new_page()
    errs, external = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('request', lambda r: external.append(r.url) if not r.url.startswith(URL.rstrip('/')) and not r.url.startswith('blob:') and not r.url.startswith('data:') else None)
    pg.goto(URL)
    pg.wait_for_function('navigator.serviceWorker && navigator.serviceWorker.controller || true')
    # First load registers the worker; wait until it is installed and controlling.
    pg.evaluate('''async () => {
      const reg = await navigator.serviceWorker.register('./sw.js');
      await navigator.serviceWorker.ready;
      if (!navigator.serviceWorker.controller) {
        await new Promise(res => navigator.serviceWorker.addEventListener('controllerchange', res, {once: true}));
      }
      return !!(reg.active || navigator.serviceWorker.controller);
    }''')
    ready = pg.evaluate('''async () => {
      const reg = await navigator.serviceWorker.ready;
      return { scope: reg.scope, active: !!(reg.active), controller: !!navigator.serviceWorker.controller };
    }''')
    print('sw', ready)
    chk('service worker registered and active', ready.get('active'))
    chk('service worker controlling the page', ready.get('controller'))

    cached = pg.evaluate('''async (urls) => {
      const keys = await caches.keys();
      const name = keys.find(k => k.startsWith('plan-measure-'));
      if (!name) return { keys, missing: urls, statuses: {} };
      const cache = await caches.open(name);
      const missing = [], statuses = {};
      for (const u of urls) {
        const hit = await cache.match(u, { ignoreSearch: true });
        statuses[u] = hit ? hit.status : 0;
        if (!hit || hit.status !== 200) missing.push(u);
      }
      return { keys, name, missing, statuses };
    }''', PRECACHE)
    print('cache', cached.get('name'), 'missing', cached.get('missing'))
    chk('versioned plan-measure cache exists', bool(cached.get('name')))
    chk('precache has every runtime asset with HTTP 200', not cached.get('missing'), str(cached.get('missing')))

    # Live fetch of each precache URL must not 404 (guards a stale list).
    live_missing = []
    for u in PRECACHE:
        href = urljoin(URL, u)
        st = pg.evaluate('''(href) => fetch(href).then(r => r.status).catch(() => 0)''', href)
        if st != 200:
            live_missing.append((u, st))
    chk('every precache URL is served (no 404)', not live_missing, str(live_missing))
    chk('no external CDN/font requests on boot', not external, str(external[:8]))

    # Reload under SW control, then go offline and measure.
    pg.reload()
    pg.wait_for_function('navigator.serviceWorker.controller')
    ctx.set_offline(True)
    pg.reload()
    pg.wait_for_selector('#openBtn', timeout=15000)
    chk('offline reload shows the app shell', pg.is_visible('#openBtn') and pg.locator('#file').count() == 1)
    pg.set_input_files('#file', 'test/sample-plan.pdf')
    pg.wait_for_function('window.PM && PM.doc && PM.proj', timeout=30000)
    pg.wait_for_timeout(400)
    chk('offline PDF opened', pg.evaluate('PM.doc.type') == 'pdf' and pg.evaluate('PM.doc.numPages') >= 2)
    pg.click('#scaleInfo')
    pg.select_option('#stdScale', label='1/4" = 1\'-0"')
    pg.click('#stdOk')
    pg.wait_for_timeout(200)
    H, IN = 792, 72
    def scr(x, y):
        r = pg.evaluate("(()=>{const r=document.querySelector('#svg').getBoundingClientRect();return [r.left,r.top]})()")
        z = pg.evaluate('PM.zoom')
        return r[0] + x * z, r[1] + (H - y) * z
    pg.click('#tools [data-tool=line]')
    pg.mouse.click(*scr(144, 200))
    pg.mouse.click(*scr(144 + 5 * IN, 200))
    pg.wait_for_timeout(150)
    length_ft = pg.evaluate('PM.measure(PM.proj.items[0])') / 0.3048
    print('offline length ft', length_ft)
    chk(f'offline measure 20 ft (got {length_ft:.3f})', abs(length_ft - 20) < 0.2)
    chk('no page errors ' + str(errs), not errs)
    ctx.set_offline(False)
    b.close()

print('PWA OFFLINE PASS' if ok else 'PWA OFFLINE FAIL')
sys.exit(0 if ok else 1)
