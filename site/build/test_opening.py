"""Tests for the opening film's data. Run from the repository root: python site/build/test_opening.py"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import opening  # noqa: E402

BUILT = 'site/dist/data/{}.json'


def district():
    """A made-up district 10 x 5 km whose middle is at (3, 1): one grain and one oilseed field inside, others not shown."""
    def box(x, y, c, name=None):
        return dict(p=[x, y, x + 1, y, x + 1, y + 1, x, y + 1, x, y], ha=100, c=c, h=name, k='company' if name else None)
    return dict(year='2026', outline=[[-2, -1.5, 8, -1.5, 8, 3.5, -2, 3.5, -2, -1.5]], town=[4, 2],
                crop_ha_inside=dict(grain=100, oilseed=100, other=100, none=0),
                fields=[box(0, 0, 'grain', 'ТОО «Выдуманное»'), box(2, 0, 'oilseed'), box(4, 0, 'other'), box(20, 0, 'grain')])


def test_only_sown_fields_with_their_centre_inside_are_in_the_film():
    s = opening.scene(district())
    assert [c for c, _ in s['fields']] == [0, 1], s['fields']


def test_the_scene_is_centred_and_keeps_its_way_back_to_map_kilometres():
    s = opening.scene(district())
    assert s['w'] == 62 and s['h'] == 31, (s['w'], s['h'])
    xs, zs = s['outline'][0::2], s['outline'][1::2]
    assert abs(min(xs) + 31) < .01 and abs(max(xs) - 31) < .01 and abs(min(zs) + max(zs)) < .01
    x, z = s['town']
    assert abs(x / s['k'] + s['cx'] - 4) < .01 and abs(z / s['k'] + s['cy'] - 2) < .01


def test_a_tall_district_fits_the_same_flight():
    d = district()
    d['outline'] = [[0, 0, 10, 0, 10, 20, 0, 20, 0, 0]]
    s = opening.scene(d)
    assert s['h'] == 48 and s['w'] == 24 and s['k'] == 2.4, (s['w'], s['h'], s['k'])


def test_ground_without_a_picture_takes_the_nearest_colours_and_the_rest_is_untouched():
    import numpy as np
    from PIL import Image
    a = np.zeros((60, 90, 3), 'uint8')
    a[:, :60] = (100, 140, 70)
    a[5, 5] = (0, 0, 0)                        # a dark lake is a picture too
    known = np.zeros((60, 90), bool)
    known[:, :60] = True
    b = np.array(opening.filled(Image.fromarray(a), known))
    assert (b[:, :60] == a[:, :60]).all()
    assert abs(b[:, 60:].astype(int) - (100, 140, 70)).max() < 12, b[30, 60:].tolist()[::10]


def test_the_film_shows_the_area_of_the_headline():
    assert opening.scene(district())['ha'] == 200


def test_no_holder_reaches_the_film():
    text = json.dumps(opening.scene(district()), ensure_ascii=False)
    assert 'Выдуманное' not in text and 'ТОО' not in text and '"h":' in text  # "h" is the scene's height only
    assert set(opening.scene(district())) == {'year', 'w', 'h', 'k', 'cx', 'cy', 'ha', 'town', 'outline', 'fields'}


def test_the_page_and_the_build_agree_on_the_films_districts():
    page = open('site/src/index.html', encoding='utf-8').read()
    assert f'data-districts="{" ".join(opening.DISTRICTS)}"' in page
    for lang in ('ru', 'en'):
        ui = json.load(open(f'site/src/i18n/{lang}.json', encoding='utf-8'))
        assert set(ui['opening']['text']) == set(opening.DISTRICTS), lang


def test_the_drawn_earth_fits_the_built_districts():
    marks = opening.marks()
    for did in opening.DISTRICTS:
        assert os.path.isfile(os.path.join(opening.WEB, did, 'earth.webp')), did
        if not os.path.isfile(BUILT.format(did)):
            print('  skipped: no site/dist (run build.py first)')
            return
        s = opening.scene(json.load(open(BUILT.format(did), encoding='utf-8')))
        assert opening.outline_mark(s['outline']) == marks.get(did), \
            f'{did}: the outline changed: draw the earth again (site/opening/make/README.md)'


if __name__ == '__main__':
    for n, f in list(globals().items()):
        if n.startswith('test_'):
            f()
            print('ok', n)
    print('all tests passed')
