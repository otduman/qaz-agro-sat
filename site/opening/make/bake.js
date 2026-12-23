// Draws the earth once, unrolled onto its texture: slow and rich, never sent to visitors.
import * as THREE from './opening/three.module.min.js';
import { ground, ringOf } from './opening/ground.js';
const OWN = 'opening/' + location.search.slice(1) + '/';
const { w: W, h: H, outline } = await fetch(OWN + 'scene.json').then(r => r.json()), BW = 3072, BH = 896;
const R = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true }); R.setPixelRatio(1); R.setSize(BW, BH); document.body.append(R.domElement);
const tex = await new THREE.TextureLoader().loadAsync(OWN + 'land.webp'); tex.colorSpace = THREE.SRGBColorSpace;
const g = ground(ringOf(outline)), G = new THREE.BufferGeometry();
G.setAttribute('position', new THREE.BufferAttribute(g.pos, 3)); G.setAttribute('uv', new THREE.BufferAttribute(g.uv, 2)); G.setIndex(new THREE.BufferAttribute(g.idx, 1)); G.computeVertexNormals();
{ const n = G.attributes.normal.array; let s = 0; for (let i = 0; i < n.length / 3; i++) s += n[i * 3] * g.out[i * 2] + n[i * 3 + 2] * g.out[i * 2 + 1]; if (s < 0) for (let i = 0; i < n.length; i++) n[i] = -n[i]; window.turned = s < 0; }
const M = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { land: { value: tex }, size: { value: new THREE.Vector2(W, H) } },
  vertexShader: 'varying vec3 p,n;varying vec2 w;void main(){p=position;n=normal;w=uv;gl_Position=vec4(uv*2.-1.,0.,1.);}',
  fragmentShader: `uniform sampler2D land;uniform vec2 size;varying vec3 p,n;varying vec2 w;
    float h(vec3 q){q=fract(q*.3183099+.1);q*=17.;return fract(q.x*q.y*q.z*(q.x+q.y+q.z));}
    float ns(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
    float fb(vec3 q){return .5*ns(q)+.25*ns(q*2.03)+.125*ns(q*4.1)+.0625*ns(q*8.3);}
    vec2 stone(vec3 q){vec3 i=floor(q),f=fract(q);float a=9.,id=0.;for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){vec3 g=vec3(x,y,z),o=vec3(h(i+g),h(i+g+7.7),h(i+g+3.1));float e=length(g+o-f);if(e<a){a=e;id=h(i+g+5.5);}}return vec2(a,id);}
    float bump(vec3 q){return fb(q*vec3(2.6,4.5,2.6))+.5*fb(q*9.);}
    // thickness of one layer along the border: its own rhythm, often nothing at all, sometimes very thick
    float th(float f,float s,float none,float most){vec3 q=vec3(p.x*f+s,s*3.7,p.z*f-s);float a=.62*ns(q)+.38*ns(q*2.7+5.);return most*pow(max(0.,(a-none)/(1.-none)),1.4);}
    void main(){
      float g=fb(p*vec3(3.,7.,3.)),k=fb(p*12.),e0=(g-.47)*.34+(k-.47)*.10;                // ragged edges between layers
      float slip=(ns(vec3(floor(p.x*.23+ns(p*.4)*1.3),2.,floor(p.z*.23)))-.5)*.55;          // old breaks: beds jump up or down
      float y=-p.y+e0+slip*smoothstep(.15,.6,-p.y);
      float b0=.07+th(.33,1.3,.18,.62),b1=b0+th(.21,8.1,.30,1.5),b2=b1+th(.40,15.7,.46,1.3),b3=b2+th(.17,23.9,.30,2.6),b4=b3+th(.52,31.3,.50,1.5);
      float f=.05;
      vec3 c=vec3(.030,.021,.015);                                                         // black steppe topsoil
      vec3 loam=mix(vec3(.115,.064,.032),vec3(.19,.115,.058),fb(p*vec3(.7,2.,.7))*1.2);
      vec3 sand=vec3(.50,.36,.20)*(.85+.3*fb(vec3(p.x*.4,y*9.,p.z*.4)));
      vec3 clay=mix(vec3(.27,.125,.055),vec3(.38,.235,.11),smoothstep(.3,.65,fb(vec3(p.x*.35,y*2.2,p.z*.35)+3.)));
      vec3 marl=vec3(.47,.43,.35)*(.8+.35*fb(vec3(p.x*.6,y*6.,p.z*.6)));
      vec3 rock=mix(vec3(.135,.118,.105),vec3(.31,.275,.235),fb(p*vec3(1.1,3.,1.1))*1.35);rock=mix(rock,vec3(.24,.16,.115),smoothstep(.52,.7,ns(p*vec3(.35,.6,.35)+11.))*.7);
      c=mix(c,loam,smoothstep(b0-f,b0+f,y));c=mix(c,sand,smoothstep(b1-f,b1+f,y));c=mix(c,clay,smoothstep(b2-f,b2+f,y));
      c=mix(c,marl,smoothstep(b3-f,b3+f,y));c=mix(c,rock,smoothstep(b4-f,b4+f,y));
      vec2 s=stone(p*vec3(2.6,3.6,2.6)+k*.5);float many=smoothstep(.35,.75,ns(p*vec3(.3,.9,.3)+21.));   // stones lie in nests
      float st=(1.-smoothstep(.20,.32,s.x))*step(1.-.62*many,s.y)*smoothstep(b0,b0+.35,y);
      c=mix(c,mix(vec3(.23,.205,.175),vec3(.50,.45,.38),fract(s.y*7.)),st*.9);
      vec2 s2=stone(p*vec3(7.,9.,7.));c=mix(c,vec3(.36,.32,.26),(1.-smoothstep(.18,.3,s2.x))*step(.8,s2.y)*smoothstep(b1,b1+.3,y)*.6);
      float crack=smoothstep(.03,.0,abs(fb(p*vec3(1.4,.55,1.4)+4.)-.47))*smoothstep(b2,b3+.4,y);c*=1.-.6*crack;
      float root=smoothstep(.022,.0,abs(fb(p*vec3(5.,1.1,5.)+9.)-.47))*(1.-smoothstep(b0,b0+.7,y));c=mix(c,vec3(.17,.12,.07),root*.5);
      c*=.66+.85*g+.35*(k-.45);
      vec3 grass=texture2D(land,vec2(p.x/size.x+.5,.5-p.z/size.y)).rgb;                    // turf hangs over the edge
      c=mix(grass*.6,c,smoothstep(.03,.11,-p.y+(ns(p*6.)-.5)*.2));
      vec3 m=normalize(n);float e=.05,q0=bump(p);
      vec3 gr=vec3(bump(p+vec3(e,0,0))-q0,bump(p+vec3(0,e,0))-q0,bump(p+vec3(0,0,e))-q0)/e;m=normalize(m-(gr-dot(gr,m)*m)*.17);
      float l=max(0.,dot(m,normalize(vec3(-.55,.62,.62)))),l2=max(0.,dot(m,normalize(vec3(.7,.15,.5))));
      c*=.34+1.75*l+.30*l2;
      gl_FragColor=vec4(c,1.);
      #include <colorspace_fragment>
    }` });
const S = new THREE.Scene(), mesh = new THREE.Mesh(G, M); mesh.frustumCulled = false; S.add(mesh);
R.setClearColor(0x4a4038); R.render(S, new THREE.Camera());
window.baked = R.domElement.toDataURL('image/png'); window.info = `${g.columns} columns, ${g.pos.length / 3} corners, ${g.idx.length / 3} triangles, normals turned: ${window.turned}`;
