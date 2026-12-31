// Los nombres son los de las formas de la malla, independientes de los presets VRM.
const pares = [
  'eyeBlink','eyeSquint','eyeWide','eyeLookIn','eyeLookOut','eyeLookUp','eyeLookDown',
  'browDown','browOuterUp','cheekSquint','noseSneer','jaw','mouth','mouthSmile',
  'mouthFrown','mouthDimple','mouthStretch','mouthPress','mouthLowerDown','mouthUpperUp'
];
export const canales = [
  ...pares.flatMap(nombre => [nombre+'Left', nombre+'Right']),
  'browInnerUp','cheekPuff','jawOpen','jawForward','mouthClose','mouthFunnel',
  'mouthPucker','mouthRollUpper','mouthRollLower','mouthShrugUpper','mouthShrugLower','tongueOut'
];
const limitar = x => Math.max(0, Math.min(1, x));

export function prepararCara(escena) {
  const enlaces = new Map(canales.map(nombre => [nombre, []]));
  // Sora también trae formas esculpidas para arquear las cejas y sonreír con los ojos.
  const extras = ['angry','concern','joy','Grin_Wide','laugh','pout','Smug_Eyes'];
  for (const nombre of extras) enlaces.set(nombre, []);
  escena.traverse(malla => {
    if (!malla.morphTargetInfluences) return;
    for (const [nombre, indice] of Object.entries(malla.morphTargetDictionary ?? {})) {
      enlaces.get(nombre)?.push([malla.morphTargetInfluences, indice]);
    }
  });
  // Conservar la ruta VRM completa si el avatar alternativo carece de canales.
  if (canales.some(nombre => !enlaces.get(nombre).length)) return null;
  return valores => {
    for (const [nombre, lista] of enlaces) {
      const peso = limitar(valores[nombre] ?? 0);
      for (const [pesos, indice] of lista) pesos[indice] = peso;
    }
  };
}

export function animarCara(emociones, estado, gesto) {
  const {happy, relaxed, angry, serious, surprised, sad} = emociones;
  const {tiempo, cierre, pensar, escuchar, libre, x, y, hablar} = estado;
  const intensidad = (...nombres) => nombres.includes(gesto?.nombre) ? gesto.peso : 0;
  const risa = intensidad('reir','Laugh');
  const pulso = risa * (.5 + .5 * Math.sin(19 * tiempo));
  const duda = Math.max(pensar, intensidad('curiosidad','Thinking','Shrug'));
  const sorpresa = Math.max(surprised, intensidad('sorpresa','Surprised'));
  const alegria = Math.max(happy, risa, gesto?.baile ? .65*gesto.peso : 0, intensidad('Happy','Clap'),
    .68*intensidad('saludar','Wave','Wave_Both_Hands','Male_HappyIdle','Bashful'));
  const guino = intensidad('guino');
  const juego = intensidad('lengua');
  // La mirada anticipa el gesto. Los labios llegan después y el énfasis se relaja.
  const edad = estado.edad ?? 1;
  const ataque = Math.exp(-((edad - .36) ** 2) / .052);
  const acento = hablar * (.5 + .5*Math.sin(5*tiempo + Math.sin(3*tiempo)));
  const lado = Math.sin(1.4*tiempo);
  const ritmo = .5 + .5*Math.sin(2.7*tiempo + .8*Math.sin(1.9*tiempo));
  const tension = angry*(.74 + .26*ritmo + .23*ataque);
  const sonrisa = alegria*(.76 + .24*ritmo + .16*ataque);
  const reposo = limitar(1 - alegria - angry - serious - sad - sorpresa - relaxed);
  const ojosLibres = 1 - Math.max(cierre, guino);
  const labios = libre*(1 - .38*ataque);
  const v = {
    angry: tension,
    concern: .93*sad + .23*duda,
    joy: ojosLibres*(.65*sonrisa + .32*pulso),
    Smug_Eyes: ojosLibres*.45*serious,
    Grin_Wide: labios*.71*sonrisa,
    laugh: libre*(.34*sonrisa + .42*pulso),
    pout: labios*(.17*sad + .26*angry),
    browInnerUp: .44*sad + .84*sorpresa + .21*escuchar + .24*acento + .1*ritmo*reposo,
    cheekPuff: libre*(.24*tension + .36*juego),
    jawOpen: libre*((.47+.27*ataque+.11*ritmo)*sorpresa + .22*tension + .12*sad + .04*ritmo*reposo),
    jawForward: libre*.37*tension,
    mouthClose: libre*.86*serious,
    mouthFunnel: libre*.52*sorpresa,
    mouthPucker: libre*(.05*sad + .27*duda),
    mouthRollUpper: libre*.58*serious,
    mouthRollLower: libre*(.36*duda + .38*serious),
    mouthShrugUpper: libre*.27*tension,
    mouthShrugLower: libre*.17*sad,
    tongueOut: libre*juego
  };
  for (const [s, signo] of [['Left',1], ['Right',-1]]) {
    const blink = Math.max(cierre, signo === 1 ? guino : 0);
    const abierto = 1-blink;
    const sesgo = signo*lado;
    const lateral = Math.max(0, sesgo)*duda*libre;
    v['eyeBlink'+s] = blink;
    v['eyeLookOut'+s] = abierto*Math.max(0, signo*x);
    v['eyeLookIn'+s] = abierto*Math.max(0, -signo*x);
    v['eyeLookUp'+s] = abierto*Math.max(0, -y);
    v['eyeLookDown'+s] = abierto*Math.max(0, y);
    v['eyeWide'+s] = abierto*(sorpresa + .24*escuchar + .36*reposo + .18*ataque);
    v['eyeSquint'+s] = abierto*((.59+.14*ritmo)*relaxed + .74*tension + .22*serious + .38*sad + .18*duda);
    v['browDown'+s] = .82*tension + .26*serious + (signo === 1 ? .38*duda : 0);
    v['browOuterUp'+s] = .85*sorpresa + .42*sonrisa + .23*escuchar + .53*tension
      + (signo === -1 ? .7*duda + .5*guino + .18*serious : 0);
    v['cheekSquint'+s] = .83*sonrisa + .24*pulso + .36*guino;
    v['noseSneer'+s] = .92*tension + .12*pulso;
    v['jaw'+s] = .13*lateral;
    v['mouth'+s] = .27*lateral;
    v['mouthSmile'+s] = labios*((.48+.11*sesgo)*sonrisa + .42*relaxed + (signo === 1 ? .74 : .23)*guino);
    v['mouthFrown'+s] = labios*(.74*sad + .78*tension + .47*serious);
    v['mouthDimple'+s] = labios*(.4*sonrisa + .36*guino);
    v['mouthStretch'+s] = libre*(.21*risa + .46*tension);
    v['mouthPress'+s] = libre*(.88*serious + .24*tension);
    v['mouthLowerDown'+s] = libre*(.22*sorpresa + .15*tension);
    v['mouthUpperUp'+s] = libre*(.65*tension + .17*pulso);
  }
  return v;
}
