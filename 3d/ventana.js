// Ventana de desecación en 3D: las 13 horas de trabajo del 15/06/2026, medidas en la estación de Viru Viru.
// Todo lo que se ve es función de la hora: el sol está donde estaba, el anemómetro y la manga responden al viento
// medido, llueve cuando llovió, y la máquina solo aplica en las horas aptas.
//
// La página lo importa recién cuando alguien lo abre (index.html, el visor). Los modelos salen de
// herramientas/ventana3d.py. three.js es three 0.188 recortado con esbuild a lo que se usa acá.
import * as T from './three.js';

// [hora, °C, humedad %, viento a 10 m km/h, viento a 2 m km/h, dirección °, Delta T, llueve, ok lluvia, ok viento, ok Delta T]
// De datos/estacion.csv y regla.py del repo ventana-desecacion. Apta = las tres condiciones a la vez.
const HORAS = [
  [6, 15, 100, 16.7, 12.5, 180, 0, 1, 0, 0, 0], [7, 15, 100, 14.8, 11.1, 180, 0, 1, 0, 1, 0], [8, 15, 100, 16.7, 12.5, 180, 0, 1, 0, 0, 0],
  [9, 16, 94, 18.5, 13.8, 160, .7, 0, 1, 0, 0], [10, 17, 88, 18.5, 13.8, 160, 1.4, 0, 1, 0, 0], [11, 17, 88, 20.4, 15.3, 170, 1.4, 0, 1, 0, 0],
  [12, 18, 83, 20.4, 15.3, 170, 2.1, 0, 1, 0, 1], [13, 18, 78, 22.2, 16.6, 170, 2.7, 0, 1, 0, 1], [14, 18, 78, 16.7, 12.5, 160, 2.7, 0, 1, 0, 1],
  [15, 18, 78, 16.7, 12.5, 170, 2.7, 0, 1, 0, 1], [16, 18, 78, 13, 9.7, 170, 2.7, 0, 1, 1, 1], [17, 17, 82, 11.1, 8.3, 170, 2.1, 0, 1, 1, 1],
  [18, 17, 82, 11.1, 8.3, 170, 2.1, 0, 1, 1, 1]];
const apta = f => f[8] && f[9] && f[10];
const FIN = 19;

const TX = {
  es: { apta: 'Apta', no: 'No apta', lluvia: '6 h sin lluvia', viento: 'Viento a 2 m', dt: 'Delta T', llueve: 'llueve', cerca: 'llueve pronto', seco: 'sí', vistas: { todo: 'Parcela', maquina: 'Máquina', torre: 'Torre', sensores: 'Sensores' }, hora: 'Hora del día', play: 'Reproducir el día', pausa: 'Pausar', cargando: 'Cargando el modelo', falla: 'Este navegador no pudo mostrar el 3D.', lienzo: 'Modelo 3D: una pulverizadora, una torre meteorológica y una manga de viento sobre un lote. Se gira arrastrando.', ayuda: 'Arrastrá para girar' },
  en: { apta: 'Suitable', no: 'Not suitable', lluvia: '6 h without rain', viento: 'Wind at 2 m', dt: 'Delta T', llueve: 'raining', cerca: 'rain soon', seco: 'yes', vistas: { todo: 'Field', maquina: 'Sprayer', torre: 'Tower', sensores: 'Sensors' }, hora: 'Time of day', play: 'Play the day', pausa: 'Pause', cargando: 'Loading the model', falla: 'This browser could not show the 3D view.', lienzo: '3D model: a sprayer, a weather tower and a windsock on a field. Drag to rotate.', ayuda: 'Drag to rotate' }
};

const CSS = `
.esc3d{position:relative;width:100%;height:min(calc(100vh - 170px),600px);height:min(calc(100dvh - 170px),600px);min-height:360px;overflow:hidden;background:#000;color:#fff;font:14px/1.3 var(--sans);user-select:none;-webkit-user-select:none}
.esc3d canvas{position:absolute;left:0;top:0;width:100%;height:100%;display:block;cursor:grab;touch-action:none;outline:0;opacity:0;transition:opacity .8s}
.esc3d canvas:active{cursor:grabbing}.esc3d.listo canvas{opacity:1}.esc3d canvas:focus-visible{box-shadow:inset 0 0 0 2px var(--aqua)}
.esc3d .poster{position:absolute;left:0;top:0;width:100%;height:100%;max-height:none;object-fit:cover;opacity:.5;background:#000;transition:opacity .8s}.esc3d.listo .poster{opacity:0}
.esc3d .carga{position:absolute;left:50%;top:50%;width:190px;margin-left:-95px;text-align:center;font:12px/1.6 var(--pixel);letter-spacing:.04em}
.esc3d .carga i{display:block;height:4px;margin-top:10px;background:linear-gradient(var(--aqua),var(--aqua)) 0 0/var(--k,0%) 100% no-repeat rgba(255,255,255,.18)}.esc3d.listo .carga{display:none}
.esc3d .dato,.esc3d .vistas,.esc3d .tira{opacity:0;transition:opacity .6s .3s}.esc3d.listo .dato,.esc3d.listo .vistas,.esc3d.listo .tira{opacity:1}
.esc3d .dato{position:absolute;left:18px;top:16px;pointer-events:none;text-shadow:0 0 12px #000,0 0 4px #000}
.esc3d .reloj{display:flex;align-items:baseline;gap:12px;font:700 40px/1 var(--display);letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.esc3d .reloj b{font:600 16px/1 var(--display);letter-spacing:0;color:#ffb27a}.esc3d.si .reloj b{color:#8fe07a}
.esc3d ul{list-style:none;margin-top:12px}.esc3d li{display:flex;align-items:center;gap:8px;padding:2px 0;color:#c3ccce}
.esc3d li::before{content:"";flex:none;width:8px;height:8px;background:#ff9a5c}.esc3d li.ok::before{background:#7fd45c}
.esc3d li em{font-style:normal;font-weight:600;color:#fff;font-variant-numeric:tabular-nums}
.esc3d .vistas{position:absolute;right:14px;top:14px;display:flex;padding:3px;border-radius:999px;background:rgba(20,25,27,.78)}
.esc3d .vistas button{width:auto;height:34px;padding:0 13px;border-radius:999px;background:none;font:500 14px/1 var(--sans);color:#c3ccce}
.esc3d .vistas button:hover{color:#fff;background:rgba(255,255,255,.1)}.esc3d .vistas button[aria-pressed=true]{color:#000;background:#fff}
.esc3d .tira{position:absolute;left:14px;right:14px;bottom:12px;display:flex;align-items:center;gap:12px}
.esc3d .tira::before{content:"";position:absolute;left:-14px;right:-14px;bottom:-12px;height:120px;background:linear-gradient(transparent,rgba(0,0,0,.82));pointer-events:none}
.esc3d .tira button{position:relative;width:42px;height:42px;background:rgba(40,47,50,.85)}.esc3d .tira button svg{width:14px;height:14px;fill:currentColor;stroke:none}
.esc3d .horas{position:relative;flex:1;height:42px}
.esc3d .horas ol{position:absolute;left:0;right:0;top:4px;display:flex;gap:3px;list-style:none}
.esc3d .horas li{display:block;flex:1;padding:0;text-align:center;font:12px/1 var(--pixel);color:#a9b4b7;text-shadow:0 0 6px #000}
.esc3d .horas li::before{display:block;width:auto;height:14px;margin-bottom:6px;background:rgba(150,170,176,.34)}.esc3d .horas li.ok::before{background:#7fd45c}.esc3d .horas li.ya{color:#fff}
.esc3d .horas u{position:absolute;top:0;left:0;width:3px;height:22px;margin-left:-1px;background:#fff;box-shadow:0 0 10px rgba(255,255,255,.7);pointer-events:none}
.esc3d input{position:absolute;left:0;top:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer;touch-action:none}.esc3d input:focus-visible+u{outline:2px solid var(--aqua);outline-offset:3px}
@media(max-width:599px){.esc3d{height:min(calc(100vh - 190px),620px);height:min(calc(100dvh - 190px),620px)}
  .esc3d .dato{left:14px;top:62px}.esc3d .reloj{font-size:32px}.esc3d ul{margin-top:8px}.esc3d .dato li{font-size:13px}
  .esc3d .vistas{left:12px;right:12px;top:12px}.esc3d .vistas button{flex:1;padding:0 4px}
  .esc3d .horas li:nth-child(even){color:transparent;text-shadow:none}.esc3d .horas ol{gap:2px}}
`;

const lerp = (a, b, k) => a + (b - a) * k, lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const suave = (a, b, v) => { const t = lim((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const RAD = Math.PI / 180;

/** El sol sobre Viru Viru (17,64° S, 63,13° O) el 15 de junio. Norte = -X, este = -Z. */
function sol(h, v) {
  const f = -17.64 * RAD, d = 23.31 * RAD, H = (h - 3.13 / 15 - 12) * 15 * RAD;
  const este = -Math.cos(d) * Math.sin(H), norte = Math.cos(f) * Math.sin(d) - Math.sin(f) * Math.cos(d) * Math.cos(H), alto = Math.sin(f) * Math.sin(d) + Math.cos(f) * Math.cos(d) * Math.cos(H);
  return v.set(-norte, alto, -este);
}
/** Los valores a una hora cualquiera, mezclados con la hora siguiente. */
function clima(h) {
  const i = lim(Math.floor(h) - 6, 0, 12), k = suave(.55, 1, h % 1), a = HORAS[i], b = HORAS[Math.min(12, i + 1)];
  return { v10: lerp(a[3], b[3], k), dir: lerp(a[5], b[5], k), lluvia: lerp(a[7], b[7], k) };
}

export async function abrir(caja, { lang = 'es', quieto = false, poster = '' } = {}) {
  if (!document.getElementById('v3css')) { const s = document.createElement('style'); s.id = 'v3css'; s.textContent = CSS; document.head.append(s); }
  let t = TX[lang];
  const el = document.createElement('div'); el.className = 'esc3d';
  el.innerHTML = `<img class="poster" src="${poster}" alt=""><canvas tabindex="0" role="img"></canvas><div class="carga"><span></span><i></i></div>
    <div class="dato"><div class="reloj"><span></span><b></b></div><ul><li></li><li></li><li></li></ul></div>
    <div class="vistas">${['todo', 'maquina', 'torre', 'sensores'].map(v => `<button type="button" data-v="${v}" aria-pressed="${v === 'todo'}"></button>`).join('')}</div>
    <div class="tira"><button type="button" class="play"></button><div class="horas"><ol>${HORAS.map(f => `<li class="${apta(f) ? 'ok' : ''}">${f[0]}</li>`).join('')}</ol><input type="range" min="6" max="18.99" step="any"><u></u></div></div>`;
  caja.replaceChildren(el);
  const $ = s => el.querySelector(s), lienzo = $('canvas'), rango = $('input'), aguja = $('u'), play = $('.play');
  const carga = k => $('.carga i').style.setProperty('--k', (k * 100).toFixed(0) + '%');

  let hora = quieto ? 16.6 : 6, andando = !quieto, visible = true, tomado = false, vista = 'todo', ultima = -1;
  const escribir = () => {
    const f = HORAS[lim(Math.floor(hora) - 6, 0, 12)], n = v => v.toLocaleString(lang, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    $('.reloj span').textContent = String(f[0]).padStart(2, '0') + ':00'; $('.reloj b').textContent = apta(f) ? t.apta : t.no; el.classList.toggle('si', !!apta(f));
    const li = el.querySelectorAll('.dato li');
    [[t.lluvia, f[8] ? t.seco : f[7] ? t.llueve : t.cerca, f[8]], [t.viento, n(f[4]) + ' km/h', f[9]], [t.dt, n(f[6]), f[10]]].forEach(([k, v, ok], i) => { li[i].innerHTML = `${k} <em>${v}</em>`; li[i].classList.toggle('ok', !!ok); });
    el.querySelectorAll('.horas li').forEach((q, i) => q.classList.toggle('ya', i === f[0] - 6));
    rango.setAttribute('aria-valuetext', `${f[0]}:00, ${apta(f) ? t.apta : t.no}`); ultima = f[0];
  };
  const rotulos = () => {
    lienzo.setAttribute('aria-label', t.lienzo); rango.setAttribute('aria-label', t.hora); $('.carga span').textContent = t.cargando;
    el.querySelectorAll('.vistas button').forEach(b => { b.textContent = t.vistas[b.dataset.v]; });
    play.innerHTML = andando ? '<svg viewBox="0 0 12 12"><path d="M2 1h3v10H2zM7 1h3v10H7z"/></svg>' : '<svg viewBox="0 0 12 12"><path d="M2 1l9 5-9 5z"/></svg>';
    play.setAttribute('aria-label', andando ? t.pausa : t.play); escribir();
  };
  rotulos();

  // ---------- escena ----------
  const movil = matchMedia('(pointer: coarse)').matches || innerWidth < 700;
  let r;
  try { r = new T.WebGLRenderer({ canvas: lienzo, antialias: true, alpha: false, powerPreference: 'high-performance' }); } catch (e) { $('.carga').textContent = t.falla; throw e; }
  let dpr = Math.min(devicePixelRatio || 1, movil ? 1.75 : 2);
  r.setPixelRatio(dpr); r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.22; r.shadowMap.enabled = true; r.shadowMap.type = T.PCFShadowMap; r.setClearColor(0x000000);
  const esc = new T.Scene(), cam = new T.PerspectiveCamera(30, 1, .5, 160);

  { // los reflejos: un estudio negro con tres paneles de luz
    const e = new T.Scene(), panel = (x, y, z, a, b, c, k) => { const m = new T.Mesh(new T.BoxGeometry(a, b, .1), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); e.add(m); };
    e.add(new T.Mesh(new T.SphereGeometry(40, 24, 12), new T.MeshBasicMaterial({ color: 0x1b2529, side: T.BackSide })));
    panel(-14, 12, 10, 14, 8, '#ffe6c4', 7); panel(4, 9, -20, 26, 6, '#9be7ef', 6); panel(20, 8, 6, 7, 12, '#dff4f8', 3); panel(0, 24, 0, 16, 16, '#eaf6fa', 2.2);
    const g = new T.PMREMGenerator(r); esc.environment = g.fromScene(e, .03).texture; g.dispose();
  }
  const luz = new T.DirectionalLight(0xffffff, 3); luz.castShadow = true; luz.shadow.mapSize.setScalar(movil ? 1536 : 2048); luz.shadow.bias = -.0006; luz.shadow.normalBias = .035; luz.shadow.radius = 3;
  Object.assign(luz.shadow.camera, { left: -18, right: 18, top: 17, bottom: -17, near: 5, far: 85 }); luz.target.position.set(0, 0, -2);
  const contra = new T.DirectionalLight(0x8fe3ee, 1.3); contra.position.set(6, 13, -30);
  const cielo = new T.HemisphereLight(0xcfe6ee, 0x3a2a1c, .5);
  esc.add(luz, luz.target, contra, cielo);

  // ---------- modelos ----------
  const gl = new T.GLTFLoader().setMeshoptDecoder(T.MeshoptDecoder);
  let glb;
  try { glb = await gl.loadAsync(new URL('./ventana.glb', import.meta.url).href, e => carga(e.total ? e.loaded / e.total : .5)); } catch (e) { $('.carga').textContent = t.falla; r.dispose(); throw e; }
  const todo = glb.scene; esc.add(todo); todo.updateMatrixWorld(true);
  const N = {}; todo.traverse(o => { if (o.name) N[o.name] = o; });
  const extras = todo.userData, mats = {};
  // cada pieza que se mueve cuelga de su punto de giro
  const G = {};
  for (const [n, p] of Object.entries(JSON.parse(extras.giros))) { const o = N[n], g = new T.Group(); o.parent.add(g); g.position.set(...p); g.updateMatrixWorld(true); G[n] = g; g.attach(o); }
  todo.updateMatrixWorld(true);
  todo.traverse(o => { if (!o.isMesh) return; const m = o.material; mats[m.name] = m; o.castShadow = m.name !== 'vidrio' && m.name !== 'suelo'; o.receiveShadow = m.name !== 'vidrio'; if (m.map) m.map.anisotropy = 8; if (m.normalMap) { m.normalMap.anisotropy = 4; m.normalScale.setScalar(1.1); } });
  mats.suelo.envMapIntensity = .5; mats.corte.envMapIntensity = .15; mats.zocalo.envMapIntensity = .25; mats.zocalo.roughness = .85; mats.vidrio.depthWrite = false; mats.vidrio.envMapIntensity = 2;
  const maq = N.maquina;

  // ---------- plantas: miles de copias que se mecen y se secan detrás de la máquina ----------
  const U = { t: { value: 0 }, w: { value: .5 }, botalon: { value: -99 } };
  const mecer = (m, instancia) => {
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, { uT: U.t, uW: U.w, uB: U.botalon });
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uT,uW,uB;varying float vSeco;varying float vAlto;')
        .replace('#include <begin_vertex>', instancia ? `#include <begin_vertex>
          vec3 pie=instanceMatrix[3].xyz; vAlto=position.y;
          vSeco=smoothstep(0.,4.5,uB-pie.x)*step(abs(pie.z),7.45)*step(-11.7,pie.x);
          float on=sin(uT*(2.2+uW*2.6)+pie.x*.9+pie.z*.7)*.5+sin(uT*5.3+pie.x*3.1+pie.z)*.18;
          float q=position.y*position.y*(1.+position.y)*uW;
          transformed.y*=1.-.32*vSeco;
          transformed+=(vec3(-1.,0.,0.)*mat3(instanceMatrix))*q*(1.1+on)*(1.-.5*vSeco);`
        : `#include <begin_vertex>
          vSeco=0.;vAlto=1.; float a=smoothstep(2.4,7.,position.y); float on=sin(uT*(1.5+uW)+position.x*1.3+position.z)*.6+sin(uT*4.1+position.x*4.+position.y*3.)*.25;
          transformed.x-=a*uW*(.34+.22*on); transformed.y+=a*uW*.07*sin(uT*3.7+position.x*5.+position.z*4.);`);
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vSeco;varying float vAlto;')
        .replace('#include <color_fragment>', `#include <color_fragment>
          ${instancia ? 'diffuseColor.rgb*=mix(.42,1.12,smoothstep(0.,.32,vAlto)); float lu=dot(diffuseColor.rgb,vec3(.3,.6,.1)); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(1.7,1.14,.38)*lu*1.95,vSeco);' : ''}`);
    };
    m.customProgramCacheKey = () => instancia ? 'mata' : 'palma'; return m;
  };
  const suelta = o => { const g = o.geometry.clone(); for (const k of ['position', 'normal']) { const a = g.attributes[k], f = new Float32Array(a.count * 3); for (let i = 0; i < a.count; i++) f.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3); g.setAttribute(k, new T.BufferAttribute(f, 3)); } return g.applyMatrix4(o.matrixWorld); };
  const crudo = Uint8Array.from(atob(extras.siembra), c => c.charCodeAt(0)), L = new Int16Array(crudo.buffer), m4 = new T.Matrix4(), q4 = new T.Quaternion(), Y = new T.Vector3(0, 1, 0);
  const altura = (x, y) => .10 * Math.sin(x * .33 + 1) * Math.cos(y * .29) + .05 * Math.sin(x * .9 + y * .6);
  for (let k = 1; k <= 4; k++) {
    const o = N['planta_' + k]; o.updateWorldMatrix(true, true); const mallas = []; o.traverse(c => c.isMesh && mallas.push(c)); o.removeFromParent();
    const sitio = []; for (let i = 0; i < L.length; i += 5) if (L[i] === k * 1000 && (!movil || i % 15)) sitio.push(i);
    for (const c of mallas) {
      const mt = c.material.clone(); if (c.material.name !== 'rastrojo') mecer(mt, true);
      const im = new T.InstancedMesh(suelta(c), mt, sitio.length);
      sitio.forEach((i, n) => { const x = L[i + 1] / 1000, y = L[i + 2] / 1000, e = L[i + 4] / 1000; im.setMatrixAt(n, m4.compose(new T.Vector3(x, altura(x, y) * (y > 7.7 ? .25 : 1) - .01, -y), q4.setFromAxisAngle(Y, L[i + 3] / 1000), new T.Vector3(e, e, e))); });
      im.receiveShadow = true; im.castShadow = !movil; im.frustumCulled = false; im.userData.mata = true; esc.add(im);
    }
  }
  for (let k = 1; k <= 3; k++) { const o = N['palma_' + k], ms = []; o.traverse(c => c.isMesh && ms.push(c)); for (const c of ms) { const n = new T.Mesh(suelta(c), c.material.name === 'tronco' ? c.material : mecer(c.material.clone(), false)); n.castShadow = n.receiveShadow = true; n.frustumCulled = false; esc.add(n); } o.removeFromParent(); }

  // ---------- lluvia, chorros y deriva ----------
  const punto = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), d = g.createRadialGradient(32, 32, 0, 32, 32, 32); d.addColorStop(0, '#fff'); d.addColorStop(.25, 'rgba(255,255,255,.5)'); d.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = d; g.fillRect(0, 0, 64, 64); return new T.CanvasTexture(c); })();
  const azar = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
  const gotas = (() => {
    const n = movil ? 750 : 1300, p = new Float32Array(n * 6), f = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { const x = -12.6 + azar() * 25.2, y = azar() * 12, z = -12.8 + azar() * 21.2; p.set([x, y, z, x, y, z], i * 6); f[i * 2 + 1] = 1; }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('f', new T.BufferAttribute(f, 1));
    const m = new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { t: U.t, k: { value: 0 }, v: { value: 4 } },
      vertexShader: 'attribute float f;uniform float t,v;varying float a;void main(){vec3 p=position;float y=mod(p.y-t*9.,12.);p.y=y+f*.34;float in_=v*(12.-y)/9.;p.x+=2.5-in_*.35-f*-.12;p.x=clamp(p.x,-12.8,12.8);a=(1.-f*.9)*smoothstep(12.,8.,y);gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}',
      fragmentShader: 'uniform float k;varying float a;void main(){gl_FragColor=vec4(.72,.88,.95,a*k*.62);}' });
    const l = new T.LineSegments(g, m); l.frustumCulled = false; esc.add(l); return l;
  })();
  const chorro = (() => {
    const p = [], u = [], ix = []; let n = 0;
    for (let y = -7.15; y < 7.3; y += .5) for (let k = 0; k < 2; k++) { const x = -3.52 - .04 * k; p.push(x, .79, -y, x - .16 - .14 * k, .05, -y + .4, x - .16 - .14 * k, .05, -y - .4); u.push(.5, 1, 0, 0, 1, 0); ix.push(n, n + 1, n + 2); n += 3; }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(p), 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(u), 2)); g.setIndex(ix);
    const m = new T.ShaderMaterial({ transparent: true, depthWrite: false, side: T.DoubleSide, uniforms: { t: U.t, k: { value: 0 } },
      vertexShader: 'varying vec2 u;varying vec3 w;void main(){u=uv;w=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: 'uniform float t,k;varying vec2 u;varying vec3 w;float h(vec2 p){return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}void main(){float r=(u.x-.5)/max(.04,1.-u.y);float s=n(vec2(r*26.+w.z*7.,u.y*7.+t*9.))*.6+n(vec2(r*60.,u.y*16.+t*15.))*.4;float a=(.18+.82*u.y)*smoothstep(0.,.14,u.y)*smoothstep(.52,.34,abs(r))*(.35+s);gl_FragColor=vec4(.86,.97,1.,a*k*.72);}' });
    const q = new T.Mesh(g, m); q.frustumCulled = false; maq.add(q); return q;
  })();
  const deriva = (() => {
    const n = movil ? 420 : 900, p = new Float32Array(n * 3), s = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) { p.set([0, 0, -(Math.floor(azar() * 29) * .5 - 7.15)], i * 3); s.set([azar(), azar(), azar(), azar()], i * 4); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('s', new T.BufferAttribute(s, 4));
    const m = new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { t: U.t, k: { value: 0 }, v: { value: 2 }, x: { value: 0 }, e: { value: 1 }, tx: { value: punto } },
      vertexShader: 'attribute vec4 s;uniform float t,v,x,e;varying float a;void main(){float l=fract(t*(.45+s.x*.35)+s.y);vec3 p=position;p.x=x-3.6-l*v*(.55+s.z*.5);p.y=.62-.5*l*(.6+s.w)+.24*sin(l*5.+s.x*9.)*l;p.y=max(p.y,.06);p.z+=(s.w-.5)*.9*l+(s.z-.5)*.2;a=smoothstep(0.,.12,l)*smoothstep(1.,.35,l);vec4 q=viewMatrix*vec4(p,1.);gl_Position=projectionMatrix*q;gl_PointSize=e*(.10+.42*l)/-q.z;}',
      fragmentShader: 'uniform sampler2D tx;uniform float k;varying float a;void main(){float d=texture2D(tx,gl_PointCoord).a;gl_FragColor=vec4(.85,.96,1.,d*a*k*.2);}' });
    const q = new T.Points(g, m); q.frustumCulled = false; esc.add(q); return q;
  })();

  // ---------- luces de la máquina y de la torre ----------
  const brillo = (c, e) => { const s = new T.Sprite(new T.SpriteMaterial({ map: punto, color: c, transparent: true, depthWrite: false, blending: T.AdditiveBlending })); s.scale.setScalar(e); return s; };
  const faros = [-.445, .445].map(z => { const b = brillo('#ffe9c2', 1.1); b.position.set(3.2, 1.79, z); maq.add(b); return b; }), techo = [-.56, -.2, .2, .56].map(z => { const b = brillo('#fff0d8', .7); b.position.set(3.06, 3.41, z); maq.add(b); return b; });
  const foco = new T.SpotLight(0xffe4b8, 0, 17, .62, .7, 1.4); foco.position.set(3.1, 3.3, 0); foco.target.position.set(10, 0, 0); maq.add(foco, foco.target);
  const giratoria = brillo('#ffa733', 1.6); giratoria.position.set(1.25, 3.62, -.55); maq.add(giratoria);
  const roja = brillo('#ff3a26', 1.3); roja.position.set(4.6, 9.72, -10.9); esc.add(roja);

  // ---------- cámara ----------
  const ctl = new T.OrbitControls(cam, lienzo); Object.assign(ctl, { enableDamping: true, dampingFactor: .07, enablePan: false, minPolarAngle: .25, maxPolarAngle: 1.5, rotateSpeed: .7, zoomSpeed: .7 });
  const VISTAS = { todo: { p: [-19.6, 17, 37.5], h: [.2, 1.1, -1.7], min: 16, max: 75 }, maquina: { p: [8.6, 4.1, 10.6], h: [-.5, 1.5, 0], min: 5, max: 26 }, torre: { p: [-4.6, 7.2, 9.6], h: [5.0, 4.7, -10.9], min: 6, max: 34 }, sensores: { p: [2.3, 11.2, -4.6], h: [4.6, 9.55, -10.9], min: 3, max: 14 } };
  const lejos = () => Math.max(1, Math.pow(1.6 / cam.aspect, vista === 'todo' ? .62 : .42)), meta = { p: new T.Vector3(), h: new T.Vector3() }, desde = { p: new T.Vector3(), h: new T.Vector3() }, v3 = new T.Vector3();
  let viaje = 1, xPrev = 0;
  const irA = (v, ya) => {
    vista = v; const c = VISTAS[v]; meta.h.set(...c.h); meta.p.set(...c.p); if (v === 'todo' && cam.aspect < 1) { meta.h.y += 1.6; meta.p.y += 1.6; } if (v === 'maquina') { meta.h.x += maq.position.x; meta.p.x += maq.position.x; }
    meta.p.sub(meta.h).multiplyScalar(lejos()).add(meta.h); desde.p.copy(cam.position); desde.h.copy(ctl.target); viaje = ya || quieto ? 1 : 0; ctl.minDistance = 1; ctl.maxDistance = 200;
    if (viaje === 1) { cam.position.copy(meta.p); ctl.target.copy(meta.h); fijar(); }
    el.querySelectorAll('.vistas button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === v));
  };
  const fijar = () => { ctl.minDistance = VISTAS[vista].min; ctl.maxDistance = VISTAS[vista].max * lejos(); };
  ctl.addEventListener('start', () => { tomado = true; viaje = 1; fijar(); });
  const medir = () => { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; r.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); deriva.material.uniforms.e.value = h * dpr / (2 * Math.tan(cam.fov * RAD / 2)); if (!tomado) irA(vista, true); };

  // ---------- la escena a una hora ----------
  const s3 = new T.Vector3(), cc = new T.Color(), calido = new T.Color('#ff9550'), claro = new T.Color('#fff1dc'), gris = new T.Color('#b9cbd4');
  let giroCopas = 0, soplo = 0;
  function poner(h, dt) {
    const c = clima(h), tt = U.t.value; sol(h, s3); const alt = Math.asin(s3.y) / RAD, dia = suave(-3, 14, alt), nublado = c.lluvia * .85, oscuro = 1 - suave(0, 9, alt);
    luz.position.copy(s3); luz.position.y = Math.max(.09, s3.y); luz.position.normalize().multiplyScalar(42).add(luz.target.position);
    luz.intensity = 4.4 * dia * (1 - nublado * .8); luz.color.copy(cc.copy(calido).lerp(claro, suave(1, 24, alt)).lerp(gris, nublado));
    contra.intensity = lerp(1.35, 1, dia) * (1 - c.lluvia * .45); cielo.intensity = lerp(.34, .75, dia); esc.environmentIntensity = lerp(.26, .55, dia);
    mats.suelo.roughness = lerp(.95, .66, c.lluvia); mats.suelo.color.setScalar(lerp(1, .66, c.lluvia));
    // viento: rachas suaves alrededor del valor medido
    soplo = c.v10 * (1 + .10 * Math.sin(tt * .9) + .05 * Math.sin(tt * 2.3 + 1)); const nudos = soplo / 1.852;
    U.w.value = lim(soplo / 24, 0, 1); giroCopas += dt * soplo / 3.6 / (2.5 * .34); G.anemometro.rotation.y = giroCopas;
    const rumbo = (180 - c.dir) * RAD; G.veleta.rotation.y = rumbo + .05 * Math.sin(tt * 1.7); G.giro.rotation.y = rumbo + .07 * Math.sin(tt * 1.1);
    let previo = 0; for (let k = 0; k < 5; k++) { const cae = Math.max(previo, (1 - lim((nudos - 3 * k) / 3)) * 1.25 + .05); G['manga_' + (k + 1)].rotation.set(0, .05 * Math.sin(tt * 4 - k * .9), cae - previo + .035 * Math.sin(tt * 5.2 - k * 1.1)); previo = cae; }
    // la máquina: plegada hasta que se abre la ventana
    const abre = suave(15.72, 16.16, h), avance = suave(0, .12, (h - 16.16) / 2.7) * lim((h - 16.16) / 2.7), x = -7.9 + 15.9 * lim(avance);
    maq.position.x = x; for (let k = 1; k < 5; k++) G['rueda_' + k].rotation.z = -x / .955;
    G.levante.position.y = 1.0 + 1.25 * (1 - suave(.62, 1, abre));
    const a1 = (1 - suave(0, .55, abre)) * 88 * RAD, a2 = (1 - suave(.22, .72, abre)) * 176 * RAD;
    G.ala_d1.rotation.y = a1; G.ala_i1.rotation.y = -a1; G.ala_d2.rotation.y = -a2; G.ala_i2.rotation.y = a2;
    maq.position.y = h > 16.16 && h < 18.88 ? .012 * Math.sin(x * 7) : 0;
    const riega = suave(16.17, 16.24, h) * (1 - suave(18.86, 18.94, h)); chorro.material.uniforms.k.value = riega; chorro.visible = riega > 0; deriva.material.uniforms.k.value = riega; deriva.visible = riega > 0; deriva.material.uniforms.x.value = x; deriva.material.uniforms.v.value = soplo * .748 / 3.6;
    U.botalon.value = h > 16.16 ? x - 3.5 : -99;
    // luces
    const prende = Math.max(oscuro, c.lluvia * .55); faros.forEach(b => { b.material.opacity = prende * .9; }); techo.forEach(b => { b.material.opacity = oscuro * .6; }); mats.faro.emissiveIntensity = .4 + 5 * prende; foco.intensity = 230 * oscuro;
    const pulso = Math.pow(Math.max(0, Math.sin(tt * 4.2)), 6) * suave(15.7, 15.8, h); giratoria.material.opacity = pulso; mats.ambar.emissiveIntensity = .3 + 5 * pulso; const p2 = Math.pow(Math.max(0, Math.sin(tt * 1.6)), 10); roja.material.opacity = p2 * .9;
    gotas.material.uniforms.k.value = c.lluvia; gotas.material.uniforms.v.value = soplo / 3.6; gotas.visible = c.lluvia > .01;
    aguja.style.left = ((h - 6) / 13 * 100).toFixed(2) + '%'; if (Math.floor(h) !== ultima && h < FIN) escribir();
  }

  // ---------- el bucle ----------
  let id = 0, antes = 0, cuadros = 0, suma = 0;
  const cuadro = ms => {
    id = 0; const dt = antes ? Math.min(.05, (ms - antes) / 1000) : .016;
    if (antes && cuadros++ > 20) { suma += ms - antes; if (cuadros === 71) { if (suma / 50 > 30 && dpr > 1) { dpr = Math.max(1, dpr - .4); r.setPixelRatio(dpr); esc.traverse(o => { if (o.userData.mata) o.castShadow = false; }); medir(); } cuadros = 0; suma = 0; } }
    antes = ms; pintar(dt); if (activo()) id = requestAnimationFrame(cuadro);
  };
  const activo = () => visible && !document.hidden && !quieto, arrancar = () => { if (activo() && !id) { antes = 0; id = requestAnimationFrame(cuadro); } };
  function pintar(dt) {
    U.t.value += dt;
    if (andando) { hora += dt * (hora > 15.7 ? .27 : .52); if (hora >= FIN) { hora = 6; } rango.value = hora; }
    xPrev = maq.position.x; poner(hora, dt);
    if (viaje < 1) { viaje = Math.min(1, viaje + dt / 1.3); const k = viaje * viaje * (3 - 2 * viaje); if (vista === 'maquina') { const d = maq.position.x - xPrev; meta.p.x += d; meta.h.x += d; } cam.position.lerpVectors(desde.p, meta.p, k); ctl.target.lerpVectors(desde.h, meta.h, k); if (viaje === 1) fijar(); }
    else if (vista === 'maquina') { const d = maq.position.x - xPrev; cam.position.x += d; ctl.target.x += d; }
    if (!tomado && viaje === 1 && !quieto) { v3.copy(cam.position).sub(ctl.target).applyAxisAngle(Y, Math.cos(U.t.value * .16) * .00042 * (dt / .016)); cam.position.copy(v3.add(ctl.target)); }
    ctl.update(); r.render(esc, cam);
  }
  const unaVez = () => { if (quieto || !id) pintar(0); };

  play.addEventListener('click', () => { andando = !andando; if (quieto && andando) { quieto = false; arrancar(); } rotulos(); });
  rango.addEventListener('input', () => { hora = +rango.value; if (andando) { andando = false; rotulos(); } unaVez(); });
  rango.addEventListener('keydown', e => { const d = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key]; if (!d) return; e.preventDefault(); e.stopPropagation(); hora = lim(Math.floor(hora) + d, 6, 18) + .5; rango.value = hora; andando = false; rotulos(); unaVez(); });
  el.querySelectorAll('.vistas button').forEach(b => b.addEventListener('click', () => { tomado = false; irA(b.dataset.v); unaVez(); }));
  lienzo.addEventListener('keydown', e => { const d = { ArrowLeft: -.12, ArrowRight: .12 }[e.key]; if (!d) return; e.preventDefault(); e.stopPropagation(); tomado = true; v3.copy(cam.position).sub(ctl.target).applyAxisAngle(Y, d); cam.position.copy(v3.add(ctl.target)); unaVez(); });
  ctl.addEventListener('change', () => { if (quieto) r.render(esc, cam); });
  document.addEventListener('visibilitychange', arrancar);
  new ResizeObserver(() => { medir(); unaVez(); }).observe(el);

  medir(); irA('todo', true); rango.value = hora; pintar(0); el.classList.add('listo'); arrancar();
  return {
    caja: el,
    idioma(l) { t = TX[l]; lang = l; rotulos(); },
    mostrar(si) { visible = si; if (si) { medir(); unaVez(); arrancar(); } else if (id) { cancelAnimationFrame(id); id = 0; } },
    ir(h, v, dt = 0) { hora = h; rango.value = h; andando = false; rotulos(); if (v) irA(v, true); pintar(dt); },          // para las pruebas y las capturas
    info: () => ({ hora, vista, dpr, x: maq.position.x, ...r.info.render })
  };
}
