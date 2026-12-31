import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {VRMLoaderPlugin} from '@pixiv/three-vrm';
import {prepararCara,animarCara,canales} from './arkit.js';
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const loader=new GLTFLoader();
loader.register(parser=>new VRMLoaderPlugin(parser));
const modelo=await loader.parseAsync(readFileSync(new URL('../assets/Sora.vrm', import.meta.url)).buffer,'');
const vrm=modelo.userData.vrm;
const cara=prepararCara(vrm.scene);
assert.ok(cara);
assert.equal(new Set(canales).size,52);
const emociones={happy:1,relaxed:0,angry:0,serious:0,surprised:0,sad:0};
const estado={tiempo:1,cierre:0,pensar:0,escuchar:0,libre:1,x:.3,y:0,hablar:0};
const gesto={nombre:'guino',peso:1};
const v=animarCara(emociones,estado,gesto);
assert.ok(canales.every(k => Number.isFinite(v[k])));
assert.equal(v.eyeBlinkLeft,1);
assert.equal(v.eyeBlinkRight,0);
assert.ok(v.mouthSmileLeft>0);
vrm.update(.03);
cara(v);
const voz=animarCara(emociones,{...estado,libre:0},{nombre:'lengua',peso:1});
for(const k of canales) if (/^(mouth|jaw|tongue)/.test(k)) assert.equal(voz[k],0);
cara(voz);
vrm.scene.traverse(m=>{
 for(const [k,i] of Object.entries(m.morphTargetDictionary??{})){
  if(canales.includes(k)) assert.equal(m.morphTargetInfluences[i],voz[k]);
 }
});

const neutra = {...emociones, happy:0};
const seria = animarCara({...neutra, serious:1}, estado);
const enojada = animarCara({...neutra, angry:1}, estado);
assert.ok(enojada.browDownLeft > seria.browDownLeft + .3);
assert.ok(enojada.noseSneerRight > .6 && seria.noseSneerRight === 0);
assert.ok(seria.mouthPressLeft > .8 && enojada.mouthPressLeft < .3);
assert.ok(animarCara(emociones, estado).Grin_Wide > .5);
for (const nombre of Object.keys(emociones)) {
  const emocion = {...neutra, [nombre]:1};
  const hablando = animarCara(emocion, {...estado, libre:0});
  for (const k of ['Grin_Wide','laugh','pout','mouthSmileLeft','jawOpen']) {
    assert.equal(hablando[k], 0);
  }
  const cerrados = animarCara(emocion, {...estado, cierre:1});
  assert.equal(cerrados.joy + cerrados.Smug_Eyes + cerrados.eyeWideLeft + cerrados.eyeSquintRight, 0);
}
console.log('OK · canales, expresiones, parpadeo y vocales');
