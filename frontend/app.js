/* Frontend de CompuGuia.
 *
 * JavaScript plano, sin framework ni dependencias. Solo hace tres cosas:
 * enviar el mensaje a la API, pintar lo que conteste y guardar el
 * identificador de la sesion. Ninguna decision de conversacion se toma aqui:
 * el frontend no sabe que son las intenciones ni las reglas (regla 6 del
 * proyecto: frontend y backend separados, comunicados solo por HTTP).
 */

"use strict";

const API = "http://127.0.0.1:8000";

// Un identificador por pestana. La API lo usa para saber que conversacion es
// cual; no contiene ningun dato personal, es un numero aleatorio.
const sesionId = crearIdentificador();

const mensajes = document.getElementById("mensajes");
const formulario = document.getElementById("formulario");
const campo = document.getElementById("mensaje");
const botonEnviar = document.getElementById("enviar");
const botonReiniciar = document.getElementById("reiniciar");
const casillaDebug = document.getElementById("casilla-debug");
const sugerencias = document.getElementById("sugerencias");
const indicador = document.getElementById("indicador");
const estadoTexto = document.getElementById("estado-texto");

function crearIdentificador() {
  // crypto.randomUUID no existe en navegadores viejos ni fuera de HTTPS en
  // algunos casos; el respaldo es suficiente para distinguir pestanas.
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }
  return "sesion-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
}

/* ---------------------------------------------------------------- pintado */

function agregarTurno(clase, texto) {
  const turno = document.createElement("div");
  turno.className = "turno " + clase;

  if (clase === "sistema") {
    turno.textContent = texto;
  } else {
    const burbuja = document.createElement("div");
    burbuja.className = "burbuja";
    // textContent, nunca innerHTML: si una respuesta trajera "<" se mostraria
    // como texto en vez de interpretarse como HTML.
    burbuja.textContent = texto;
    turno.appendChild(burbuja);
  }

  mensajes.appendChild(turno);
  mensajes.scrollTop = mensajes.scrollHeight;
  return turno;
}

function agregarDepuracion(turno, debug) {
  if (!debug) return;
  const caja = document.createElement("div");
  caja.className = "depuracion";

  const temas = debug.temas_detectados.length ? debug.temas_detectados.join(", ") : "ninguno";
  const lineas = [
    `regla ${debug.regla}`,
    `intencion: ${debug.intencion} (p = ${debug.probabilidad.toFixed(2)})`,
    `segunda:   ${debug.segunda_intencion} (p = ${debug.probabilidad_segunda.toFixed(2)})`,
    `margen ${debug.margen.toFixed(2)} · umbral ${debug.umbral.toFixed(2)}`,
    `temas detectados: ${temas}`,
    `aplicado: ${debug.intencion_aplicada} sobre ${debug.tema_aplicado || "ningun tema"}`,
    `tema actual: ${debug.estado.tema_actual || "ninguno"} · turnos: ${debug.estado.turnos}`,
  ];

  const titulo = document.createElement("div");
  titulo.className = "regla";
  titulo.textContent = lineas[0];
  caja.appendChild(titulo);
  caja.appendChild(document.createTextNode(lineas.slice(1).join("\n")));

  turno.appendChild(caja);
  mensajes.scrollTop = mensajes.scrollHeight;
}

/* ------------------------------------------------------------- peticiones */

async function comprobarSalud() {
  try {
    const respuesta = await fetch(`${API}/salud`);
    const datos = await respuesta.json();
    if (datos.modelo_cargado) {
      indicador.className = "indicador conectado";
      estadoTexto.textContent = `${datos.modelo} · ${datos.intenciones} intenciones · umbral ${datos.umbral_confianza}`;
      return true;
    }
    throw new Error("modelo no cargado");
  } catch (error) {
    indicador.className = "indicador error";
    estadoTexto.textContent = "Sin conexion con la API";
    agregarTurno(
      "sistema",
      "No hay conexion con la API. Levantala con: uvicorn api.main:app --reload"
    );
    return false;
  }
}

async function enviar(texto) {
  agregarTurno("usuario", texto);
  sugerencias.classList.add("oculta");
  botonEnviar.disabled = true;

  const esperando = agregarTurno("bot", "escribiendo…");
  esperando.querySelector(".burbuja").classList.add("escribiendo");

  try {
    const debug = casillaDebug.checked;
    const respuesta = await fetch(`${API}/chat?debug=${debug}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sesion_id: sesionId, mensaje: texto }),
    });

    if (!respuesta.ok) throw new Error("HTTP " + respuesta.status);
    const datos = await respuesta.json();

    esperando.remove();
    const turno = agregarTurno("bot", datos.respuesta);
    agregarDepuracion(turno, datos.debug);
  } catch (error) {
    esperando.remove();
    agregarTurno("sistema", "No se pudo enviar el mensaje: " + error.message);
  } finally {
    botonEnviar.disabled = false;
    campo.focus();
  }
}

async function reiniciar() {
  try {
    await fetch(`${API}/reiniciar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sesion_id: sesionId }),
    });
  } catch (error) {
    // Si la API no responde, al menos se limpia la pantalla.
  }
  mensajes.innerHTML = "";
  sugerencias.classList.remove("oculta");
  agregarTurno("sistema", "Conversacion nueva: el bot ya no recuerda lo anterior.");
  campo.focus();
}

/* ----------------------------------------------------------------- eventos */

formulario.addEventListener("submit", (evento) => {
  evento.preventDefault();
  const texto = campo.value.trim();
  if (!texto) return;
  campo.value = "";
  enviar(texto);
});

botonReiniciar.addEventListener("click", reiniciar);

sugerencias.addEventListener("click", (evento) => {
  if (evento.target.classList.contains("sugerencia")) {
    enviar(evento.target.textContent);
  }
});

comprobarSalud().then((listo) => {
  if (listo) {
    agregarTurno(
      "bot",
      "¡Hola! Soy CompuGuia. Pregúntame sobre fundamentos de computación, " +
        "componentes, historia o temas actuales como la inteligencia artificial."
    );
  }
  campo.focus();
});
