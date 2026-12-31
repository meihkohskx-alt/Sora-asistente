import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {VRMLoaderPlugin} from '@pixiv/three-vrm';

globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({width:1,height:1});
const loader = new GLTFLoader();
loader.register(parser => new VRMLoaderPlugin(parser));
const modelo = await loader.parseAsync(readFileSync(new URL('../assets/Sora.vrm', import.meta.url)).buffer,'');
const selector = {dataset:{}, append(){}, querySelector(){return {};}};
globalThis.document = {
  querySelector:id => id === '#gesto' ? selector : {},
  createElement:() => ({append(){}})
};
globalThis.Option = class { constructor(text){ this.text = text; } };
globalThis.fetch = async ruta => ({
  ok:true, arrayBuffer:async () => Uint8Array.from(readFileSync(new URL(ruta, import.meta.url))).buffer
});
const {actualizarMusica, prepararGestos, cargarCatalogo, restaurarPose, aplicarGesto} = await import('./gestos.js');
prepararGestos(modelo.userData.vrm);
cargarCatalogo({samba:'samba', disco:'disco'});
function cuadro(dt=.1) {
  restaurarPose();
  return aplicarGesto(dt);
}
async function siguiente() {
  cuadro();
  await new Promise(resolve => setImmediate(resolve));
  return cuadro();
}
assert.equal(cuadro(), undefined);
actualizarMusica(true);
const primero = await siguiente();
assert.ok(primero.baile && primero.amplio);
cuadro(30);
const segundo = await siguiente();
assert.notEqual(primero.nombre, segundo.nombre);
actualizarMusica(false);
cuadro(.2);
assert.equal(cuadro(), undefined);
actualizarMusica(true);
assert.ok((await siguiente()).baile);
selector.value = 'guino';
selector.onchange();
cuadro(.2);
assert.equal(cuadro().nombre, 'guino');
cuadro(1);
assert.ok((await siguiente()).baile);
selector.value = 'detener';
selector.onchange();
cuadro(.2);
assert.equal(await siguiente(), undefined);
actualizarMusica(false);
actualizarMusica(true);
assert.ok((await siguiente()).baile);
console.log('OK · rotación, pausa, reanudación, prioridad y detención');

// Recorre todos los clips de la distribución, incluidas las posturas con traslación.
actualizarMusica(false);
cuadro(1);
const {readdirSync} = await import('node:fs');
const archivos = readdirSync(new URL('./gestos/', import.meta.url)).filter(n => n.endsWith('.vrma'));
assert.ok(archivos.length >= (archivos.includes('orbita.vrma') ? 40 : 8));
for (const archivo of archivos) {
  selector.value = archivo.slice(0,-5);
  selector.onchange();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(cuadro().nombre, archivo.slice(0,-5));
  for (let i = 0; i < 75 && cuadro(); i++) {
    for (const {node} of Object.values(modelo.userData.vrm.humanoid.normalizedHumanBones)) {
      assert.ok(node.position.toArray().every(Number.isFinite));
      assert.ok(Math.abs(node.quaternion.length()-1) < 1e-5);
    }
  }
  cuadro(300);
  assert.equal(cuadro(), undefined);
}
console.log('OK ·', archivos.length, 'animaciones VRMA');
