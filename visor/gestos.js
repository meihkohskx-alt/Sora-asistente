import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMAnimationLoaderPlugin, createVRMAnimationHumanoidTracks }
  from './node_modules/@pixiv/three-vrm-animation/lib/three-vrm-animation.module.js';

const selector = document.querySelector('#gesto');
const archivo = document.querySelector('#archivo');
const aviso = document.querySelector('#avisoGesto');
let vrm, actual, pendiente, solicitud = 0, temporizador;
let automaticos = true;
const cache = new Map();

// La clave de transporte nunca depende del alfabeto ni de la ruta del archivo.
const grupos = {
  'Reacciones': {
    Bashful:'Timidez', Clap:'Aplaudir', Facepalm:'Mano en la cara', Happy:'Alegría',
    Laugh:'Carcajada', Shrug:'Encoger los hombros', Surprised:'Asombro', Thinking:'Pensar',
    Nod_Yes:'Asentir', Shake_No:'Negar', Bow:'Reverencia', Salute:'Saludo militar',
    Wave:'Saludo con una mano', Wave_Both_Hands:'Saludo con ambas manos'
  },
  'Posturas y movimiento': {
    Arms_Crossed_Idle:'Brazos cruzados', Catwalk_Idle:'Pose de pasarela',
    Weight_Shift_Idle:'Cambiar el peso', Male_Idle:'En reposo', Male_HappyIdle:'Reposo alegre',
    'sitting-idle':'Sentada', 'sit-down':'Sentarse', Standard_Walk:'Caminar',
    backflip:'Salto mortal', 'run-and-flip':'Correr y saltar'
  },
  'Bailes': {
    brisa:'Brisa', orbita:'Órbita', samba:'Samba', 'hip-hop':'Hip-hop', disco:'Disco', uprock:'Uprock',
    breakdance:'Breakdance', 'wave-dance':'Wave dance',
    'Bling-Bang-Bang-Born':'Bling-Bang-Bang-Born', 'デビルじゃないもん':'Devil Janai Mon · デビルじゃないもん'
  },
  'Otros archivos': {}
};
const referencias = new Map();
const bailes = [];
let musica = false, baileActivo = true, suspendido = false;
let cargando = null, ultimoBaile = null;

function pararBaile() {
  if (cargando === 'baile') {
    solicitud++;
    cargando = null;
  }
  if (pendiente?.baile) pendiente = null;
  if (actual?.baile) actual.duracion = Math.min(actual.duracion, actual.tiempo + .18);
}

export function actualizarMusica(sonando) {
  musica = sonando;
  if (!musica) {
    suspendido = false;
    pararBaile();
  }
}

function iniciarBaile() {
  if (!vrm || !musica || !automaticos || !baileActivo || suspendido ||
      actual || pendiente || cargando || !bailes.length) return;
  const opciones = bailes.length > 1 ? bailes.filter(id => id !== ultimoBaile) : bailes;
  ultimoBaile = opciones[Math.floor(Math.random()*opciones.length)];
  reproducir(ultimoBaile, null, false, true);
}

export function cargarCatalogo(catalogo) {
  const secciones = new Map();
  for (const [id, titulo] of Object.entries(catalogo)) {
    const nombre = titulo.replace(/-adapted$/i, '');
    const grupo = Object.keys(grupos).find(g => Object.hasOwn(grupos[g], nombre)) ?? 'Otros archivos';
    if (!secciones.has(grupo)) secciones.set(grupo, []);
    const etiqueta = grupo === 'Otros archivos' ? titulo : grupos[grupo][nombre];
    const opcion = new Option(etiqueta, id);
    opcion.title = titulo + '.vrma';
    secciones.get(grupo).push(opcion);
    const amplio = grupo === 'Bailes' || ['Standard_Walk','backflip','run-and-flip','sit-down','sitting-idle'].includes(nombre);
    referencias.set(id, {nombre, amplio});
    if (grupo === 'Bailes') bailes.push(id);
  }
  for (const grupo of Object.keys(grupos)) {
    const opciones = secciones.get(grupo);
    if (!opciones) continue;
    const bloque = document.createElement('optgroup');
    bloque.label = grupo;
    bloque.append(...opciones.sort((a,b) => a.text.localeCompare(b.text, 'es')));
    selector.append(bloque);
  }
}

async function leer(bytes) {
  // Las animaciones son locales y autocontenidas.
  const gestor = new THREE.LoadingManager();
  gestor.setURLModifier(url => {
    if (!/^(blob:|data:)/.test(url)) throw Error('Recurso externo');
    return url;
  });
  const loader = new GLTFLoader(gestor);
  loader.register(parser => new VRMAnimationLoaderPlugin(parser));
  const gltf = await loader.parseAsync(bytes, '');
  const clip = gltf.userData.vrmAnimations?.[0];
  if (!clip || !Number.isFinite(clip.duration) || clip.duration <= 0) throw Error('Duración inválida');
  const {rotation, translation} = createVRMAnimationHumanoidTracks(clip, vrm.humanoid, vrm.meta.metaVersion);
  const pistas = [];
  for (const [nombre, pista] of rotation) {
    if (['leftEye', 'rightEye', 'jaw'].includes(nombre)) continue;
    if (!pista.validate() || !pista.values.every(Number.isFinite)) throw Error('Rotación inválida');
    const hueso = vrm.humanoid.getNormalizedBoneNode(nombre);
    pistas.push({hueso, curva:pista.createInterpolant(), base:new THREE.Quaternion()});
  }
  if (!pistas.length) throw Error('Faltan rotaciones corporales');
  const traslacion = translation.get('hips');
  let cadera = null;
  if (traslacion?.validate() && traslacion.values.every(Number.isFinite)) {
    const hueso = vrm.humanoid.getNormalizedBoneNode('hips');
    cadera = {hueso, curva:traslacion.createInterpolant(), base:new THREE.Vector3()};
  }
  return {pistas, cadera, duracion:clip.duration};
}

async function reproducir(nombre, fichero, manual = false, baile = false) {
  cargando = baile ? "baile" : manual ? "manual" : "gesto";
  const id = ++solicitud;
  aviso.hidden = true;
  try {
    let clip = cache.get(nombre);
    if (fichero) {
      clip = await leer(await fichero.arrayBuffer());
    } else if (!clip) {
      const res = await fetch('./gestos/' + nombre + '.vrma');
      if (!res.ok) throw Error('Falta el gesto');
      clip = await leer(await res.arrayBuffer());
      cache.set(nombre, clip);
    }
    if (id !== solicitud) return;
    if (fichero) {
      cache.set('local', clip);
      const opcion = selector.querySelector('[value=local]');
      opcion.hidden = false;
      opcion.textContent = 'Repetir ' + fichero.name;
    }
    detener();
    pendiente = {...clip, nombre, manual, baile, tiempo:0};
  } catch (error) {
    if (id !== solicitud) return;
    if (baile) {
      bailes.splice(bailes.indexOf(nombre), 1);
      console.warn('Baile no disponible', error);
      return;
    }
    console.warn('VRMA', error);
    aviso.textContent = 'No se pudo leer el gesto. Usa un .vrma con rotaciones corporales.';
    aviso.hidden = false;
    clearTimeout(temporizador);
    temporizador = setTimeout(() => aviso.hidden = true, 4600);
  } finally {
    if (id === solicitud) cargando = null;
  }
}

function detener() {
  pendiente = null;
  if (actual) actual.duracion = Math.min(actual.duracion, actual.tiempo + 0.18);
}

export function prepararGestos(modelo) {
  vrm = modelo;
  selector.disabled = false;
  selector.onchange = () => {
    const valor = selector.value;
    selector.value = '';
    if (valor === 'guino' || valor === 'lengua') {
      solicitud++;
      cargando = null;
      detener();
      pendiente = {nombre:valor, manual:true, tiempo:0, pistas:[], duracion:valor === 'guino' ? .56 : .95};
    } else if (valor === 'abrir') archivo.click();
    else if (valor === 'baile') {
      baileActivo = !baileActivo;
      suspendido = false;
      if (!baileActivo) pararBaile();
      selector.querySelector('[value=baile]').textContent =
        baileActivo ? 'Desactivar baile con música' : 'Activar baile con música';
    } else if (valor === 'detener') {
      suspendido = musica;
      solicitud++;
      cargando = null;
      detener();
    } else if (valor === 'auto') {
      automaticos = !automaticos;
      if (!automaticos) pararBaile();
      selector.querySelector('[value=auto]').textContent =
        automaticos ? 'Desactivar automáticos' : 'Activar automáticos';
    } else if (valor) reproducir(valor, null, true);
  };
  archivo.onchange = () => {
    const fichero = archivo.files[0];
    if (fichero) reproducir('local', fichero, true);
    archivo.value = '';
  };
}

export function reaccionar(texto, gesto) {
  if (!automaticos || !vrm || pendiente || cargando === "manual" || actual?.manual) return;
  if (gesto === "ninguno") return;
  if (gesto) return reproducir(gesto);
  const inicio = texto.toLowerCase().replace(/^[^a-záéíóú]+/u, '');
  if (/^(hola|buenos días|buenas tardes|hasta luego|a sus órdenes)\b/.test(inicio)) reproducir('saludar');
  else if (/^(claro|sí|listo|perfecto|de acuerdo)(?=$|[\s.,!?:;])/.test(inicio)) reproducir('asentir');
  else if (/^(no puedo|no pude|no encontré)\b/.test(inicio)) reproducir('negar');
  else if (/^(gracias|muchas gracias|que descanse)\b/.test(inicio)) reproducir('reverencia');
}

// Restaurar antes de calcular la respiración y mezclar después, sin acumular giros.
export function restaurarPose() {
  if (!actual) return;
  for (const {hueso, base} of actual.pistas) hueso.quaternion.copy(base);
  if (actual.cadera) actual.cadera.hueso.position.copy(actual.cadera.base);
  if (actual.tiempo >= actual.duracion) {
    actual = null;
    delete selector.dataset.activo;
  }
}

const destino = new THREE.Quaternion();
const posicion = new THREE.Vector3();
export function aplicarGesto(dt) {
  iniciarBaile();
  if (!actual && pendiente) {
    actual = pendiente;
    pendiente = null;
    selector.dataset.activo = actual.nombre;
  }
  if (!actual) return;
  actual.tiempo += dt;
  const {pistas, tiempo, duracion} = actual;
  const peso = THREE.MathUtils.smoothstep(Math.min(tiempo, duracion - tiempo), 0, Math.min(.18, duracion/3));
  for (const {hueso, curva, base} of pistas) {
    base.copy(hueso.quaternion);
    destino.fromArray(curva.evaluate(tiempo)).normalize();
    hueso.quaternion.slerp(destino, peso);
  }
  if (actual.cadera) {
    const {hueso, curva, base} = actual.cadera;
    base.copy(hueso.position);
    posicion.fromArray(curva.evaluate(tiempo));
    // Mantener el movimiento vertical de saltos y asientos dentro del escenario.
    const radio = Math.abs(base.y) * .45;
    posicion.x = THREE.MathUtils.clamp(posicion.x, base.x-radio, base.x+radio);
    posicion.z = THREE.MathUtils.clamp(posicion.z, base.z-radio, base.z+radio);
    hueso.position.lerp(posicion, peso);
  }
  return {nombre:actual.nombre, ...referencias.get(actual.nombre), baile:actual.baile, peso};
}
