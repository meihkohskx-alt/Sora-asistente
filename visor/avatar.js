import { prepararCara, animarCara } from './arkit.js';
import { prepararAjustes } from './ajustes.js';
import { actualizarMusica, cargarCatalogo, prepararGestos, restaurarPose, aplicarGesto, reaccionar } from './gestos.js';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';

const estado = document.querySelector('#estado');
const ws = new WebSocket('ws://' + location.host + '/' + location.hash.slice(1));
ws.binaryType = 'arraybuffer';
ws.onclose = () => {
  actualizar({conectado:false, labios:null, musica:false});
  estado.hidden = false;
  estado.textContent = 'Se cerró la conexión con Sora.';
};

const $ = id => document.getElementById(id);
const stage = $('stage');
const enviar = (accion, texto) => ws.send(JSON.stringify({accion, texto}));
const datos = {};
$('pasoTarea').onclick = () => enviar('texto', 'Estado de la tarea');
$('pararTarea').onclick = () => enviar('texto', 'Cancela la tarea');
const configurar = prepararAjustes(enviar, () => {
  siguienteMascara = 0;
  ultimaMascara = '';
  if (window.soraPasante) console.info('sora-mask null');
});
let ultimaPose = -Infinity;
const botonAni = $('openani');
botonAni.onclick = () => enviar('openani', !['activo', 'cargando'].includes(datos.openani));
function estadoAni(estado) {
  botonAni.hidden = !estado || estado === 'deshabilitado';
  botonAni.disabled = !datos.conectado;
  botonAni.dataset.estado = estado;
  botonAni.ariaPressed = ['activo', 'cargando'].includes(estado);
  botonAni.textContent = {cargando:'Cargando…', error:'Reintentar', activo:'OpenANI ✓'}[estado] || 'OpenANI';
  botonAni.title = {
    activo:'Volver al movimiento normal',
    cargando:'Cancelar la carga de OpenANI-1',
    error:'OpenANI-1 no está disponible. Se usa el movimiento normal. Pulsa para reintentar.'
  }[estado] || 'Activar movimiento corporal OpenANI-1';
}
$('fondo').onclick = () => {
  const claro = document.body.classList.toggle('claro');
  $('fondo').ariaPressed = claro;
  siguienteMascara = 0;
  ultimaMascara = '';
  if (!claro && window.soraPasante) console.info('sora-mask null');
};
$('cerrar').onclick = () => window.close();
for (const id of ['micro', 'voz']) $(id).onclick = () => enviar(id);
// Solo se comunica si hay un borrador, nunca el texto sin enviar.
$('texto').oninput = () => enviar('escribiendo', Boolean($('texto').value.trim()));
document.querySelector('form').onsubmit = event => {
  event.preventDefault();
  const texto = $('texto').value.trim();
  if (texto && datos.conectado) {
    enviar('texto', texto);
    $('texto').value = '';
    $('texto').focus();
  }
};

// Respaldo local si la respuesta no incluye emoción.
let respuesta = 'neutral', hasta = 0;
function tono(texto) {
  const frase = texto.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  if (/\b(lo siento|lamento|que pena|por desgracia|no pude|no encontre)\b|😔/.test(frase)) return 'sad';
  if (/\b(que rabia|que injusticia|me indigna|estoy enfadada)\b|😠/.test(frase)) return 'angry';
  if (/\b(vaya|guau|wow|increible|que sorpresa|no me lo esperaba)\b|😮/.test(frase)) return 'surprised';
  if (/\b(descansa|buenas noches|con calma|tranquilo|que descanse)\b/.test(frase)) return 'relaxed';
  if (/\b(hola|claro|listo|genial|excelente|perfecto|gracias|me alegra|felicidades|con gusto)\b|😊/.test(frase)) return 'happy';
  return 'neutral';
}

// Algunos presets VRM están vacíos. Sora sí incluye estos controles faciales.
function controlesFaciales(escena) {
  const controles = [];
  escena.traverse(malla => {
    const indices = malla.morphTargetDictionary;
    if (!indices) return;
    for (const nombre of ['wide', 'joy', 'concern', 'browUp', 'squintL', 'squintR']) {
      if (indices[nombre] !== undefined) {
        controles.push([malla.morphTargetInfluences, indices[nombre], nombre]);
      }
    }
  });
  return valores => {
    for (const [pesos, indice, nombre] of controles) pesos[indice] = valores[nombre];
  };
}

function actualizar(cambio) {
  if (cambio.catalogo) return cargarCatalogo(cambio.catalogo);
  const anterior = datos.fase;
  Object.assign(datos, cambio);
  if ("musica" in cambio) actualizarMusica(cambio.musica);
  if ('config' in cambio || 'conectado' in cambio) configurar(datos.config, datos.conectado);
  if ('progreso' in cambio || 'conectado' in cambio) {
    $('tarea').hidden = !datos.conectado || !datos.progreso;
    $('tarea').querySelector('span').textContent = datos.progreso || '';
    siguienteMascara = 0;
  }
  if (cambio.rotaciones) ultimaPose = performance.now();
  if ('openani' in cambio || 'conectado' in cambio) estadoAni(datos.openani);
  if (Object.keys(cambio).length === 1 && cambio.rotaciones) return;
  document.body.dataset.fase = datos.conectado ? datos.fase : 'reposo';
  if (anterior === 'hablando' && datos.fase !== anterior) hasta = performance.now() + 1700;
  if (cambio.chat?.length) {
    const [autor, texto] = cambio.chat.at(-1);
    if (autor === 'sora') reaccionar(texto, datos.reaccion?.gesto);
    if (autor === 'sora') {
      const previa = respuesta;
      respuesta = datos.reaccion?.emocion || tono(texto);
      if (respuesta === 'neutral' && !datos.reaccion?.emocion && performance.now() < hasta) {
        respuesta = previa;
        hasta = performance.now() + 850;
      } else hasta = performance.now() + 4200;
    }
  }
  const {conectado, micro, disponible, voz, estado} = datos;
  $('texto').disabled = $('send').disabled = $('voz').disabled = !conectado;
  $('micro').disabled = !disponible || !conectado;
  $('micro').ariaPressed = disponible && micro;
  $('voz').ariaPressed = voz;
  const registro = datos.registros?.length ? '● Registro · ' + datos.registros.join(' + ') + ' · ' : '';
  const indicador = !disponible ? 'Sin micrófono' : !micro ? 'Micrófono en pausa' : '';
  document.querySelector('#signal span').textContent = !conectado ? 'Vista previa'
    : registro + (indicador && datos.fase === 'reposo' ? indicador : estado);
  if (cambio.gesto_libre?.[1]) reaccionar('', cambio.gesto_libre[1]);
  if (!cambio.chat) return;
  const chat = $('chat');
  const alFinal = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 32;
  const mensajes = cambio.chat.length ? cambio.chat :
    [['sora', conectado ? 'Puedes hablarme o escribir aquí.' : 'Abre Sora en modo 4 para conversar.']];
  chat.replaceChildren();
  for (const [autor, texto] of mensajes) {
    const fila = document.createElement('article');
    fila.className = autor;
    const nombre = document.createElement('b');
    nombre.textContent = autor === 'tu' ? 'Tú' : 'Sora';
    const cuerpo = document.createElement('p');
    cuerpo.textContent = texto;
    fila.append(nombre, cuerpo);
    chat.append(fila);
  }
  if (alFinal) chat.scrollTop = chat.scrollHeight;
}

function relajar(vrm) {
  const hueso = nombre => vrm.humanoid.getNormalizedBoneNode(nombre);
  for (const [lado, signo] of [['left', -1], ['right', 1]]) {
    hueso(lado + 'UpperArm').rotation.z = signo * 1.26;
    hueso(lado + 'LowerArm').rotation.y = signo * 0.18;
    for (const dedo of ['Index', 'Middle', 'Ring', 'Little']) {
      for (const falange of ['Proximal', 'Intermediate', 'Distal']) {
        const nodo = hueso(lado + dedo + falange);
        if (nodo) nodo.rotation.z = signo * 0.16;
      }
    }
  }
  hueso('head').rotation.z = 0.035;
  vrm.update(0);
  vrm.scene.updateMatrixWorld(true);
}

// Los valores son relativos a la pose inicial para evitar deriva entre cuadros.
function animarReposo(vrm, camara, render) {
  const nodo = nombre => vrm.humanoid.getNormalizedBoneNode(nombre);
  const cabeza = nodo('head');
  const cuello = nodo('neck') ?? cabeza;
  const torso = nodo('chest') ?? nodo('spine');
  const hombros = ['leftShoulder', 'rightShoulder'].map(nodo).filter(Boolean);
  // Los huesos normalizados de three-vrm ya usan la base de reposo canónica.
  // Guardar la pose local evita que los giros se acumulen entre fotogramas.
  const pistasAni = new Map();
  let mezclaAni = 0;
  function aplicarAni(ahora, dt) {
    const viva = datos.conectado && datos.openani === 'activo' && datos.rotaciones &&
      ahora - ultimaPose < 500;
    mezclaAni = THREE.MathUtils.damp(mezclaAni, viva ? 1 : 0, 8, dt);
    if (!viva && mezclaAni < .001) {
      pistasAni.clear();
      return;
    }
    if (viva) {
      for (const [nombre, q] of Object.entries(datos.rotaciones)) {
        const hueso = nodo(nombre);
        if (!hueso || /^(hips|jaw)|Eye$|Leg$|Foot$|Toes$/.test(nombre)) continue;
        if (!pistasAni.has(nombre)) pistasAni.set(nombre, {
          hueso, base:new THREE.Quaternion(), destino:new THREE.Quaternion()
        });
        pistasAni.get(nombre).destino.fromArray(q).normalize();
      }
    }
    for (const [nombre, {hueso, base, destino}] of pistasAni) {
      base.copy(hueso.quaternion);
      // Reservar parte del cuello para el seguimiento del puntero.
      const peso = nombre === 'neck' ? (siguiendo ? .25 : .7) : 1;
      hueso.quaternion.slerp(destino, mezclaAni * peso);
    }
  }
  const baseTorso = torso.rotation.x;
  const baseCuello = cuello.rotation.clone();
  const baseHombros = hombros.map(h => h.rotation.z);
  const foco = new THREE.Vector3();
  const cursor = new THREE.Vector2();
  const objetivo = new THREE.Vector2();
  const ojos = new THREE.Vector2();
  const giro = new THREE.Vector2();
  const {damp, clamp, smoothstep, randFloat} = THREE.MathUtils;
  let siguiendo = false;
  let tiempo = 0, anterior = 0, parpadeo = randFloat(1.2, 2.6);
  let explorar = 1, fase = 0;

  window.addEventListener('pointermove', e => {
    cursor.set(e.clientX, e.clientY);
    siguiendo = true;
  });
  function soltar() {
    siguiendo = false;
    objetivo.set(0, 0);
    explorar = tiempo + 2;
  }
  document.documentElement.addEventListener('pointerleave', soltar);
  window.addEventListener('blur', soltar);

  const vocales = ['aa', 'ih', 'ou', 'ee', 'oh'];
  const boca = vocales.map(() => 0);
  const arkit = prepararCara(vrm.scene);
  for (const id of ["guino", "lengua"]) $("gesto").querySelector("[value=" + id + "]").hidden = !arkit;
  const cara = arkit ? null : controlesFaciales(vrm.scene);
  const pesos = {serious:0, happy:0, sad:0, angry:0, surprised:0, relaxed:0};
  let ultimaExpresion = "", inicioExpresion = -10;
  let pensar = 0, escuchar = 0, hablar = 0, postX = 0, postZ = 0;

  function cuadro(ahora) {
    requestAnimationFrame(cuadro);
    const ms = ahora - anterior;
    if (document.hidden || ms < 32) return;
    anterior = ahora;
    const dt = Math.min(ms / 1000, 0.08);
    tiempo += dt;
    restaurarPose();
    for (const {hueso, base} of pistasAni.values()) hueso.quaternion.copy(base);

    // El cierre es más rápido que la apertura.
    const t = tiempo - parpadeo;
    const cierre = smoothstep(t, 0, 0.085) - smoothstep(t, 0.115, 0.255);
    if (!arkit) vrm.expressionManager?.setValue('blink', cierre);
    if (t > 0.255) parpadeo = tiempo + randFloat(2.5, 5.8);

    fase += dt * (1.48 + 0.09 * Math.sin(tiempo * 0.43));
    const aire = (1 - Math.cos(fase)) / 2;
    torso.rotation.x = baseTorso - aire * 0.022;
    hombros.forEach((h, i) => {
      h.rotation.z = baseHombros[i] + (i ? -1 : 1) * aire * 0.024;
    });

    if (siguiendo) {
      const rect = stage.getBoundingClientRect();
      cabeza.getWorldPosition(foco).project(camara);
      const x = rect.left + rect.width * (1 + foco.x) / 2;
      const y = rect.top + rect.height * (1 - foco.y) / 2;
      objetivo.set(clamp((cursor.x - x) / (rect.width * 0.5), -1, 1),
                   clamp((cursor.y - y) / (rect.height * 0.6), -1, 1));
    } else if (tiempo >= explorar) {
      if (objetivo.lengthSq()) objetivo.set(0, 0);
      else objetivo.set(randFloat(-0.28, 0.28), randFloat(-0.14, 0.16));
      explorar = tiempo + (objetivo.lengthSq() ? randFloat(0.5, 1.3) : randFloat(2, 5));
    }
    for (const eje of ['x', 'y']) {
      ojos[eje] = damp(ojos[eje], objetivo[eje], 15, dt);
      giro[eje] = damp(giro[eje], objetivo[eje], 4, dt);
    }
    cuello.rotation.y = baseCuello.y + giro.x * 0.13;
    cuello.rotation.x = baseCuello.x + giro.y * 0.085 + aire * 0.012;
    if (!arkit && vrm.lookAt) {
      // Sora.vrm convierte 90 grados de entrada en 10 grados oculares.
      vrm.lookAt.yaw = ojos.x * 59;
      vrm.lookAt.pitch = ojos.y * 39;
    }
    vocales.forEach((nombre, i) => {
      const meta = datos.labios?.[i] ?? 0;
      boca[i] = damp(boca[i], meta, 32, dt);
      if (boca[i] < 0.001) boca[i] = 0;
      vrm.expressionManager?.setValue(nombre, boca[i]);
    });
    const faseActual = datos.fase;
    pensar = damp(pensar, faseActual === 'pensando' ? 1 : 0, 5, dt);
    escuchar = damp(escuchar, faseActual === 'escuchando' ? 1 : 0, 5, dt);
    hablar = damp(hablar, faseActual === 'hablando' ? 1 : 0, 7, dt);
    const manual = $('emocion').value;
    // En reposo se ve el ánimo de Sora, más suave que una reacción.
    const reaccionando = ahora < hasta || faseActual === 'hablando';
    const activa = manual === 'auto' ? (reaccionando ? respuesta : datos.animo ?? 'neutral') : manual;
    const intensidad = manual === 'auto' && !reaccionando ? 0.72 : 1;
    if (activa !== ultimaExpresion) {
      inicioExpresion = tiempo;
      ultimaExpresion = activa;
      if (ws.readyState === WebSocket.OPEN) ws.send("Expresión activa • " + activa);
    }
    for (const nombre of Object.keys(pesos)) {
      pesos[nombre] = damp(pesos[nombre], activa === nombre ? intensidad : 0, 9, dt);
    }
    const {serious, happy, sad, surprised, angry, relaxed} = pesos;
    const edad = tiempo - inicioExpresion;
    const impulso = Math.exp(-((edad - .36) ** 2) / .07);
    cuello.rotation.z = baseCuello.z + .055*escuchar - .105*pensar
      + (.105 + .032*Math.sin(tiempo*2.7))*happy - .105*sad + .08*relaxed - .04*angry;
    cuello.rotation.x += (.11 + .06*impulso)*angry - .08*happy - (.12 + .08*impulso)*surprised
      + .09*sad + .02*Math.sin(2.7*tiempo)*(happy + angry + relaxed);
    cuello.rotation.x += 0.04 * escuchar - 0.055 * pensar + 0.055 * sad + 0.065 * serious
      + 0.018 * hablar * Math.sin(tiempo * 5);
    if (!arkit && vrm.lookAt && !siguiendo) {
      vrm.lookAt.yaw += 21 * pensar;
      vrm.lookAt.pitch -= 22 * pensar;
    }
    // Postura según el carácter: mentón alto y cabeza ladeada, mirada baja o frente firme.
    const [bajar, ladear] = {altiva:[-0.07, 0.09], timida:[0.14, -0.08], firme:[0.05, 0]}[datos.postura] ?? [0, 0];
    postX = damp(postX, bajar, 3, dt);
    postZ = damp(postZ, ladear, 3, dt);
    cuello.rotation.x += postX;
    cuello.rotation.z += postZ;
    // Las vocales tienen prioridad sobre la sonrisa y la comisura triste.
    const libre = Math.max(0, 1 - boca.reduce((a, b) => a + b, 0));
    if (!arkit) {
      vrm.expressionManager?.setValue('happy', (0.70 * happy + 0.21 * relaxed) * libre);
      vrm.expressionManager?.setValue('sad', (0.62 * sad + 0.24 * serious) * libre);
      vrm.expressionManager?.setValue('angry', 0.64 * angry + 0.49 * serious);
      const entornar = (0.27 * relaxed + 0.22 * serious) * (1 - cierre);
      cara({
        wide: (0.59 * surprised + 0.08 * escuchar) * (1 - cierre),
        joy: 0.31 * happy * (1 - cierre),
        concern: 0.45 * sad + 0.10 * pensar,
        browUp: 0.62 * surprised + 0.12 * escuchar,
        squintL: entornar, squintR: entornar,
      });
    }
    aplicarAni(ahora, dt);
    const gesto = aplicarGesto(dt);
    vrm.update(dt);
    if (arkit) {
      const desvio = siguiendo ? 0 : pensar;
      arkit(animarCara(pesos, {
        tiempo, edad, cierre, pensar, escuchar, hablar, libre,
        x: .78*ojos.x + .29*desvio, y: .72*ojos.y - .36*desvio
      }, manual === 'auto' || ['guino','lengua'].includes(gesto?.nombre) ? gesto : null));
    }
    render(gesto, dt);
  }
  requestAnimationFrame(cuadro);
}

// QWindow recibe la silueta y los controles en coordenadas lógicas.
// Muestrear inmediatamente tras renderizar evita conservar el framebuffer.
const mini = document.createElement('canvas');
const mapa = mini.getContext('2d', {willReadFrequently:true});
let siguienteMascara = 0, ultimaMascara = '';
function publicarMascara(canvas) {
  if ($('preferencias').open || !window.soraPasante || !document.body.classList.contains('claro') ||
      document.hidden || performance.now() < siguienteMascara) return;
  siguienteMascara = performance.now() + 250;
  const rects = [];
  for (const n of document.querySelectorAll('header,form,#chat,#signal,#tarea,#zoom,#estado,select')) {
    const {x,y,width,height} = n.getBoundingClientRect();
    if (width && height) rects.push([x,y,width,height]);
  }
  const {x,y,width,height} = canvas.getBoundingClientRect();
  const w = Math.ceil(width / 5), h = Math.ceil(height / 5);
  if (!w || !h) return;
  if (mini.width !== w || mini.height !== h) {
    mini.width = w;
    mini.height = h;
  }
  mapa.clearRect(0,0,w,h);
  mapa.drawImage(canvas,0,0,w,h);
  const rgba = mapa.getImageData(0,0,w,h).data;
  for (let j = 0; j < h; j++) {
    let inicio = -1;
    for (let i = 0; i <= w; i++) {
      if (i < w && rgba[4*(j*w+i)+3] > 10) {
        if (inicio < 0) inicio = i;
      } else if (inicio >= 0) {
        rects.push([x+inicio*width/w-2, y+j*height/h-2, (i-inicio)*width/w+4, height/h+4]);
        inicio = -1;
      }
    }
  }
  const valor = JSON.stringify([innerWidth, innerHeight, rects]);
  if (ultimaMascara !== valor) console.info('sora-mask ' + valor);
  ultimaMascara = valor;
}

async function mostrar(binario) {
  const loader = new GLTFLoader();
  loader.register(parser => new VRMLoaderPlugin(parser));
  const gltf = await loader.parseAsync(binario, '');
  const vrm = gltf.userData.vrm;
  if (!vrm) throw new Error('El archivo no contiene un avatar VRM.');
  VRMUtils.combineSkeletons(vrm.scene);
  // Las manos pueden salir de los límites calculados en la pose de carga.
  vrm.scene.traverse(obj => { if (obj.isSkinnedMesh) obj.frustumCulled = false; });
  VRMUtils.rotateVRM0(vrm);
  relajar(vrm);

  const escena = new THREE.Scene();
  const luz = new THREE.DirectionalLight(0xfff2e6, 1.6);
  luz.position.set(2, 3, 4);
  escena.add(vrm.scene, luz, new THREE.HemisphereLight(0xfffaff, 0xdacaff, 1.7));
  const renderer = new THREE.WebGLRenderer({alpha:true, antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  stage.append(renderer.domElement);

  const caja = new THREE.Box3().setFromObject(vrm.scene, true);
  const centro = caja.getCenter(new THREE.Vector3());
  const tam = caja.getSize(new THREE.Vector3());
  const camara = new THREE.OrthographicCamera();
  camara.position.copy(centro);
  camara.position.z += tam.z + 3;
  camara.lookAt(centro);

  let completo = false, panoramica = 0, omitirAutomatico = false;
  const cadera = vrm.humanoid.getNormalizedBoneNode('hips');
  const origen = cadera.position.clone();
  $('zoom').onclick = () => {
    completo = !(completo || panoramica > .5);
    omitirAutomatico = true;
    panoramica = 0;
    dibujar();
  };
  function encuadrar() {
    const aspecto = stage.clientWidth / stage.clientHeight;
    const retrato = tam.y * Math.max(.157, .146 / aspecto);
    const entero = Math.max(tam.y, tam.x / aspecto) * .54;
    const mezcla = completo ? 1 : panoramica;
    const h = THREE.MathUtils.lerp(retrato, entero, mezcla);
    camara.position.y = THREE.MathUtils.lerp(caja.max.y - retrato*.90, centro.y, mezcla)
      + Math.max(0, cadera.position.y - origen.y) * mezcla;
    camara.position.x = centro.x + .65*(cadera.position.x - origen.x)*mezcla;
    Object.assign(camara, {left:-h*aspecto, right:h*aspecto, top:h, bottom:-h});
    camara.updateProjectionMatrix();
  }
  function dibujar() {
    const ancho = stage.clientWidth, alto = stage.clientHeight;
    encuadrar();
    renderer.setSize(ancho, alto);
    renderer.render(escena, camara);
  }
  addEventListener('resize', dibujar);
  dibujar();
  prepararGestos(vrm);
  new MutationObserver(() => {
    const gesto = $('gesto').dataset.activo;
    if (gesto && ws.readyState === WebSocket.OPEN) ws.send("Gesto activo • " + gesto);
  }).observe($('gesto'), {attributes:true, attributeFilter:['data-activo']});
  const ultimo = datos.chat?.at(-1);
  if (ultimo?.[0] === 'sora') reaccionar(ultimo[1], datos.reaccion?.gesto);
  animarReposo(vrm, camara, (gesto, dt) => {
    if (!gesto?.amplio) omitirAutomatico = false;
    const meta = gesto?.amplio && !omitirAutomatico ? 1 : 0;
    panoramica = THREE.MathUtils.damp(panoramica, meta, 12, dt);
    if (Math.abs(meta - panoramica) < .001) panoramica = meta;
    encuadrar();
    renderer.render(escena, camara);
    try {
      publicarMascara(renderer.domElement);
    } catch {
      window.soraPasante = false;
      console.info('sora-mask null');
    }
  });
  estado.hidden = true;
  ws.send('Pose lista');
}
ws.onmessage = e => typeof e.data === 'string'
  ? actualizar(JSON.parse(e.data)) : mostrar(e.data).catch(error => {
  estado.textContent = 'Error del visor: ' + error.message;
  ws.send(estado.textContent);
  console.error(error);
});
