// The opening film: the satellite flies over a district, the fields rise in their crop colours, and the land settles where
// the page's own map is. Scene units: 1 unit = 1/k km; x east, z south, y up. The satellite and buildings are far over
// scale; the earth layers are decoration, not data. opening.js loads this file only when the film will play.
import * as THREE from './three.module.min.js';
import { ground, ringOf } from './ground.js';
import { GLTFLoader } from './GLTFLoader.js';

const FILES = new URL('.', import.meta.url).href;
export const END = 17.4;                          // seconds
export const ease = (a, b, t) => { t = Math.min(1, Math.max(0, (t - a) / (b - a))); return t * t * (3 - 2 * t); };
const mix = (a, b, k) => a + (b - a) * k;
const TAN = Math.tan(17 * Math.PI / 180);         // half of the camera's field of view

export async function create({ canvas, colours, district, land }) {
  const OWN = FILES + district + '/';               // the district's fields, land and earth
  let data = null, onframe = () => {}, gone = false;
  const dataP = fetch(OWN + 'scene.json').then(r => { if (!r.ok) throw new Error('scene.json ' + r.status); return r.json(); });
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(canvas.clientWidth < 700 ? 1.6 : 2, devicePixelRatio));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.2;
  const scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(renderer);
  // what the foil mirrors: dark sky, a sun window, cool strips, warm glow of the land below
  const room = new THREE.Scene(); room.background = new THREE.Color(0x1d2628);
  for (const [x, y, z, w, h, c, k] of [[-7, 9, 6, 5, 5, 0xfff0d8, 14], [9, 3, 4, 2.5, 8, 0xbfdcff, 6], [2, 4, -10, 8, 2.5, 0xffffff, 5], [0, -9, 0, 14, 14, 0x9db08a, 1.3], [-10, 1, 1, 3, 5, 0xffe6c0, 4], [1, 2, 11, 5, 2, 0xffffff, 3.5], [4, -1, 10, 1.2, 7, 0xffffff, 5], [-3, -2, -11, 4, 4, 0xcfe2ff, 2.5], [4, 9, -3, 3, 1, 0xffffff, 6]]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
  }
  scene.environment = pm.fromScene(room, 0.015).texture;
  const sun = new THREE.DirectionalLight(0xfff0d6, 2.6);
  sun.position.set(-30, 45, 25);
  scene.add(sun);
  const cam = new THREE.PerspectiveCamera(34, 1, 0.5, 400);

  // the land: a cut block with the satellite picture on top
  const modelsP = Promise.all(['satellite', 'elevator', 'tree'].map(n => new GLTFLoader().loadAsync(FILES + n + '.glb')));
  const pics = new THREE.TextureLoader(), landP = pics.loadAsync(OWN + land), skinP = pics.loadAsync(OWN + 'earth.webp');
  const { w: W, h: H, k: K, cx: CX, cy: CY, fields, town, outline } = data = await dataP;
  const tex = await landP;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  // ---- the land: the district cut out along its border, on a rough piece of earth
  const ring = []; for (let i = 0; i < outline.length; i += 2) ring.push(new THREE.Vector2(outline[i], outline[i + 1]));
  if (ring[0].distanceTo(ring[ring.length - 1]) < 1e-6) ring.pop();
  if (THREE.ShapeUtils.area(ring) < 0) ring.reverse();
  const flat = [], uvs = [];
  for (const [a, b, c] of THREE.ShapeUtils.triangulateShape(ring, [])) for (const k of [a, c, b]) { flat.push(ring[k].x, 0, ring[k].y); uvs.push(ring[k].x / W + 0.5, 0.5 - ring[k].y / H); }
  const topG = new THREE.BufferGeometry();
  topG.setAttribute('position', new THREE.Float32BufferAttribute(flat, 3)); topG.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  // z where a north-south line at x crosses the border, in order
  const across = x => { const z = []; ring.forEach((a, i) => { const b = ring[(i + 1) % ring.length]; if ((a.x > x) !== (b.x > x)) z.push(a.y + (b.y - a.y) * (x - a.x) / (b.x - a.x)); }); return z.sort((a, b) => a - b); };

  const skin = await skinP;
  skin.colorSpace = THREE.SRGBColorSpace; skin.anisotropy = 4;
  const gr = ground(ringOf(outline)), earthG = new THREE.BufferGeometry();
  earthG.setAttribute('position', new THREE.BufferAttribute(gr.pos, 3)); earthG.setAttribute('uv', new THREE.BufferAttribute(gr.uv, 2)); earthG.setIndex(new THREE.BufferAttribute(gr.idx, 1));
  const earth = new THREE.Mesh(earthG, new THREE.MeshBasicMaterial({ map: skin, toneMapped: false, side: THREE.DoubleSide }));
  earth.frustumCulled = false; scene.add(earth);

  // the fields: one mesh; the shader lifts and colours each field when the scan line has passed its middle
  const spot = [], face = [], order = [];                // spot: x, lift, z, middle (metres); face: normal, oil
  const put = (x, z, l, mid, nx, ny, nz, o) => { spot.push(Math.round(x * 1000), l, Math.round(z * 1000), mid); face.push(Math.round(nx * 127), ny * 127, Math.round(nz * 127), o * 127); return spot.length / 4 - 1; };
  for (const [o, p] of fields) {
    const pts = [];
    for (let i = 0; i < p.length; i += 2) pts.push(new THREE.Vector2(p[i], p[i + 1]));
    if (THREE.ShapeUtils.area(pts) < 0) pts.reverse();
    const mid = Math.round(pts.reduce((a, q) => a + q.x, 0) / pts.length * 1000), base = spot.length / 4;
    for (const q of pts) put(q.x, q.y, 1, mid, 0, 1, 0, o);
    for (const [a, b, c] of THREE.ShapeUtils.triangulateShape(pts, [])) order.push(base + a, base + c, base + b);
    pts.forEach((a, i) => {
      const b = pts[(i + 1) % pts.length], d = Math.hypot(b.x - a.x, b.y - a.y) || 1, nx = (b.y - a.y) / d, nz = -(b.x - a.x) / d;
      const k = put(a.x, a.y, 0, mid, nx, 0, nz, o); put(a.x, a.y, 1, mid, nx, 0, nz, o); put(b.x, b.y, 1, mid, nx, 0, nz, o); put(b.x, b.y, 0, mid, nx, 0, nz, o);
      order.push(k, k + 1, k + 2, k, k + 2, k + 3);
    });
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('spot', new THREE.BufferAttribute(new Int16Array(spot), 4)); g.setAttribute('face', new THREE.BufferAttribute(new Int8Array(face), 4, true)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(order), 1));
  const U = { scan: { value: -99 }, high: { value: 0.5 }, land: { value: tex }, light: { value: 0 }, lo: { value: 0 }, hi: { value: 0 }, grain: { value: new THREE.Color() }, oilc: { value: new THREE.Color() }, size: { value: new THREE.Vector2(W, H) } };
  const GLOW = `uniform float scan,light,lo,hi;float glow(vec2 q){float d=q.x-scan;d*=d;
      return light*(.95*exp(-d/.012)+.30*exp(-d/.4))*smoothstep(lo-.4,lo+2.6,q.y)*(1.-smoothstep(hi-2.6,hi+.4,q.y));}`;
  const picture = new THREE.Mesh(topG, new THREE.ShaderMaterial({
    uniforms: U, side: THREE.DoubleSide, toneMapped: false,
    vertexShader: 'varying vec2 q,w;void main(){q=position.xz;w=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `uniform sampler2D land;varying vec2 q,w;${GLOW}
      void main(){gl_FragColor=vec4(texture2D(land,w).rgb+vec3(.86,1.,.94)*glow(q),1.);
        #include <colorspace_fragment>
      }` }));
  scene.add(picture);
  const crops = new THREE.Mesh(g, new THREE.ShaderMaterial({
    uniforms: U, side: THREE.DoubleSide, toneMapped: false,
    vertexShader: `attribute vec4 spot,face;uniform float scan,high;varying float on,o,l;varying vec2 q;varying vec3 n;
      void main(){float mid=spot.w*.001,lift=spot.y,oil=face.w;vec3 nn=face.xyz;float t=clamp((scan-mid)/7.,0.,1.);on=smoothstep(0.,.45,t);
        float h=1.-pow(1.-t,3.)+.55*sin(t*3.14159)*(1.-t);
        vec3 p=spot.xyz*.001;p.y=.015+lift*h*high;q=p.xz;n=nn;o=oil;l=lift;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
    fragmentShader: `uniform sampler2D land;${GLOW}uniform vec3 grain,oilc;uniform vec2 size;varying float on,o,l;varying vec2 q;varying vec3 n;
      void main(){if(on<.01)discard;vec3 pic=texture2D(land,vec2(q.x/size.x+.5,.5-q.y/size.y)).rgb;
        float g=dot(pic,vec3(.3,.6,.1));vec3 c=mix(grain,oilc,o);c=mix(c*(.62+g*2.6),pic*1.5+c*.35,.22);
        if(n.y<.5)c*=.5+.22*max(0.,dot(n,normalize(vec3(-.7,0.,.6))));
        c=mix(pic,c,on)+vec3(.86,1.,.94)*glow(q);gl_FragColor=vec4(c,1.);
        #include <colorspace_fragment>
      }` }));
  crops.frustumCulled = false;
  scene.add(crops);

  // The light from the satellite's camera slit to the ground. The border is ragged, so the ends of the light follow a
  // smoothed course along it and fade out softly; on the ground the light is a glow in the land's own picture, which
  // ends exactly where the land does. (Ends taken from the border itself jumped at every corner.)
  const STEP = 0.1, X0 = -W / 2 - 6, course = { lo: [], hi: [] };
  {
    const n = Math.round((W + 12) / STEP) + 1, raw = [];
    for (let i = 0; i < n; i++) { const z = across(X0 + i * STEP); raw.push(z.length ? [z[0], z[z.length - 1]] : null); }
    const first = raw.find(Boolean); let last = first;
    for (let i = 0; i < n; i++) last = raw[i] = raw[i] || last;
    const R = Math.round(16 / STEP), weight = Array.from({ length: 2 * R + 1 }, (_, k) => Math.exp(-(((k - R) * STEP / 5.5) ** 2) / 2)), sum = weight.reduce((a, b) => a + b);
    for (let i = 0; i < n; i++) {
      let lo = 0, hi = 0;
      for (let k = -R; k <= R; k++) { const v = raw[Math.min(n - 1, Math.max(0, i + k))], g = weight[k + R] / sum; lo += v[0] * g; hi += v[1] * g; }
      course.lo.push(lo); course.hi.push(hi);
    }
  }
  const along = (list, x) => { const v = Math.min(list.length - 1.001, Math.max(0, (x - X0) / STEP)), i = Math.floor(v); return mix(list[i], list[i + 1], v - i); };
  const SLICES = 24, strip = [], quads = [];
  for (let i = 0; i <= SLICES; i++) { strip.push(i / SLICES, 0, 0, i / SLICES, 1, 0); if (i < SLICES) { const k = i * 2; quads.push(k, k + 1, k + 2, k + 2, k + 1, k + 3); } }
  const fanG = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(strip, 3));
  fanG.setIndex(quads);
  const F = { a: { value: new THREE.Vector3() }, b: { value: new THREE.Vector3() }, c: { value: new THREE.Vector3() }, d: { value: new THREE.Vector3() }, light: U.light };
  const fan = new THREE.Mesh(fanG, new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: F,
    vertexShader: 'uniform vec3 a,b,c,d;varying vec2 v;void main(){v=position.xy;gl_Position=projectionMatrix*viewMatrix*vec4(mix(mix(c,d,v.x),mix(a,b,v.x),v.y),1.);}',
    fragmentShader: 'uniform float light;varying vec2 v;void main(){float e=smoothstep(0.,.16,v.x)*smoothstep(0.,.16,1.-v.x);gl_FragColor=vec4(.72,.95,.86,light*mix(e,1.,v.y*v.y)*(.10+.52*v.y*v.y));}' }));
  fan.frustumCulled = false;
  scene.add(fan);

  const [satG, eleG, treeG] = await modelsP;
  const sat = satG.scene;
  const S = 2.1;
  sat.scale.setScalar(S);                             // head first, the wing on the far side
  sat.traverse(m => { if (m.isMesh) { for (const k of ['map', 'normalMap']) if (m.material[k]) m.material[k].anisotropy = 8; } });
  const flight = new THREE.Group();
  flight.add(sat);
  scene.add(flight);
  // Blender exports one clip per wing hinge: play them all together
  const mixer = new THREE.AnimationMixer(sat), unfold = satG.animations[0].duration;
  for (const c of satG.animations) mixer.clipAction(c).play();
  const place = new THREE.Group();
  place.position.set(town[0], 0, town[1]);
  const ele = eleG.scene;
  ele.scale.setScalar(0.3); ele.rotation.y = 0.5;
  place.add(ele);
  for (let i = 0; i < 26; i++) {
    const t = treeG.scene.clone(), a = i * 2.4, r = 1.05 + (i * 0.37) % 0.8;
    t.position.set(Math.cos(a) * r, 0, Math.sin(a) * r);
    t.scale.setScalar(0.26 + (i * 0.13) % 0.18);
    place.add(t);
  }
  scene.add(place);

  // camera path: time, eye, look-at (relative to the satellite while f = 1); then settle() takes over
  const P = [
    { t: 0, e: [15, 1.5, 12], l: [0.6, 0.2, -1], f: 1 },
    { t: 2.6, e: [5, 4.8, 16], l: [0.2, 0.4, -2.2], f: 1 },
    { t: 5.0, e: [-14, 9, 16], l: [0.6, -2.4, -2], f: 1 },
    { t: 8.2, e: [-12, 29, 79], l: [0.5, 0.5, 0], f: 0 },
    { t: 12.6, e: [9, 31, 73], l: [1, -0.5, 0], f: 0 },
  ];
  const SETTLE = [11.9, 17.1], HIGH = 94;          // seconds; the height it ends at when there is no map to land on
  const eye = new THREE.Vector3(), look = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3();
  const point = (p, key, out) => out.set(...p[key]).addScaledVector(flight.position, p.f);
  let opened = false, now = 0, raf = 0, spot2 = null, width = 1, height = 1;

  // how much of the way across the satellite has flown: a slow drift, then gently up to an even speed
  const passed = t => { const u = Math.min(1, Math.max(0, (t - 4.4) / 2.4)); return 0.02 * t + 0.1035 * (2.4 * (u ** 3 - u ** 4 / 2) + Math.max(0, t - 6.8)); };

  function draw(t) {
    now = t;
    const x = mix(-W / 2 - 9, W / 2 + 12, passed(t));
    flight.position.set(x, 17 + ease(12.6, 15, t) * 14, 0);
    flight.rotation.set(0.42 * ease(5.2, 7.4, t), Math.sin(t * 0.7) * 0.03, Math.sin(t * 0.9) * 0.03);
    if (t < 5 || !opened) { opened = t >= 5; mixer.setTime(Math.min(unfold - 1e-3, Math.max(0, t - 1.25) * 0.72)); }
    flight.visible = t < 15.1;
    picture.visible = earth.visible = t > 2.8; crops.visible = t > 4.5;
    U.scan.value = t >= 14 ? 999 : x + 1.3;
    U.high.value = mix(0.52, 0.02, ease(14.4, 16.6, t));
    const at = x + 1.3, light = ease(-W / 2 - 1.5, -W / 2 + 5, at) * (1 - ease(W / 2 - 5, W / 2 + 1.5, at));
    U.light.value = light; U.lo.value = along(course.lo, at); U.hi.value = along(course.hi, at);
    fan.visible = light > 0;
    if (light > 0) {
      flight.updateMatrixWorld();                       // from the whole slit of the camera, wherever the satellite leans
      F.a.value.set(1.3, -1.9, -1.3).applyMatrix4(flight.matrixWorld); F.b.value.set(1.3, -1.9, 1.3).applyMatrix4(flight.matrixWorld);
      F.c.value.set(at, 0.05, U.lo.value); F.d.value.set(at, 0.05, U.hi.value);
    }
    const s = 1 - ease(14.5, 15.9, t);
    place.scale.setScalar(Math.max(0.001, s)); place.visible = s > 0.01;
    // the last view is straight down. Over the page's map it has the map's own scale, so nothing jumps when the film fades
    const high = spot2 ? height / (2 * TAN * spot2.perKm / K) : HIGH;
    let i = 0;
    while (i < P.length - 2 && t > P[i + 1].t) i++;
    const k = ease(P[i].t, P[i + 1].t, t), u = Math.min(1, Math.max(0, (t - SETTLE[0]) / (SETTLE[1] - SETTLE[0]))), down = u * u * u * (u * (6 * u - 15) + 10);
    eye.lerpVectors(point(P[i], 'e', a), point(P[i + 1], 'e', b), k);
    look.lerpVectors(point(P[i], 'l', a), point(P[i + 1], 'l', b), k);
    const narrow = Math.max(1, 1.2 / cam.aspect);     // step back on tall screens so the land still fits
    if (narrow > 1) {
      const back = mix(Math.sqrt(narrow) * (narrow > 1.01 ? 1.35 : 1), narrow * (1 + 0.24 * ease(5.5, 7.8, t) * (1 - down)), ease(5, 7.6, t));
      eye.sub(look).multiplyScalar(spot2 ? mix(back, 1, down) : back).add(look);
    }
    // Settling: rising, turning north up, coming closer and moving into place are one motion, eased together. In angles,
    // not along a line: on a line the camera stays turned until it is overhead and then snaps round.
    a.copy(eye).sub(look);
    const dist = a.length(), turn = Math.atan2(a.x, a.z) * (1 - down) ** 2, rise = mix(Math.asin(a.y / dist), Math.PI / 2, down), far = dist * (high / dist) ** down;
    look.multiplyScalar(1 - down);
    cam.up.set(-Math.sin(rise) * Math.sin(turn), Math.cos(rise), -Math.sin(rise) * Math.cos(turn));
    eye.set(Math.cos(rise) * Math.sin(turn), Math.sin(rise), Math.cos(rise) * Math.cos(turn)).multiplyScalar(far).add(look);
    cam.position.copy(eye); cam.lookAt(look);
    cam.near = Math.max(0.5, eye.distanceTo(look) * 0.12); cam.far = cam.near * 60 + 120;   // keeps the thin map layers apart from far away
    const wide = width > 900;                         // the satellite starts beside the words
    const ox = wide ? -width * 0.13 * (1 - ease(4.8, 7.2, t)) : 0, oy = wide ? 0 : -height * 0.1;
    cam.setViewOffset(width, height, mix(ox, spot2 ? width / 2 - spot2.x - CX * spot2.perKm : 0, down), mix(oy, spot2 ? height / 2 - spot2.y - CY * spot2.perKm : 0, down), width, height);
    // it flies in from the left edge and slows down beside the words; the wing opens on the way
    const away = (1 - Math.min(1, t / 2.9)) ** 3;
    sat.position.set(0, 0, 0);
    if (away > 0) {
      cam.updateMatrixWorld();
      const reach = TAN * cam.aspect * eye.distanceTo(flight.position) * (1 + 2 * Math.abs(ox) / width) + 5.5;
      sat.position.setFromMatrixColumn(cam.matrixWorld, 0).multiplyScalar(-reach * away);
      sat.position.y -= 2.4 * away;
    }
    sat.rotation.x = 0.3 * away;
    renderer.render(scene, cam);
    onframe(t);
  }

  function resize() {
    width = canvas.clientWidth || 1; height = canvas.clientHeight || 1;
    renderer.setSize(width, height, false);
    cam.aspect = width / height;
  }
  function paint() { const c = colours(); U.grain.value.set(c.grain); U.oilc.value.set(c.oil); }

  resize(); paint();
  draw(9);                                            // everything goes to the graphics card before the film starts
  draw(0);

  return {
    data,
    get time() { return now; },
    /** The light on the ground: where it is and between which ends (scene units), and how strong. */
    get beam() { return { x: U.scan.value, from: U.lo.value, to: U.hi.value, light: U.light.value }; },
    /** The satellite's body on the screen, in pixels. */
    get craft() {
      flight.updateMatrixWorld(true); cam.updateMatrixWorld();
      const m = new THREE.Box3().setFromObject(sat), x = [];
      for (let i = 0; i < 8; i++) x.push((new THREE.Vector3(i & 1 ? m.min.x : m.max.x, i & 2 ? m.min.y : m.max.y, i & 4 ? m.min.z : m.max.z).project(cam).x + 1) / 2 * width);
      const c = sat.getWorldPosition(new THREE.Vector3()).project(cam);
      return { left: Math.min(...x), right: Math.max(...x), x: (c.x + 1) / 2 * width };
    },
    get quality() { return renderer.getPixelRatio(); },
    paint, resize,
    seek: draw,
    /** Where the page's map is: {x, y} = screen pixels of kilometre 0,0 and perKm; null = no map on the first screen. */
    land(p) { spot2 = p; },
    screenOf(kmX, kmY) { const v = new THREE.Vector3((kmX - CX) * K, 0, (kmY - CY) * K).project(cam); return [(v.x + 1) / 2 * width, (1 - v.y) / 2 * height]; },
    /** Plays on from the current second. frame(t) follows every picture; end() once, fail(error) if drawing stops. */
    play({ frame, end, fail }) {
      let prev = 0, slow = 0, seen = 0;
      onframe = frame;
      canvas.addEventListener('webglcontextlost', () => { if (!gone) fail(new Error('the graphics card dropped the picture')); });
      const tick = ms => {
        const dt = prev ? ms - prev : 0; prev = ms;
        if (dt && dt < 400) {                           // a device that lags gets a less sharp picture
          slow += dt;
          if (++seen === 15) { const r = renderer.getPixelRatio(); if (slow / seen > 21 && r > 0.8) { renderer.setPixelRatio(Math.max(0.75, r * 0.8)); resize(); } slow = seen = 0; }
        }
        try { draw(Math.min(END, now + Math.min(dt, 100) / 1000)); } catch (e) { raf = 0; fail(e); return; }
        if (gone) return;
        if (now < END) raf = requestAnimationFrame(tick); else { raf = 0; end(); }
      };
      raf = requestAnimationFrame(tick);
    },
    stop() { cancelAnimationFrame(raf); raf = 0; },
    dispose() {
      gone = true; cancelAnimationFrame(raf);
      scene.traverse(m => { if (m.geometry) m.geometry.dispose(); for (const x of [].concat(m.material || [])) { for (const v of Object.values(x)) if (v && v.isTexture) v.dispose(); x.dispose(); } });
      scene.environment.dispose(); pm.dispose(); renderer.dispose(); renderer.forceContextLoss();
    },
  };
}
