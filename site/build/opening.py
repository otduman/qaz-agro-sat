"""Data and land pictures of the opening films (site/opening), one per district, made from the built data, so a film
always shows the same fields as the map. Crop and shape only, never holders.

build.py calls build(); on an already built site:  python site/build/opening.py"""
import hashlib
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, '..', 'opening', 'web')
MARKS = os.path.join(HERE, '..', 'opening', 'make', 'outlines.json')   # the outlines the earth pictures were drawn for
DISTRICTS = ('tayynsha', 'sandyktau', 'esil')      # the first is the one a new visitor sees
WIDTH, DEPTH = 62, 48  # the box in scene units a district is fitted into
SIMPLER_KM = 0.025    # field corners closer than this to a straight line are left out
PICTURES = (('land.webp', 3072, 68), ('land-small.webp', 2048, 68))   # computer, phone


def _polygon(p):
    from shapely.geometry import Polygon
    return Polygon(list(zip(p[0::2], p[1::2]))).buffer(0)


def scene(d):
    from shapely.geometry import Point
    from shapely.prepared import prep
    ring = d['outline'][0]
    x0, x1, y0, y1 = min(ring[0::2]), max(ring[0::2]), min(ring[1::2]), max(ring[1::2])
    k, cx, cy = min(WIDTH / (x1 - x0), DEPTH / (y1 - y0)), (x0 + x1) / 2, (y0 + y1) / 2

    def put(p):
        return [round((v - (cy if i % 2 else cx)) * k, 3) for i, v in enumerate(p)]
    inside = prep(_polygon(ring))
    fields = []
    for f in d['fields']:
        n = len(f['p']) // 2
        if f['c'] not in ('grain', 'oilseed') or not inside.contains(Point(sum(f['p'][0::2]) / n, sum(f['p'][1::2]) / n)):
            continue
        g = _polygon(f['p']).simplify(SIMPLER_KM)
        g = max(getattr(g, 'geoms', [g]), key=lambda a: a.area)
        fields.append([int(f['c'] == 'oilseed'), put([v for xy in list(g.exterior.coords)[:-1] for v in xy])])
    ha = d['crop_ha_inside']
    return dict(year=d['year'], w=round((x1 - x0) * k, 3), h=round((y1 - y0) * k, 3), k=k, cx=cx, cy=cy,
                ha=round(ha['grain'] + ha['oilseed']), town=put(d['town']), outline=put(ring), fields=fields)


def outline_mark(outline):
    return hashlib.sha1(json.dumps([round(v, 2) for v in outline]).encode()).hexdigest()


def marks():
    with open(MARKS, encoding='utf-8') as fh:
        return json.load(fh)


def filled(pic, known):
    """The picture with the ground it does not show (known = False) in the nearest colours, blurred: soft on purpose."""
    import numpy as np
    from PIL import Image
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    if known.all():
        return pic
    a, cell = np.asarray(pic).astype('float32'), max(1, pic.width // 192)
    h, w = -(-a.shape[0] // cell), -(-a.shape[1] // cell)
    rows, cols = (np.arange(n) // cell for n in a.shape[:2])
    at = (rows[:, None] * w + cols[None]).ravel()
    n = np.bincount(at, known.ravel(), h * w)
    mean = np.stack([np.bincount(at, (a[..., c] * known).ravel(), h * w) / np.maximum(n, 1) for c in range(3)], 1).reshape(h, w, 3)
    near = distance_transform_edt(n.reshape(h, w) == 0, return_distances=False, return_indices=True)
    soft = gaussian_filter(mean[near[0], near[1]], (4, 4, 0), mode='nearest')
    big = Image.fromarray(soft.round().astype('uint8')).resize((w * cell, h * cell), Image.BICUBIC).crop((0, 0) + pic.size)
    return Image.fromarray(np.where(known[..., None], np.asarray(pic), np.asarray(big)))


def land(d, dist):
    """The district's box cut from the map's own satellite pictures, at the largest size asked for."""
    import numpy as np
    from PIL import Image, ImageFilter
    ring = d['outline'][0]
    x0, x1, y0, y1 = min(ring[0::2]), max(ring[0::2]), min(ring[1::2]), max(ring[1::2])
    px = max(w for _, w, _ in PICTURES) / (x1 - x0)
    size = round((x1 - x0) * px), round((y1 - y0) * px)
    o = d['imagery']['overview']
    with Image.open(os.path.join(dist, o['href'])) as im:
        q = im.width / o['w']
        pic = im.convert('RGBA').crop([round(v * q) for v in (x0 - o['x'], y0 - o['y'], x1 - o['x'], y1 - o['y'])]).resize(size, Image.LANCZOS)
    pic, known = pic.convert('RGB'), pic.getchannel('A').point(lambda v: 255 * (v > 250))
    for t in d['imagery']['tiles']:
        if t['x'] < x1 and t['x'] + t['w'] > x0 and t['y'] < y1 and t['y'] + t['h'] > y0:
            with Image.open(os.path.join(dist, t['href'])) as im:
                a = im.convert('RGBA').resize((round(t['w'] * px), round(t['h'] * px)), Image.LANCZOS)
            at = round((t['x'] - x0) * px), round((t['y'] - y0) * px)
            pic.paste(a, at, a)
            known.paste(255, at, a.getchannel('A').point(lambda v: 255 * (v > 250)))
    return filled(pic, np.asarray(known.filter(ImageFilter.MinFilter(9))) > 0)     # without the pictures' dark rims


def build(did, d, dist):
    shutil.copytree(WEB, os.path.join(dist, 'opening'), dirs_exist_ok=True)
    out = os.path.join(dist, 'opening', did)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'scene.json'), 'w', encoding='utf-8') as fh:
        json.dump(scene(d), fh, separators=(',', ':'))
    pic = land(d, dist)
    for name, w, quality in PICTURES:
        p = pic if w == pic.width else pic.resize((w, round(pic.height * w / pic.width)), 1)
        p.save(os.path.join(out, name), quality=quality, method=6)


if __name__ == '__main__':
    for name in DISTRICTS:
        build(name, json.load(open(f'site/dist/data/{name}.json', encoding='utf-8')), 'site/dist')
        for f in sorted(os.listdir(f'site/dist/opening/{name}')):
            print(f'{name}/{f}: {os.path.getsize(f"site/dist/opening/{name}/{f}") / 1e3:.0f} KB')
