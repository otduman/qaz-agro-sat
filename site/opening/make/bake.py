"""Draws the earth under a district once and saves it as site/opening/web/<district>/earth.webp (bake.js does the drawing, on the
shape from ground.js). Only needed when the district outline changes. From the repository root, on a built site:
  python site/opening/make/bake.py <district> [other-output.webp]"""
import base64
import io
import os
import sys

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'build'))
import json  # noqa: E402
import opening  # noqa: E402
from test_page import DIST, browser, serve  # noqa: E402

did = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(opening.WEB, did, 'earth.webp')
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
httpd, base = serve()
with sync_playwright() as p:
    b = browser(p)
    page = b.new_page()
    page.route('**/bake.html?*', lambda r: r.fulfill(content_type='text/html', body='<!doctype html><script type="module" src="bake.js"></script>'))
    page.route('**/bake.js', lambda r: r.fulfill(content_type='text/javascript', path=os.path.join(HERE, 'bake.js')))
    page.goto(base + 'bake.html?' + did)
    page.wait_for_function('window.baked', timeout=60000)
    a = np.array(Image.open(io.BytesIO(base64.b64decode(page.evaluate('window.baked').split(',')[1]))).convert('RGB'))
    print(page.evaluate('window.info'))
    b.close()
httpd.shutdown()
h = a.shape[0] // 4                       # four strips; the gaps between them are filled so nothing bleeds when seen small
for s in range(4):
    top, low = s * h + int(h * .03) + 2, (s + 1) * h - int(h * .03) - 3
    a[s * h:top] = a[top]
    a[low + 1:(s + 1) * h] = a[low]
Image.fromarray(a).save(out, quality=80, method=6)
if len(sys.argv) < 3:
    with open(os.path.join(DIST, 'opening', did, 'scene.json'), encoding='utf-8') as fh:
        marks = {**opening.marks(), did: opening.outline_mark(json.load(fh)['outline'])}
    json.dump(marks, open(opening.MARKS, 'w'), indent=1)
print(out, os.path.getsize(out) // 1024, 'KB')
