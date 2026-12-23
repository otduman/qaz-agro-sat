/* The opening film: decides whether it plays, shows the dark first screen, loads the 3D scene (opening/scene.js) only
   when it is needed, and gives the page back. It plays by itself once per visitor; later only from the button. A film
   that was not ready in time is tried again on the next visits, three in all. */
window.Opening = (() => {
  const $ = id => document.getElementById(id), box = $('opening'), root = document.documentElement;
  const WAIT = window.OPENING_WAIT || 4000;             // milliseconds from the page's start to a ready scene
  const MOST = Math.max(12000, WAIT), CALM = 1500;      // an ad blocker can hold the page up: then wait for calm, to MOST
  const FILES = ['scene.js', 'ground.js', 'three.module.min.js', 'GLTFLoader.js', 'BufferGeometryUtils.js'];
  const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } } };
  const ease = (a, b, t) => { t = Math.min(1, Math.max(0, (t - a) / (b - a))); return t * t * (3 - 2 * t); };
  const FILMS = box.dataset.districts.split(' ');       // the districts with a film; the first is a new visitor's
  let shown = store.get('atlas.district') || FILMS[0];  // the district on the page
  let turn = 0, film = null, canvas = null, timer = 0, pulse = 0, back = null, playing = false, can3d = null;

  function has3d() {
    if (can3d === null) {
      const g = document.createElement('canvas').getContext('webgl2');
      can3d = !!g;
      const x = g && g.getExtension('WEBGL_lose_context'); if (x) x.loseContext();
    }
    return can3d;
  }
  const tries = () => +store.get('intro.tries') || 0, seen = () => store.set('intro.seen', '1');
  function wanted() {
    const net = navigator.connection || {};
    return !store.get('intro.seen') && tries() < 3 && !location.hash && FILMS.includes(shown)
      && !matchMedia('(prefers-reduced-motion: reduce)').matches && !net.saveData && !/2g|3g/.test(net.effectiveType || '') && has3d();
  }

  function stars() {
    const c = box.querySelector('.stars'), d = Math.min(2, devicePixelRatio);
    c.width = c.clientWidth * d; c.height = c.clientHeight * d;
    const x = c.getContext('2d');
    for (let i = 0; i < 340; i++) {
      const a = i * 0.754877666 % 1, b = i * 0.569840291 % 1;
      x.fillStyle = `rgba(235,240,235,${(0.15 + 0.6 * (i * 0.618 % 1)) * (1 - b)})`;
      x.beginPath(); x.arc(a * c.width, b * c.height, (0.4 + (i * 0.37 % 1)) * d, 0, 7); x.fill();
    }
  }
  async function words(lang, district) {
    const ui = await fetch(`i18n/${lang}.json`).then(r => r.json());
    $('op-title').textContent = ui.opening.title; $('op-text').textContent = ui.opening.text[district];
    $('op-skip').textContent = ui.opening.skip;
    return ui;
  }
  function key(ui, lang) {
    const ha = (Math.round(film.data.ha / 1000) * 1000).toLocaleString(lang === 'ru' ? 'ru-RU' : 'en-US');
    const item = (c, s) => { const e = document.createElement('span'), i = document.createElement('i'); i.style.background = `var(${c})`; e.append(i, s); return e; };
    const n = document.createElement('span'); n.id = 'op-ha'; n.textContent = ui.opening.area.replace('{ha}', ha);
    $('op-key').replaceChildren(item('--grain', ui.legend.short.grain), item('--oil', ui.legend.short.oilseed), n);
  }

  // The land comes down in the middle of the screen. The page's map lies lower, under the headline, so during the film
  // the page is held higher by that much; when the film has faded, the page glides down into its place.
  const sheets = () => [document.querySelector('.topbar'), $('page')];
  let held = 0;
  function hold(px) { held = px; sheets().forEach(e => { e.style.transform = px ? `translateY(${-px}px)` : ''; }); }
  function glide() {
    const from = held; hold(0);
    if (from) sheets().forEach(e => e.animate([{ transform: `translateY(${-from}px)` }, { transform: 'none' }], { duration: 1300, easing: 'cubic-bezier(.5, 0, .15, 1)' }));
  }

  // where that is: the page's own map, if enough of it is on the first screen (on a phone it is not)
  function target() {
    const now = FieldMap.place(); if (!now) return null;
    const p = { ...now, y: now.y + held, top: now.top + held };        // without the hold
    const seen = Math.min(box.clientHeight, p.top + p.height) - Math.max(0, p.top);
    const up = seen >= 0.35 * p.height ? Math.max(0, Math.round(p.top - (box.clientHeight - p.height) / 2)) : 0;
    if (up !== held) hold(up);
    return seen >= 0.35 * p.height ? { ...p, y: p.y - up, top: p.top - up } : null;
  }
  function frame(t) {
    const night = 1 - ease(5.2, 7.4, t);                 // space first, then the page's own paper
    box.querySelector('.sky').style.opacity = night;
    box.querySelector('.op-words').style.opacity = 1 - ease(4.6, 5.4, t);
    $('op-key').classList.toggle('on', t > 8.4 && t < 13.2);
    box.classList.toggle('night', night > 0.5);
  }
  function resized() { if (film) { film.resize(); film.land(target()); film.seek(film.time); } }
  function recoloured() { if (film) { film.paint(); film.seek(film.time); } }

  // the page is ready to be shown (or has failed to load)
  const pageReady = () => new Promise(done => {
    const look = () => {
      const p = $('page'), ok = () => p.getAttribute('aria-busy') === 'false';
      if (ok()) return done();
      const m = new MutationObserver(() => { if (ok()) { m.disconnect(); done(); } });
      m.observe(p, { attributes: true, attributeFilter: ['aria-busy'] });
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', look); else look();
  });
  const pictures = n => new Promise(done => { const f = () => (n-- > 0 ? requestAnimationFrame(f) : done()); f(); });

  function leave() {
    if (!playing) return;
    turn++; playing = false; clearTimeout(timer); clearInterval(pulse);
    listen(false);
    if (film) film.dispose();
    film = null;
    if (canvas) canvas.remove();
    canvas = null;
    if (held) hold(0);
    box.hidden = true; box.classList.remove('fade'); root.classList.remove('filming');
    if (back) back.focus({ preventScroll: true });
    back = null;
  }
  const away = () => { if (playing) { seen(); leave(); } };       // the visitor leaves the film
  const onkey = e => { if (['Escape', 'PageDown', 'PageUp', 'ArrowDown', 'ArrowUp', 'End', 'Home'].includes(e.key)) away(); };
  const onscroll = () => { if (scrollY > 8) away(); };
  const dark = matchMedia('(prefers-color-scheme: dark)');
  function listen(on) {
    const f = on ? 'addEventListener' : 'removeEventListener';
    window[f]('keydown', onkey); window[f]('wheel', away, { passive: true }); window[f]('touchmove', away, { passive: true });
    window[f]('scroll', onscroll, { passive: true }); window[f]('resize', resized); dark[f]('change', recoloured);
  }

  async function finish(mine) {
    root.classList.remove('filming');                    // the page is drawn under the still last picture, then the film fades
    await pictures(4);
    if (mine !== turn) return;
    box.classList.add('fade');
    timer = setTimeout(() => { if (mine === turn) { glide(); leave(); } }, 620);
  }
  function roll(mine) {
    if (mine !== turn || !film || film.rolling) return;
    if ($('page').getAttribute('aria-busy') === 'false' && !FieldMap.data) return leave();   // the page has an error to show
    film.rolling = true; clearTimeout(timer); clearInterval(pulse); seen();
    film.play({ frame: t => { if (t > 12) film.land(target()); frame(t); }, end: () => finish(mine), fail: leave });
  }

  // a 50 ms heartbeat tells when the page is being held up; the film starts only on a calm page, or it would stutter
  let beat = 0, late = -1e9;
  function quietFor() { const now = performance.now(); if (now - beat > 110) late = now; return now - late; }
  function listenToTheBeat() { clearInterval(pulse); beat = performance.now(); late = -1e9; pulse = setInterval(() => { quietFor(); beat = performance.now(); }, 50); }
  const calm = mine => new Promise(done => {
    late = performance.now();
    const look = () => { if (mine !== turn || film.rolling || quietFor() > 400) done(); else setTimeout(look, 50); };
    look();
  });

  // at the limit the film starts if it is ready, else the page opens; a page that is being held up gets more time
  function limit(mine, wait, most) {
    listenToTheBeat();
    const look = () => {
      if (mine !== turn) return;
      if (performance.now() < most && quietFor() < CALM) { timer = setTimeout(look, 100); return; }
      if (film) roll(mine); else leave();
    };
    timer = setTimeout(look, wait);
  }

  // everything the film needs is asked for at once; the scene code picks it up when it has arrived
  function ask(district, land) {
    const own = `opening/${district}/`, want = (href, rel, as) => {
      if (document.head.querySelector(`link[href="${href}"]`)) return;
      const l = document.createElement('link'); l.rel = rel; l.href = href; if (as) { l.as = as; l.crossOrigin = 'anonymous'; } document.head.append(l);
    };
    for (const f of FILES) want('opening/' + f, 'modulepreload');
    for (const f of [own + 'scene.json', 'opening/satellite.glb', 'opening/elevator.glb', 'opening/tree.glb']) want(f, 'preload', 'fetch');
    for (const f of [own + land, own + 'earth.webp']) want(f, 'preload', 'image');
  }

  async function begin(lang, wait, most) {
    const mine = ++turn, district = shown; playing = true;
    root.classList.add('filming'); box.hidden = false;
    scrollTo({ top: 0, behavior: 'instant' });
    frame(0); stars(); listen(true);
    canvas = document.createElement('canvas'); canvas.className = 'film'; canvas.setAttribute('aria-hidden', 'true');
    box.querySelector('.sky').after(canvas);
    limit(mine, wait, most);
    const css = getComputedStyle(root), colours = () => ({ grain: css.getPropertyValue('--grain').trim(), oil: css.getPropertyValue('--oil').trim() });
    try {
      const land = canvas.clientWidth * devicePixelRatio < 1300 ? 'land-small.webp' : 'land.webp';
      ask(district, land);
      const said = words(lang, district), stage = canvas, mod = await import('./opening/scene.js');
      const made = mine === turn ? await mod.create({ canvas: stage, colours, district, land }) : null;
      const ui = await said;
      if (mine !== turn) { if (made) made.dispose(); return; }
      film = made; api.END = mod.END; key(ui, lang);
      await pageReady();
      await calm(mine);
      roll(mine);
    } catch (e) {
      if (mine === turn) leave();                        // whatever went wrong, the page is there
    }
  }

  const api = {
    END: 0,
    // the button is offered with the season the films show
    offer: (district, mainSeason) => { shown = district; $('op-again').hidden = !(FILMS.includes(district) && mainSeason && has3d()); },
    target, get film() { return film; }, get playing() { return playing; },
    // for the tests: stop at a second, and play on from there
    seek: t => { film.stop(); film.land(target()); film.seek(t); },
    play_on: () => { film.rolling = false; roll(turn); }
  };

  $('op-skip').addEventListener('click', away);
  if (wanted()) {
    store.set('intro.tries', String(tries() + 1));
    begin(store.get('atlas.lang') === 'en' ? 'en' : 'ru', Math.max(500, WAIT - performance.now()), MOST);
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('#op-again');
    if (b && !playing) { back = b; begin(root.lang, 20000, 0); }
  });

  return api;
})();
