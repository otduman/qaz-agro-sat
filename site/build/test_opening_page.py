"""Browser checks of the opening film on the built page (site/dist) in headless Edge via Playwright.
Run: python site/build/test_opening_page.py [name part, or 1/3 for the first third]   (skipped when Playwright, a browser or the film is missing)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_page import DIST, browser, serve  # noqa: E402

DISTRICTS = ('tayynsha', 'sandyktau', 'esil')
PATIENT = 'window.OPENING_WAIT = 30000'      # only the tests of the time limit use the real one
PLAYS = "window.Opening && Opening.film && Opening.film.time > 0"
SHOWN = "getComputedStyle(document.getElementById('page')).visibility === 'visible' && document.getElementById('opening').hidden"
CORNERS = """() => { const c = document.getElementById('map').getScreenCTM(), o = FieldMap.data.outline[0]; let worst = 0;
  for (let i = 0; i < o.length; i += 80) { const s = Opening.film.screenOf(o[i], o[i + 1]);
    worst = Math.max(worst, Math.hypot(s[0] - (c.a * o[i] + c.e), s[1] - (c.d * o[i + 1] + c.f))); }
  return worst; }"""


def usable(page):
    """The page is there and answers: the film is gone and a click on a field fills the panel."""
    page.wait_for_function(SHOWN, timeout=6000)
    page.wait_for_function("document.getElementById('page').getAttribute('aria-busy') === 'false'", timeout=20000)
    before = page.inner_text('#panel')
    page.evaluate("document.getElementById('map').scrollIntoView({block: 'center', behavior: 'instant'})")
    i = page.evaluate("""() => { for (const e of document.querySelectorAll('#map path.f')) { const r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
      if (r.width > 3 && document.elementFromPoint(x, y) === e) return [x, y]; } }""")
    page.mouse.click(*i)
    assert page.inner_text('#panel') != before


def film(page, base, at=None, district=None):
    page.add_init_script(PATIENT)
    if district:                                # the one this visitor read last
        page.add_init_script(f"localStorage.setItem('atlas.district', '{district}')")
    page.goto(base)
    page.wait_for_function(PLAYS, timeout=30000)
    if at is not None:
        page.evaluate(f'Opening.seek({at})')


def test_the_land_of_every_district_settles_on_its_map(page, base):
    for w, h in ((1280, 720), (1920, 1080)):
        for d in DISTRICTS:
            ctx = page.context.browser.new_context(viewport=dict(width=w, height=h))
            p = ctx.new_page()
            film(p, base, 'Opening.END', d)
            assert p.evaluate(CORNERS) < 2, (d, w, h, p.evaluate(CORNERS))
            assert p.evaluate("FieldMap.data.outline[0].length") > 100
            ctx.close()


def test_a_visit_asks_only_for_its_own_districts_film(page, base):
    asked = []
    page.on('request', lambda r: asked.append(r.url.split('/opening/')[1]) if '/opening/' in r.url else None)
    film(page, base, 9, 'esil')
    own = {a.split('/')[0] for a in asked if '/' in a}
    assert own == {'esil'}, own
    assert 'Есиль' in page.inner_text('#op-text'), page.inner_text('#op-text')


def test_the_land_settles_exactly_on_the_real_map(page, base):
    for w, h in ((1920, 1080), (1366, 650), (1280, 720)):
        page.set_viewport_size(dict(width=w, height=h))
        page.evaluate("try { localStorage.clear() } catch (e) {}") if page.url.startswith('http') else None
        page.goto('about:blank')
        film(page, base, 'Opening.END')
        assert page.evaluate(CORNERS) < 2, (w, h, page.evaluate(CORNERS))
    page.set_viewport_size(dict(width=1500, height=800))
    page.wait_for_timeout(300)
    page.evaluate('Opening.seek(Opening.END)')
    assert page.evaluate(CORNERS) < 2, ('after a resize', page.evaluate(CORNERS))


def beam_glides(page, base, district):
    # owner 2026-12-23: the line from the satellite is "too rapid, jiggly on the edges"
    film(page, base, 0, district)
    b = page.evaluate("() => { const o = []; for (let t = 4; t < 14; t += 1 / 60) { Opening.film.seek(t); o.push(Opening.film.beam); } return o; }")
    lit = [(p, q) for p, q in zip(b, b[1:]) if q['light'] > 0.02 and p['light'] > 0.02]
    assert len(lit) > 300, len(lit)
    for k, most in (('from', .25), ('to', .25), ('x', .2), ('light', .05)):    # scene units a picture; the land is 62 wide
        worst = max(abs(q[k] - p[k]) for p, q in zip(b, b[1:]))
        assert worst < most, (k, worst)
    speed = [q['x'] - p['x'] for p, q in zip(b, b[1:])]
    assert max(abs(q - p) for p, q in zip(speed, speed[1:])) < .006, 'it speeds up and slows down gently'


def test_the_beam_glides_without_jumps_over_tayynsha(page, base):
    beam_glides(page, base, 'tayynsha')


def test_the_beam_glides_without_jumps_over_sandyktau(page, base):
    beam_glides(page, base, 'sandyktau')


def test_the_beam_glides_without_jumps_over_esil(page, base):
    beam_glides(page, base, 'esil')


def test_the_stars_move_while_the_visitor_waits(page, base):
    # owner 2026-12-23: "It takes a bit of time for the satellite to appear"; there should be motion at once; the view stays the dark sky it was
    page.add_init_script(PATIENT)
    page.route('**/opening/tayynsha/scene.json', lambda r: None)
    page.goto(base)
    page.wait_for_function('window.Opening && Opening.playing')
    at = "new DOMMatrix(getComputedStyle(document.querySelector('.near')).transform).m41"
    a = page.evaluate(at)
    page.wait_for_timeout(700)
    b = page.evaluate(at)
    assert b < a - 3, (a, b)
    moved = page.evaluate("""() => document.getElementById('opening').getAnimations({subtree: true}).filter(a => a.animationName)
      .map(a => [a.animationName, [...new Set(a.effect.getKeyframes().flatMap(k => Object.keys(k)))].filter(k => !/offset|easing|composite/i.test(k)).join()])""")
    assert len(moved) > 2 and all(k in ('transform', 'opacity') for _, k in moved), ('only position and opacity may change, or a busy page stops it', moved)


def test_the_sky_has_faint_and_bright_stars_in_several_colours(page, base):
    # owner 2026-12-23: the stars are "way too simple", "look like ... dust"
    page.add_init_script(PATIENT)
    page.route('**/opening/tayynsha/scene.json', lambda r: None)
    page.goto(base)
    page.wait_for_selector('.near i', state='attached')
    sky = page.evaluate("""() => [document.querySelector('.far'), document.querySelector('.near canvas')].map(c => {
      const p = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, o = { faint: 0, bright: 0, warm: 0, cold: 0, all: p.length / 4 };
      for (let i = 0; i < p.length; i += 4) { const a = p[i + 3]; if (a > 60) o.faint++; if (a > 235) o.bright++; if (a > 40 && p[i] > p[i + 2] + 25) o.warm++; if (a > 40 && p[i + 2] > p[i] + 25) o.cold++; }
      return o; })""")
    far, near = sky
    assert far['faint'] > 500 and far['bright'] < far['faint'] / 20, far
    assert 8 < near['bright'] < 3000, near
    assert min(far['warm'], far['cold'], near['warm'], near['cold']) > 20, sky
    speed = page.evaluate("['.far', '.near'].map(s => { const e = document.querySelector(s); return e.offsetWidth * parseFloat(e.getAnimations()[0].effect.getKeyframes()[1].transform.slice(11)); })")
    assert speed[1] < 1.5 * speed[0] < 0, ('the near stars pass faster', speed)


def test_the_satellite_flies_in_from_the_edge(page, base):
    for w, h in ((1280, 720), (390, 844), (1920, 800)):
        ctx = page.context.browser.new_context(viewport=dict(width=w, height=h))
        p = ctx.new_page()
        film(p, base, 0)
        s = p.evaluate("() => { const o = []; for (let t = 0; t <= 5; t += 1 / 60) { Opening.film.seek(t); o.push(Opening.film.craft); } return o; }")
        assert s[0]['right'] < 0, ('starts outside', w, s[0])
        assert s[180]['left'] > -0.12 * w and s[180]['right'] < w * 1.1, ('in the picture after 3 s', w, s[180])
        x = [q['x'] for q in s[:150]]
        step = [b - a for a, b in zip(x, x[1:])]
        assert min(step) > -0.002 * w and max(step) < 0.04 * w, (w, min(step), max(step))
        assert max(abs(b - a) for a, b in zip(step, step[1:])) < 0.002 * w, 'no jerk'
        ctx.close()


def test_the_films_files_are_asked_for_at_once_and_only_once(page, base):
    page.add_init_script(PATIENT)
    asked, held = [], []
    page.on('request', lambda r: asked.append(r.url.split('/opening/')[1]) if '/opening/' in r.url else None)
    page.route('**/opening/scene.js', lambda r: held.append(r))
    page.goto(base)
    page.wait_for_timeout(1200)
    need = {'satellite.glb', 'elevator.glb', 'tree.glb', 'tayynsha/scene.json', 'tayynsha/earth.webp', 'tayynsha/land-small.webp'}
    assert need <= set(asked), need - set(asked)
    for r in held:
        r.continue_()
    page.wait_for_function(PLAYS, timeout=30000)
    assert len(asked) == len(set(asked)), sorted(a for a in asked if asked.count(a) > 1)


def test_the_land_comes_down_in_the_middle_and_the_page_then_glides_into_place(page, base):
    # owner 2026-12-23: at the end the land "goes strangely to the bottom", where the map is
    film(page, base, 'Opening.END')
    p = page.evaluate('Opening.target()')
    assert abs(p['top'] + p['height'] / 2 - 360) < 3, p
    page.evaluate("""() => { window.trail = []; const f = () => { trail.push([document.getElementById('mapbox').getBoundingClientRect().top, +getComputedStyle(document.getElementById('opening')).opacity * !document.getElementById('opening').hidden]); requestAnimationFrame(f); }; f(); }""")
    page.evaluate('Opening.play_on()')
    page.wait_for_function(SHOWN, timeout=10000)
    page.wait_for_function("getComputedStyle(document.getElementById('page')).transform === 'none'", timeout=5000)
    page.wait_for_timeout(200)
    trail = page.evaluate('trail')
    tops = [t for t, _ in trail]
    assert all(b >= a - .5 for a, b in zip(tops, tops[1:])), 'only ever downwards'
    assert abs(tops[-1] - page.evaluate("document.getElementById('mapbox').offsetTop + 0")) < 2, tops[-1]
    moving = [o for (t, o) in trail if t > tops[0] + 2]
    assert max(moving) < .7, 'the film is mostly gone before the page moves'
    usable(page)


def test_the_land_turns_and_settles_in_one_motion(page, base):
    # owner 2026-12-23: the rotation at the end is "a separate step", "a bit too sharp"
    film(page, base, 0)
    s = page.evaluate("""() => { const o = [], f = Opening.film; Opening.seek(Opening.END);
      for (let t = 12; t <= Opening.END; t += 1 / 60) { f.seek(t); const a = f.screenOf(-20, 0), b = f.screenOf(20, 0), c = f.screenOf(0, 0);
        o.push([Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI, c[0], c[1], Math.hypot(b[0] - a[0], b[1] - a[1])]); } return o; }""")
    turn = [q[0] - p[0] for p, q in zip(s, s[1:])]
    assert max(map(abs, turn)) < .25, ('degrees in one picture', max(map(abs, turn)))
    assert max(abs(q - p) for p, q in zip(turn, turn[1:])) < .02, 'it starts and stops turning gently'
    assert max(abs(q[0]) for q in s) < 4, 'never far from straight'
    done = lambda k, i: (s[i][k] - s[0][k]) / (s[-1][k] - s[0][k])  # noqa: E731
    half = next(i for i in range(len(s)) if done(3, i) > .5)        # half of the way closer
    assert .2 < done(0, half) < .8, ('turned by then', done(0, half))


def test_skip_leaves_the_page_in_its_place(page, base):
    film(page, base, 12)
    page.keyboard.press('Escape')
    assert page.evaluate("[getComputedStyle(document.getElementById('page')).transform, getComputedStyle(document.querySelector('.topbar')).transform]") == ['none', 'none']


def test_the_whole_film_ends_on_a_working_page(page, base):
    film(page, base)
    assert page.evaluate("localStorage.getItem('intro.seen')") == '1'
    assert page.evaluate("getComputedStyle(document.getElementById('page')).visibility") == 'hidden'
    page.wait_for_function(SHOWN, timeout=45000)
    assert page.evaluate('Opening.film') is None and page.locator('#opening canvas.film').count() == 0
    usable(page)


def test_on_a_phone_it_ends_at_the_headline(page, base):
    page.set_viewport_size(dict(width=390, height=844))
    film(page, base, 'Opening.END - 0.1')
    assert page.evaluate('Opening.target()') is None
    page.evaluate('Opening.play_on()')
    page.wait_for_function(SHOWN, timeout=10000)
    assert page.evaluate('scrollY') == 0 and page.locator('#title').is_visible()


def quiet(page, base, url='', before=None):
    """Opens the page and checks that no film plays and none of its files are asked for."""
    asked = []
    page.on('request', lambda r: asked.append(r.url) if '/opening/' in r.url else None)
    if before:
        page.add_init_script(before)
    page.goto(base + url)
    page.wait_for_function("document.getElementById('page').getAttribute('aria-busy') === 'false'", timeout=20000)
    page.wait_for_timeout(300)
    assert not asked, asked
    usable(page)


def test_a_second_visit_is_quiet(page, base):
    quiet(page, base, before="localStorage.setItem('intro.seen', '1')")


def test_a_district_link_is_quiet(page, base):
    quiet(page, base, '#en/esil')


def test_a_district_without_a_film_is_quiet(page, base):
    page.route('**/', lambda r: r.fulfill(content_type='text/html; charset=utf-8', body=open(
        os.path.join(DIST, 'index.html'), encoding='utf-8').read().replace('data-districts="tayynsha sandyktau esil"', 'data-districts="tayynsha"')))
    quiet(page, base, before="localStorage.setItem('atlas.district', 'esil')")
    assert page.locator('#op-again').is_hidden()


def test_the_film_is_seen_once_not_once_per_district(page, base):
    quiet(page, base, before="localStorage.setItem('intro.seen', '1'); localStorage.setItem('atlas.district', 'sandyktau')")


def test_reduced_motion_is_quiet(page, base):
    page.emulate_media(reduced_motion='reduce')
    quiet(page, base)


def test_data_saving_is_quiet(page, base):
    quiet(page, base, before="Object.defineProperty(navigator, 'connection', {value: {saveData: true, effectiveType: '4g'}})")


def test_a_slow_connection_is_quiet(page, base):
    quiet(page, base, before="Object.defineProperty(navigator, 'connection', {value: {saveData: false, effectiveType: '3g'}})")


def test_a_device_without_3d_is_quiet_and_has_no_button(page, base):
    quiet(page, base, before="const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : g.call(this, k, ...a); }")
    assert page.locator('#op-again').is_hidden()


def test_the_skip_button_opens_the_page(page, base):
    film(page, base)
    page.click('#op-skip')
    assert page.evaluate(SHOWN)
    usable(page)


def test_escape_opens_the_page(page, base):
    film(page, base)
    page.keyboard.press('Escape')
    assert page.evaluate(SHOWN)
    usable(page)


def test_scrolling_opens_the_page(page, base):
    film(page, base)
    page.mouse.move(600, 400)
    page.mouse.wheel(0, 200)
    page.wait_for_function(SHOWN, timeout=2000)
    usable(page)


def test_the_button_plays_it_again_from_the_top_in_the_pages_language(page, base):
    page.add_init_script(PATIENT)
    page.goto(base + '#en/tayynsha')
    page.wait_for_selector('#op-again:not([hidden])', timeout=20000)
    page.evaluate("scrollTo({top: 60, behavior: 'instant'})")
    page.click('#op-again')
    page.wait_for_function(PLAYS, timeout=30000)
    assert page.evaluate('scrollY') == 0
    page.evaluate('Opening.seek(9)')
    assert 'read from orbit' in page.inner_text('#opening') and page.inner_text('#op-skip') == 'Skip'
    page.keyboard.press('Escape')
    assert page.evaluate('document.activeElement.id') == 'op-again'
    usable(page)


def test_the_number_is_the_headlines(page, base):
    digits = lambda s: re.sub(r'\D', '', s)  # noqa: E731
    for d in DISTRICTS:
        ctx = page.context.browser.new_context(viewport=dict(width=1280, height=720))
        p = ctx.new_page()
        film(p, base, 9, d)
        shown = digits(p.inner_text('#op-ha'))
        p.keyboard.press('Escape')
        assert shown and shown == digits(p.inner_text('#stats .n >> nth=0')), (d, shown)
        ctx.close()


def test_the_button_is_there_for_the_main_season_of_every_district(page, base):
    for d in DISTRICTS:
        page.goto(base + '#ru/' + d)
        page.wait_for_function(f"document.getElementById('page').getAttribute('aria-busy') === 'false' && location.hash === '#ru/{d}'", timeout=20000)
        page.wait_for_selector('#op-again:not([hidden])', timeout=20000)
        assert page.inner_text('#op-again').strip() == 'Смотреть анимацию'
        page.goto(base + f'#ru/{d}/2025')
        page.wait_for_function("document.getElementById('op-again').hidden", timeout=20000)


def test_the_button_plays_the_district_on_the_page(page, base):
    page.add_init_script(PATIENT)
    page.goto(base + '#en/tayynsha')
    page.wait_for_selector('#op-again:not([hidden])', timeout=20000)
    page.goto(base + '#en/sandyktau')
    page.wait_for_function("FieldMap.data && document.getElementById('page').getAttribute('aria-busy') === 'false' && /Sandyktau/.test(document.getElementById('title').textContent)", timeout=20000)
    assert page.inner_text('#op-again').strip() == 'Play animation'
    page.click('#op-again')
    page.wait_for_function(PLAYS, timeout=30000)
    page.evaluate('Opening.seek(Opening.END)')
    assert 'Sandyktau' in page.inner_text('#op-text') and page.evaluate(CORNERS) < 2


def test_the_button_does_not_push_the_map_down(page, base):
    for w, h in ((1280, 720), (1920, 1080), (1000, 700)):
        page.set_viewport_size(dict(width=w, height=h))
        page.goto('about:blank')
        page.goto(base + '#ru/tayynsha')
        page.wait_for_selector('#op-again:not([hidden])', timeout=20000)
        top = "document.getElementById('mapbox').getBoundingClientRect().top"
        with_button = page.evaluate(top)
        page.evaluate("document.getElementById('op-again').hidden = true")
        assert page.evaluate(top) == with_button, (w, with_button, page.evaluate(top))


def gives_up(page, base, pattern, handle):
    held = []
    page.route(pattern, lambda r: handle(r, held))
    page.goto(base)
    page.wait_for_function(SHOWN, timeout=5500)
    assert page.evaluate('performance.now()') < 5500 and page.evaluate("localStorage.getItem('intro.seen')") is None
    for r in held:
        r.continue_()
    page.wait_for_timeout(1500)      # a late scene must not come back over the page
    assert page.evaluate(SHOWN)
    usable(page)


def test_a_slow_scene_gives_the_page_within_the_limit(page, base):
    gives_up(page, base, '**/opening/tayynsha/scene.json', lambda r, held: held.append(r))


def test_a_missing_scene_gives_the_page(page, base):
    gives_up(page, base, '**/opening/scene.js', lambda r, held: r.fulfill(status=404, body=''))


def test_a_broken_scene_gives_the_page(page, base):
    gives_up(page, base, '**/opening/scene.js', lambda r, held: r.fulfill(
        status=200, content_type='text/javascript', body="export const create = () => { throw new Error('broken'); };"))


# what an ad blocker does to a page this big: blocks of work one after another, until the given second
BLOCKER = """(() => { const until = %d, run = () => { const t = performance.now(); if (t > until) return;
  while (performance.now() - t < 150); setTimeout(run, 10); }; setTimeout(run, 300); })()"""


def test_a_page_held_up_by_an_ad_blocker_still_gets_its_film(page, base):
    page.add_init_script(BLOCKER % 6500)
    held = []
    page.route('**/opening/tayynsha/scene.json', lambda r: held.append(r))
    page.goto(base)
    page.wait_for_function('performance.now() > 6000', timeout=9000)
    assert page.evaluate('Opening.playing') and page.evaluate("localStorage.getItem('intro.seen')") is None
    for r in held:
        r.continue_()
    page.wait_for_function(PLAYS, timeout=6000)
    assert page.evaluate("localStorage.getItem('intro.seen')") == '1'


def test_a_film_that_is_ready_waits_for_a_calm_page(page, base):
    # 2026-12-23, real Kaspersky: started in the middle of its work, the film was a slide show (250 ms a picture)
    page.add_init_script(BLOCKER % 6000)
    page.goto(base)
    page.wait_for_function(PLAYS, timeout=12000, polling=20)
    assert page.evaluate('performance.now()') > 6000, page.evaluate('performance.now()')


def test_a_page_held_up_for_ever_opens_after_twelve_seconds(page, base):
    page.add_init_script(BLOCKER % 13000)
    page.route('**/opening/tayynsha/scene.json', lambda r: None)
    page.goto(base)
    page.wait_for_function(SHOWN, timeout=16000)
    assert 11500 < page.evaluate('performance.now()') < 13800


def test_a_film_that_gave_up_is_tried_on_three_visits(page, base):
    page.route('**/opening/scene.js', lambda r: r.fulfill(status=404, body=''))
    for visit in range(4):
        page.goto(base)
        assert page.evaluate("document.querySelectorAll('link[href=\"opening/scene.js\"]').length") == (visit < 3), visit
        page.wait_for_function(SHOWN, timeout=5500)


def test_leaving_before_the_film_starts_counts_as_seen(page, base):
    page.route('**/opening/tayynsha/scene.json', lambda r: None)
    page.goto(base)
    page.wait_for_function('window.Opening && Opening.playing')
    page.click('#op-skip')
    assert page.evaluate(SHOWN) and page.evaluate("localStorage.getItem('intro.seen')") == '1'


def test_a_lost_picture_gives_the_page(page, base):
    film(page, base)
    page.evaluate("document.querySelector('#opening canvas.film').getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()")
    page.wait_for_function(SHOWN, timeout=3000)
    usable(page)


def test_a_page_that_cannot_load_its_data_says_so(page, base):
    page.route('**/data/tayynsha.json', lambda r: r.abort())
    page.add_init_script(PATIENT)
    page.goto(base)
    page.wait_for_function(SHOWN, timeout=20000)
    assert 'Could not load' in page.inner_text('#lede')


if __name__ == '__main__':
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('skipped: Playwright is not installed')
        sys.exit(0)
    if not os.path.isfile(os.path.join(DIST, 'opening', 'tayynsha', 'scene.json')):
        print('skipped: no film in site/dist (run build.py first)')
        sys.exit(0)
    part = sys.argv[1] if len(sys.argv) > 1 else ''
    httpd, base = serve()
    failed = 0
    with sync_playwright() as p:
        b = browser(p)
        if b is None:
            print('skipped: no browser for Playwright')
            sys.exit(0)
        tests = sorted((n, t) for n, t in globals().items() if n.startswith('test_'))
        share = re.fullmatch(r'(\d+)/(\d+)', part)
        tests = tests[int(share[1]) - 1::int(share[2])] if share else [x for x in tests if part in x[0]]
        for name, t in tests:
            ctx = b.new_context(viewport=dict(width=1280, height=720))
            page = ctx.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            try:
                t(page, base)
                assert not errors, errors
                print('ok', name, flush=True)
            except Exception as e:
                failed += 1
                print('FAILED', name, repr(e)[:400], errors[:2], flush=True)
            ctx.close()
        b.close()
    httpd.shutdown()
    print(f'{failed} failed' if failed else 'all tests passed')
    sys.exit(1 if failed else 0)
