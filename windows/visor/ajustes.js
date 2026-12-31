const $ = id => document.getElementById(id);
const normal = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

export function prepararAjustes(enviar, mascara) {
  const panel = $('preferencias'), buscar = $('buscarConfig'), guardar = $('guardarConfig');
  let config, valores, grupo, esperando = false, conectado = false;
  const aviso = texto => { $('avisoConfig').textContent = texto; };
  const cambios = () => Object.fromEntries(Object.entries(valores).filter(([k,v]) => v !== config.valores[k]));

  function revisar() {
    const error = Object.entries(valores).find(([k,v]) => {
      const limites = config.campos[k].limites;
      if (limites) return !Number.isInteger(Number(v)) || !v || +v < limites[0] || +v > limites[1];
      if (k === 'DISCORD_ADMIN_ID') return !!v.trim() && !/^[1-9][0-9]{16,19}$/.test(v.trim());
      if (k === 'CORREO_PERMITIDOS') return v.length > 4096 || v.split(/[,;\n]/).some(x => {
        const correo = x.trim();
        return correo && (correo.length > 254 || correo.includes('..') ||
          !/^[a-z0-9_+%-][a-z0-9._+%-]{0,63}(?<!\.)@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/i.test(correo));
      });
      if (k === 'SILENCIO') return !/^(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d$/.test(v);
      return false;
    });
    const editado = Object.keys(cambios()).length > 0;
    guardar.disabled = esperando || !conectado || !!error || !editado;
    if (!conectado) aviso('Se perdió la conexión con Sora.');
    else if (error) aviso('Revisa «' + config.campos[error[0]].titulo + '».');
    else if (valores.CORREO_AUTOMATICO === '1' && (!valores.CORREO_PERMITIDOS.replace(/[,;\s]/g, '') || valores.CORREO !== '1'))
      aviso('Respuestas en pausa. Activa Correo y añade al menos una dirección.');
    else if (editado) aviso('Cambios sin guardar');
    else aviso(config.aviso || (config.pendiente ? 'Reinicia Sora para aplicar los cambios pendientes.' : ''));
  }

  function dibujar() {
    const filtro = normal(buscar.value.trim());
    const lista = $('campos');
    lista.replaceChildren();
    for (const boton of $('grupos').children) boton.ariaPressed = !filtro && boton.textContent === grupo;
    if (grupo === 'Módulos' && !filtro) {
      const explicacion = document.createElement('p');
      explicacion.textContent = 'Siempre activos · Protegen el funcionamiento básico de Sora.';
      lista.append(explicacion);
    }
    for (const [nombre,detalle] of Object.entries(config.esenciales || {})) {
      if (filtro ? !normal(nombre+' '+detalle).includes(filtro) : grupo !== 'Módulos') continue;
      const fila = document.createElement('div'), nota = document.createElement('small');
      fila.className = 'esencial';
      fila.textContent = nombre + ' · Siempre activo';
      nota.textContent = detalle;
      fila.append(nota);
      lista.append(fila);
    }
    if (grupo === 'Módulos' && !filtro) {
      const ayuda = document.createElement('p'), desmarcar = document.createElement('button');
      ayuda.textContent = 'Opcionales · Se aplican a nuevas órdenes. No borran datos ni revocan permisos. Las demás herramientas conservan sus ajustes.';
      desmarcar.textContent = 'Desmarcar opcionales';
      desmarcar.onclick = () => {
        for (const [k,c] of Object.entries(config.campos)) if (c.grupo === 'Módulos') valores[k] = '0';
        dibujar();
        revisar();
      };
      lista.append(ayuda,desmarcar);
    }
    const accesos = [
      ['Inteligencia artificial', 'Claves API · Groq, Gemini, OpenRouter, Mistral, OpenAI y DeepSeek'],
      ['ChatGPT', 'Iniciar sesión en el navegador, verificar o cerrar sesión'],
      ['Conexiones', 'KDE Connect, teléfono, OBS, Blender, Krita, Ollama, Kasa, Tuya, ntfy, Apprise, GitHub, Steam, clima, NASA y Discord'],
      ['Descargas', 'Componentes opcionales, modelos y programas del sistema'],
      ['Google', 'Gmail, Calendario y Drive · importar JSON'],
      ['Telegram', 'Vincular o desactivar el bot'],
      ['YouTube', 'Navegador y archivo de cookies'],
      ['Bot de Discord', 'Token e ID del canal'],
      ['Personalidad', 'Trato, humor y nivel de detalle'],
      ['Inicio', 'Modo de inicio y micrófono'],
      ['Diagnóstico', 'Requisitos y preferencias portátiles']
    ];
    for (const [destino, detalle] of accesos) {
      if (filtro ? !normal('cuentas ' + destino + ' ' + detalle).includes(filtro) : grupo !== 'Cuentas') continue;
      const fila = document.createElement('button');
      fila.className = 'abrirCuenta';
      const titulo = document.createElement('span'), ayuda = document.createElement('small');
      titulo.textContent = destino;
      ayuda.textContent = detalle;
      titulo.append(ayuda);
      fila.append(titulo, '↗');
      fila.onclick = () => {
        if (esperando || !conectado) return;
        if (Object.keys(cambios()).length) return aviso('Guarda o cancela los cambios antes de abrir las cuentas.');
        enviar('cuentas', destino);
        panel.close();
      };
      lista.append(fila);
    }
    for (const [k,c] of Object.entries(config.campos)) {
      if (filtro ? !normal([c.grupo,c.titulo,c.nota,k].join(' ')).includes(filtro) : grupo !== c.grupo) continue;
      const fila = document.createElement('label');
      const nombre = document.createElement('span');
      nombre.textContent = c.titulo;
      const nota = [c.nota,c.limites?.join(' – '),c.reiniciar && 'Al reiniciar Sora'].filter(Boolean).join(' · ');
      if (nota) {
        const ayuda = document.createElement('small');
        ayuda.textContent = nota;
        nombre.append(ayuda);
      }
      const cuentas = k === 'CORREO_PERMITIDOS';
      const control = document.createElement(cuentas ? 'textarea' : c.opciones ? 'select' : 'input');
      control.id = 'pref-' + k;
      if (cuentas) {
        fila.classList.add('cuentas');
        control.placeholder = 'persona@ejemplo.com\notra@ejemplo.com';
        control.rows = 4;
        control.spellcheck = false;
        control.autocomplete = 'off';
      } else if (c.opciones) {
        for (const [valor,etiqueta] of Object.entries(c.opciones)) control.add(new Option(etiqueta,valor));
      } else if (c.limites) {
        control.type = 'number';
        [control.min, control.max] = c.limites;
      } else if (k === 'DISCORD_ADMIN_ID') {
        control.type = 'text';
        control.inputMode = 'numeric';
        control.autocomplete = 'off';
        control.placeholder = 'ID de usuario';
        control.style.width = '195px';
      } else if (k === 'SILENCIO') {
        control.type = 'text';
        control.maxLength = 11;
      } else {
        control.type = 'checkbox';
        control.checked = valores[k] === '1';
      }
      control.value = valores[k];
      control.oninput = () => {
        valores[k] = control.type === 'checkbox' ? String(Number(control.checked)) : control.value;
        revisar();
      };
      fila.append(nombre,control);
      lista.append(fila);
    }
    if (!lista.children.length) lista.textContent = 'No hay ajustes que coincidan.';
    lista.scrollTop = 0;
  }

  $('ajustes').onclick = () => {
    valores = {...config.valores};
    buscar.value = '';
    $('grupos').replaceChildren();
    const grupos = new Set(Object.values(config.campos).map(c => c.grupo));
    grupo = [...grupos][0];
    grupos.add("Cuentas");
    for (const seccion of grupos) {
      const boton = document.createElement('button');
      boton.textContent = seccion;
      boton.onclick = () => { grupo = seccion; buscar.value = ''; dibujar(); };
      $('grupos').append(boton);
    }
    dibujar();
    revisar();
    panel.showModal();
    enviar('panel_ajustes', true);
    mascara();
  };
  buscar.oninput = dibujar;
  $('salirConfig').onclick = $('cancelarConfig').onclick = () => panel.close();
  panel.onclose = () => {
    mascara();
    if (conectado) enviar('panel_ajustes', false);
  };
  $('restaurar').onclick = () => {
    valores = {...config.base};
    dibujar();
    revisar();
    aviso('Valores de inicio preparados. Guarda para aplicarlos.');
  };
  guardar.onclick = () => {
    esperando = guardar.disabled = true;
    $('campos').inert = $('restaurar').disabled = true;
    aviso('Guardando…');
    enviar('ajustes', cambios());
  };
  return (datos, disponible) => {
    conectado = disponible;
    $('ajustes').disabled = !conectado || !datos;
    if (!datos) return;
    config = datos;
    const enviado = esperando;
    esperando = $('campos').inert = $('restaurar').disabled = false;
    if (!panel.open) return;
    if (enviado && !config.aviso) valores = {...datos.valores};
    revisar();
    if (enviado && conectado) aviso(config.aviso || (config.pendiente ?
      'Guardado. Reinicia Sora para aplicar los cambios pendientes.' : 'Ajustes guardados.'));
  };
}
