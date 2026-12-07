let segundo = 0;
let intervalo = null;
let ejecutando = false;

const $ = (id) => document.getElementById(id);


// ==========================================
// SUPERVISIÓN DE MÚLTIPLES CONTROLADORAS
// ==========================================

let conexionSupervision = null;
let ultimoEventoId = 0;

// Identificador de la jornada que actualmente recibe eventos.
let jornadaActivaId = null;
// Identificador de la jornada seleccionada en el historial.
let jornadaHistorialSeleccionadaId = null;
// Identificador para evitar respuestas fuera de orden, cuando se seleccionan varias jornadas rápidamente.
let solicitudEventosJornadaId = 0;


function actualizarEstadoConexion(estado, mensaje) {
  const badge = $("supervision-badge");
  const texto = $("supervision-mensaje");

  if (!badge || !texto) return;

  badge.className = "supervision-badge";

  if (estado === "conectada") {
    badge.classList.add("supervision-normal");
    badge.textContent = "Supervisión activa";
  } else if (estado === "error") {
    badge.classList.add("supervision-desconectada");
    badge.textContent = "Conexión interrumpida";
  } else {
    badge.classList.add("supervision-desconocida");
    badge.textContent = "Conectando...";
  }

  texto.textContent = mensaje;
}


// ==========================================
// GENERAR TARJETAS DE CONTROLADORAS
// ==========================================

function pintarControladoras(snapshot) {
  const contenedor = $("controladoras-grid");

  if (!contenedor) return;

  const controladoras = snapshot.controladoras || [];

  if (controladoras.length === 0) {
    contenedor.textContent = "No hay controladoras registradas.";
    return;
  }

  contenedor.innerHTML = controladoras.map((item) => {
    const estado = item.estado || {};

    let claseBadge = "supervision-desconocida";
    let textoBadge = "Estado desconocido";

    if (estado.conectada === false) {
      claseBadge = "supervision-desconectada";
      textoBadge = "Sin conexión";
    } else if (estado.estado_operativo === "alarma") {
      claseBadge = "supervision-alarma";
      textoBadge = "Alarma reportada";
    } else if (
      estado.conectada === true &&
      estado.estado_operativo === "normal"
    ) {
      claseBadge = "supervision-normal";
      textoBadge = "Operación normal";
    } else if (estado.conectada === true) {
      textoBadge = "Conectada";
    }

    const fallas = Array.isArray(estado.fallas)
      ? estado.fallas
      : [];

    const textoFallas = fallas.length > 0
      ? fallas.join(" · ")
      : "Sin fallas reportadas.";

    const ultimaLectura = estado.ultima_lectura
      ? new Date(estado.ultima_lectura).toLocaleString("es-MX")
      : "Sin lectura";

    const comunicacion =
      estado.estado_comunicacion || "Desconocida";

    const operativo =
      estado.estado_operativo || "Desconocido";

    const fase =
      estado.fase_activa ?? "No disponible";

    const fabricante =
      estado.fabricante || "Desconocido";

    const modelo =
      estado.modelo || "Desconocido";

    return `
      <article class="controladora-card">

        <div class="supervision-header">
          <div>
            <h3>${fabricante}</h3>
            <div class="controladora-identificacion">
              ${item.equipo_id} · ${modelo}
            </div>
          </div>

          <span class="supervision-badge ${claseBadge}">
            ${textoBadge}
          </span>
        </div>

        <div class="controladora-datos">

          <div class="supervision-item">
            <span>Comunicación</span>
            <strong>${comunicacion}</strong>
          </div>

          <div class="supervision-item">
            <span>Estado operativo</span>
            <strong>${operativo}</strong>
          </div>

          <div class="supervision-item">
            <span>Fase reportada</span>
            <strong>${fase}</strong>
          </div>

          <div class="supervision-item">
            <span>Última lectura</span>
            <strong>${ultimaLectura}</strong>
          </div>

        </div>

        <div class="controladora-fallas">
          <strong>Fallas reportadas</strong>
          <p>${textoFallas}</p>
        </div>

        ${item.dato_desactualizado
          ? '<p class="warning">La información corresponde a la última lectura válida.</p>'
          : ""}

        ${!item.consulta_exitosa
          ? `<p class="warning">Error de consulta: ${item.error || "Sin detalles"}</p>`
          : ""}

      </article>
    `;
  }).join("");
}

// ==========================================
// GESTIÓN DE JORNADA OPERATIVA
// ==========================================

function formatearFechaJornada(fecha) {
  if (!fecha) return "No disponible";

  const fechaConvertida = new Date(fecha);

  if (Number.isNaN(fechaConvertida.getTime())) {
    return "Fecha inválida";
  }

  return new Intl.DateTimeFormat("es-MX", {
    timeZone: "America/Mexico_City",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).format(fechaConvertida);

}

async function cerrarJornada() {
  const boton = $("jornada-cerrar-btn");
  const mensaje = $("jornada-mensaje");

  if (!boton || boton.disabled) return;

  const confirmar = window.confirm(
  "¿Estás seguro de cerrar la jornada actual?\n\n" +
  "Los eventos registrados se conservarán. " +
  "La siguiente jornada se creará automáticamente " +
  "cuando se registre un nuevo evento.\n\n" +
  "Esta acción no se puede deshacer desde esta pantalla."
);

  if (!confirmar) return;

  boton.disabled = true;
  boton.textContent = "Cerrando...";

  try {
    const respuesta = await fetch(
      "/api/monitor/jornada/cerrar",
      {
        method: "POST"
      }
    );

    const datos = await respuesta.json();

    if (!respuesta.ok || !datos.ok) {
      throw new Error(
        datos.mensaje || "No fue posible cerrar la jornada."
      );
    }

    // Mostrar la información de la jornada recién cerrada.
    pintarJornada(datos.jornada);


    if (mensaje) {
      mensaje.textContent =
        `La jornada #${datos.jornada.id} se cerró correctamente. ` +
        `Se conservaron ${datos.jornada.total_eventos} eventos.`;
    }

    boton.disabled = true;
    boton.textContent = "Jornada cerrada";

  } catch (error) {
    console.error("Error cerrando jornada:", error);

    if (mensaje) {
      mensaje.textContent = error.message;
    }

    boton.disabled = false;
    boton.textContent = "Cerrar jornada";
  }

}


function pintarJornada(jornada) {
  const badge = $("jornada-badge");
  const identificador = $("jornada-id");
  const totalEventos = $("jornada-total-eventos");
  const fechaInicio = $("jornada-fecha-inicio");
  const mensaje = $("jornada-mensaje");
  const boton = $("jornada-cerrar-btn");

  if (
    !badge ||
    !identificador ||
    !totalEventos ||
    !fechaInicio ||
    !mensaje
  ) {
    return;
  }

  // Cuando no exista una jornada.
  if (!jornada) {
    badge.className = "jornada-badge jornada-sin-datos";
    badge.textContent = "Sin jornada activa";

    identificador.textContent = "—";
    totalEventos.textContent = "0";
    fechaInicio.textContent = "No disponible";

    mensaje.textContent =
      "No existe una jornada abierta. Se creará una nueva cuando se registre el siguiente evento.";

    if (boton) {
      boton.disabled = true;
      boton.textContent = "Sin jornada activa";
    }

    return;
  }

  identificador.textContent =
    `#${String(jornada.id).padStart(3, "0")}`;

  totalEventos.textContent =
    Number(jornada.total_eventos) || 0;

  fechaInicio.textContent =
    formatearFechaJornada(jornada.fecha_inicio);

  if (jornada.estado === "abierta") {
    badge.className = "jornada-badge jornada-abierta";
    badge.textContent = "Jornada abierta";

    mensaje.textContent =
      "La jornada está activa y recibiendo eventos de supervisión.";

    if (boton) {
      boton.disabled = false;
      boton.textContent = "Cerrar jornada";
    }

  } else {
    badge.className = "jornada-badge jornada-cerrada";
    badge.textContent = "Jornada cerrada";

    mensaje.textContent =
      "Esta jornada ya fue cerrada.";

    if (boton) {
      boton.disabled = true;
      boton.textContent = "Jornada cerrada";
    }
  }

  // Identificar la jornada que debe mostrarse.
  const nuevaJornadaId =
    jornada && jornada.estado === "abierta"
      ? Number(jornada.id)
      : null;
  
  // Limpiar eventos cuando cambia la jornada activa.
  if (jornadaActivaId !== nuevaJornadaId) {
    jornadaActivaId = nuevaJornadaId;

    const contenedor = $("supervision-eventos");

    if (contenedor) {
      contenedor.innerHTML = "";

      const elemento = document.createElement("li");

      elemento.textContent = jornadaActivaId === null
        ? "No hay una jornada activa."
        : "Esperando eventos de la jornada actual...";

      contenedor.appendChild(elemento);
    }
  }
}


async function consultarJornadaActiva() {
  const mensaje = $("jornada-mensaje");

  try {
    const respuesta = await fetch(
      "/api/monitor/jornada-activa"
    );

    if (!respuesta.ok) {
      throw new Error(`Error HTTP ${respuesta.status}`);
    }

    const datos = await respuesta.json();

    if (!datos.ok) {
      throw new Error(
        "No se pudo recuperar la jornada operativa."
      );
    }

    pintarJornada(datos.jornada);

    return datos.jornada;

  } catch (error) {
      console.error(
        "Error consultando jornada activa:",
        error
      )

      if (mensaje) {
        mensaje.textContent =
          "No se pudo consultar la información de la jornada.";
      }

      return null;
  }
}

// ==========================================
// HISTORIAL DE JORNADAS OPERATIVAS
// ==========================================

async function consultarHistorialJornadas() {
  const tabla = $("historial-jornadas-tabla");
  const mensaje = $("historial-mensaje");

  if(!tabla || !mensaje) return;

  mensaje.textContent = "Consultando jornadas registradas...";

  try {
    const respuesta = await fetch("/api/monitor/jornadas");

    if (!respuesta.ok) {
      throw new Error(`Error HTTP ${respuesta.status}`);
    }

    const datos = await respuesta.json();

    if (!datos.ok || !Array.isArray(datos.jornadas)) {
      throw new Error("La respuesta del historial no es válida.");
    }

    pintarHistorialJornadas(datos.jornadas);

    mensaje.textContent =
      `Se encontraron ${datos.total_jornadas} jornadas registradas.`;
  
  } catch (error) {
    console.error("Error consultando historial de jornadas:", error)

    tabla.textContent = "";

    const fila = document.createElement("tr");
    fila.dataset.jornadaId = jornada.id; // así podremos identificar cada fila sin volver a consultar el servidor.

    const celda = documento.createElement("td");

    celda.colSpan = 6;
    celda.textContent = "No fue posible consultar el historial.";

    fila.appendChild(celda);
    tabla.appendChild(fila);

    mensaje.textContent = error.message;
  }
}

// ==========================================
// DIBUJAR TABLA DE JORNADAS
// ==========================================

function pintarHistorialJornadas(jornadas) {
  const tabla = $("historial-jornadas-tabla");

  if (!tabla) return;

  tabla.textContent = "";

  if (jornadas.length === 0) {
    const fila = document.createElement("tr");
    const celda = document.createElement("td");

    celda.colSpan = 6;
    celda.textContent = "No hay jornadas registradas.";

    fila.appendChild(celda);
    tabla.appendChild(fila);

    return;
  }

  jornadas.forEach((jornada) => {
    const fila = document.createElement("tr");

    // Resaltar la jornada seleccionada.
    if (Number(jornada.id) === jornadaHistorialSeleccionadaId)
    {
      fila.classList.add("jornada-seleccionada");
    }

    // Identificador.
    const celdaId = document.createElement("td");

    celdaId.textContent =
      `#${String(jornada.id).padStart(3, "0")}`;
    
    // Fecha de inicio.
    const celdaInicio = document.createElement("td");

    celdaInicio.textContent =
      formatearFechaJornada(jornada.fecha_inicio);
    
    // Fecha de cierre.
    const celdaCierre = document.createElement("td");

    celdaCierre.textContent = jornada.fecha_cierre
      ? formatearFechaJornada(jornada.fecha_cierre)
      : "En curso";

    // Estado.
    const celdaEstado = document.createElement("td");
    const estado = document.createElement("span");

    estado.className = `historial-estado ${jornada.estado}`;
    estado.textContent =
      jornada.estado === "abierta" ? "Abierta" : "Cerrada";

    celdaEstado.appendChild(estado);

    // Total de eventos.
    const celdaEventos = document.createElement("td");

    celdaEventos.textContent =
      Number(jornada.total_eventos) || 0;

    // Acción para consultar eventos.
    const celdaAcciones = document.createElement("td");
    const boton = document.createElement("button");

    boton.type = "button";
    boton.className = "boton-ver-jornada";
    boton.textContent = "Ver eventos";
    boton.dataset.jornadaId = jornada.id;

    celdaAcciones.appendChild(boton);

    fila.append(
      celdaId,
      celdaInicio,
      celdaCierre,
      celdaEstado,
      celdaEventos,
      celdaAcciones
    );

    tabla.appendChild(fila);
    
  });
}

// ==========================================
// SELECCIONAR JORNADA DEL HISTORIAL
// ==========================================

function seleccionarJornadaHistorial(jornadaId) {
  jornadaHistorialSeleccionadaId = Number(jornadaId);

  // Actualizar visualmente la fila seleccionada sin volver a consultar todas las jornadas.
  const filas = document.querySelectorAll(
    "#historial-jornadas-tabla tr"
  );

  filas.forEach((fila) => {
    fila.classList.toggle(
      "jornada-seleccionada",
      Number(fila.dataset.jornadaId) ===
        jornadaHistorialSeleccionadaId
    );
  });

  // Actualizar el resaltado de la tabla.
  //consultarHistorialJornadas();

  // Consultar los eventos de la jornada seleccionada.
  consultarEventosJornada(jornadaHistorialSeleccionadaId);
}

// ============================================================
// FUNCIÓN PARA CONSULTAR LOS EVENTOS DE UNA JORNADA ESPECÍFICA 
// ============================================================

async function consultarEventosJornada(jornadaId) {
  const titulo = $("historial-eventos-titulo");
  const mensaje = $("historial-eventos-mensaje");
  const lista = $("historial-eventos-lista");
  const botonExportar = $("historial-exportar-excel");

  if (!titulo || !mensaje || !lista) return;

  // Identificar esta solicitud para descartar respuestas antiguas.
  const solicitudActual = ++solicitudEventosJornadaId;

  titulo.textContent =
    `Eventos de la jornada #${String(jornadaId).padStart(3, "0")}`;

  mensaje.textContent = "Consultando eventos registrados...";
  lista.textContent = "";

  // Ocultar exportación mientras se consulta otra jornada.
  if (botonExportar) {
    botonExportar.hidden = true;
    botonExportar.removeAttribute("href");
  }

  try {
    const respuesta = await fetch(
      `/api/monitor/jornadas/${jornadaId}/eventos`
    );

    if (!respuesta.ok) {
      throw new Error(`Error HTTP ${respuesta.status}`);
    }

    const datos = await respuesta.json();

    if (!datos.ok || !Array.isArray(datos.eventos)) {
      throw new Error("La respuesta de eventos no es válida.");
    }

    // Ignorar la respuesta si el usuario seleccionó otra jornada.
    if (solicitudActual !== solicitudEventosJornadaId) {
      return;
    }

    const jornada = datos.jornada;

    titulo.textContent =
      `Eventos de la jornada #${String(jornada.id).padStart(3, "0")}`;
    
    mensaje.textContent =
      `${datos.total_eventos} eventos registrados · ` +
      `Inicio: ${formatearFechaJornada(jornada.fecha_inicio)} · ` +
      `Cierre: ${jornada.fecha_cierre
        ? formatearFechaJornada(jornada.fecha_cierre)
        : "En curso"}`;
    
    if (datos.eventos.length === 0) {
      mensaje.textContent += " . Esta jornada no tiene eventos.";
      return;
    }

    pintarEventosHistorial(datos.eventos);

    // Habilitar descarga Excel de la jornada seleccionada.
    if (botonExportar) {
      botonExportar.href =
      `/api/monitor/jornadas/${jornadaId}/exportar/excel`;

      botonExportar.hidden = false;
    }

  } catch(error) {
    // No mostrar errores de solicitudes que ya quedaron obsoletas.
    if (solicitudActual !== solicitudEventosJornadaId) {
      return;
    }

    console.error(
      `Error consultando eventos de jornada ${jornadaId}:`,
      error
    );

    mensaje.textContent = 
      `No fue posible consultar los eventos: ${error.message}`;
  }
}

// ===========================================================
// MOSTRAR LOS EVENTOS EN EL TEXTAREA DE LA JORNADA ESPECÍFICA
// ===========================================================

function pintarEventosHistorial(eventos) {
  const lista = $("historial-eventos-lista");

  if(!lista) return;

  lista.textContent = "";

  eventos.forEach((evento) => {
    const elemento = document.createElement("li");

    const fecha = document.createElement("div");
    fecha.textContent = formatearFechaJornada(evento.fecha);

    const identificacion = document.createElement("strong");
    identificacion.textContent = 
      `${evento.equipo_id || "Controladora desconocida"} . ` +
      `${evento.tipo || "Evento"}`;
    
    const severidad = document.createElement("div");
    severidad.textContent =
      `Severidad: ${evento.severidad || "No especificada"}`;
    
    const mensaje = document.createElement("p");
    mensaje.textContent =
      evento.mensaje || "Sin descripción del evento."
    
    elemento.append(
      fecha,
      identificacion,
      severidad,
      mensaje
    );

    // Mostrar detalles adicionales cuando existan.
    if (evento.detalles) {
      const detalles = document.createElement("p");

      detalles.textContent = 
        `Detalles: ${formatearDetallesHistorial(evento.detalles)}`;
      
      elemento.appendChild(detalles);
    }

    lista.appendChild(elemento);
  });
}

// ==========================================
// FORMATEAR DETALLES DEL EVENTO
// ==========================================

function formatearDetallesHistorial(detalles) {
  let datos = detalles;

  // Algunos registros pueden contener JSON serializado.
  if (typeof datos == "string") {
    try {
      datos = JSON.parse(datos);
    } catch {
      return datos;
    }
  }

  if (datos != null && typeof datos === "object" && !Array.isArray(datos))
  {
    const propiedades = Object.entries(datos);

    if (propiedades.length === 0) {
      return "Sin detalles adicionales.";
    }

     return propiedades.map(([clave, valor]) => {
      const etiqueta = clave
        .replace(/_/g, " ")
        .replace(/\b\w/g, letra => letra.toUpperCase());

      const contenido =
        typeof valor === "object" && valor !== null
          ? JSON.stringify(valor)
          : String(valor);

      return `${etiqueta}: ${contenido}`;
    }).join(" · ");
  }

  if (Array.isArray(datos)) {
    return datos.map(valor =>
      typeof valor === "object" && valor !== null
        ? JSON.stringify(valor)
        : String(valor)
    ).join(" · ");
  }

  return String(datos);

}

// ==========================================
// PROCESAR EVENTOS DEL MONITOR
// ==========================================

async function pintarEvento(evento) {

  const contenedor = $("supervision-eventos");

  if (!contenedor) return;

  // Obtener y validar el ID antes de actualizarlo.
  const eventoId = Number(evento.id);

  // Evitar insertar un evento que ya recibimos.
  if (eventoId <= ultimoEventoId) return;

  // Registrar el ID después de validar.
  ultimoEventoId = eventoId;

  console.log("EVENTO SSE RECIBIDO:", {
    id: evento.id,
    jornada_id: evento.jornada_id,
    jornadaActivaId: jornadaActivaId,
    severidad: evento.severidad,
    mensaje: evento.mensaje
  });

  // Identificar si necesitamos consultar nuevamente la jornada.
  let seConsultoJornada = false;

  if (
    jornadaActivaId === null ||
    Number(evento.jornada_id) !== jornadaActivaId
  ) {
    await consultarJornadaActiva();
    seConsultoJornada = true;
  }

  console.log("JORNADA DESPUÉS DE CONSULTAR:", {
    jornadaActivaId: jornadaActivaId,
    jornadaEvento: evento.jornada_id
  });

  // Mostrar únicamente eventos de la jornada activa.
  if (
    jornadaActivaId === null ||
    Number(evento.jornada_id) !== jornadaActivaId
  ) {
    return;
  }

  // Actualizar el contador si no se consultó la jornada.
  // Si se consultó, el servidor ya devolvió el total actualizado.
  if (!seConsultoJornada) {
    const totalEventos = $("jornada-total-eventos");

    if (totalEventos) {
      totalEventos.textContent =
        Number(totalEventos.textContent || 0) + 1;
    }
  }

  const elemento = document.createElement("li");

  const fecha = evento.fecha
    ? new Date(evento.fecha).toLocaleString("es-MX")
    : "Fecha desconocida";

  elemento.textContent =
    `[${fecha}] ${evento.equipo_id} · ${evento.severidad} · ${evento.mensaje}`;

  // Retirar el mensaje inicial si existe.
  if (
    contenedor.children.length === 1 &&
    contenedor.firstElementChild.textContent.includes("Esperando eventos")
  ) {
    contenedor.innerHTML = "";
  }

  contenedor.prepend(elemento);

  // Conservar únicamente los 20 eventos más recientes.
  while (contenedor.children.length > 20) {
    contenedor.lastElementChild.remove();
  }
}


// ==========================================
// ACTUALIZAR RESUMEN GENERAL DE SALUD
// ==========================================

function actualizarResumenSalud(resumen) {
  const indicadores = {
    "salud-total": resumen?.total,
    "salud-normales": resumen?.normales,
    "salud-advertencias": resumen?.advertencias,
    "salud-errores": resumen?.errores,
    "salud-desconectadas": resumen?.desconectadas
  }

  Object.entries(indicadores).forEach(([id, valor]) => {
    const elemento = $(id);

    if (elemento) {
      elemento.textContent =
        Number.isInteger(valor) && valor >= 0 ? valor : 0;
    }
  });

}


// ==========================================
// PROCESAR SNAPSHOT RECIBIDO
// ==========================================

function procesarSnapshot(snapshot) {
  if (!snapshot || !Array.isArray(snapshot.controladoras)) {
    console.error("Snapshot de supervisión inválido:", snapshot);
    return;
  }

  // Actualizar indicadores de salud general.
  actualizarResumenSalud(snapshot.resumen_salud);

  // Actualizar tarjetas de controladoras.
  pintarControladoras(snapshot);

  actualizarEstadoConexion(
    "conectada",
    `Última actualización: ${
      snapshot.actualizado_en
        ? new Date(snapshot.actualizado_en).toLocaleTimeString("es-MX")
        : "Sin fecha"
    }`
  );
}


// ==========================================
// CONECTAR CON EL SERVIDOR SSE
// ==========================================

function iniciarSupervisionSSE() {
  if (conexionSupervision) {
    conexionSupervision.close();
  }

  actualizarEstadoConexion(
    "conectando",
    "Estableciendo conexión con el monitor..."
  );

  conexionSupervision = new EventSource("/api/monitor/stream");

  conexionSupervision.addEventListener("open", () => {
    actualizarEstadoConexion(
      "conectada",
      "Conexión de supervisión establecida."
    );
  });

  conexionSupervision.addEventListener("snapshot", (evento) => {
    try {
      const snapshot = JSON.parse(evento.data);
      procesarSnapshot(snapshot);
    } catch (error) {
      console.error("Error procesando snapshot:", error);
    }
  });

  conexionSupervision.addEventListener("evento", (evento) => {
    try {
      const datos = JSON.parse(evento.data);
      pintarEvento(datos);
    } catch (error) {
      console.error("Error procesando evento:", error);
    }
  });

  conexionSupervision.addEventListener("error", () => {
    actualizarEstadoConexion(
      "error",
      "Conexión interrumpida. El navegador intentará reconectar."
    );
  });
}


// ==========================================
// ACTUALIZACIÓN MANUAL DEL SNAPSHOT
// ==========================================

async function actualizarSupervision() {
  const boton = $("actualizar-supervision");
  const mensaje = $("supervision-mensaje");

  if (boton) boton.disabled = true;

  if (mensaje) {
    mensaje.textContent = "Solicitando estado actualizado...";
  }

  try {
    const respuesta = await fetch("/api/monitor/snapshot");

    if (!respuesta.ok) {
      throw new Error(`Error HTTP ${respuesta.status}`);
    }

    const datos = await respuesta.json();

    if (!datos.ok || !datos.snapshot) {
      throw new Error("Respuesta de supervisión inesperada.");
    }

    procesarSnapshot(datos.snapshot);

  } catch (error) {
    console.error("Error de actualización manual:", error);

    if (mensaje) {
      mensaje.textContent =
        `No se pudo actualizar: ${error.message}`;
    }

  } finally {
    if (boton) boton.disabled = false;
  }
}


async function consultarEstado() {
  const respuesta = await fetch(`/api/estado?segundo=${segundo}`);
  const estado = await respuesta.json();
  if (!estado.ok) return;

  $("fase").textContent = estado.fase;
  $("etapa").textContent = estado.etapa;
  $("restantes").textContent = estado.restantes;
  $("ciclo").textContent = estado.ciclo;
  // Fase Norte-Sur: sincroniza ambos accesos verticales.
  pintarSenal("senalNS", estado.norte_sur);
  pintarSenal("senalSN", estado.norte_sur);
  // Fase Este-Oeste: sincroniza ambos accesos horizontales.
  pintarSenal("senalEO", estado.este_oeste);
  pintarSenal("senalOE", estado.este_oeste);

  const respuestaVehiculos = await fetch("/api/vehiculos");
  const datosVehiculos = await respuestaVehiculos.json();

  if(datosVehiculos.ok){
    pintarVehiculos(datosVehiculos.vehiculos);
  }
}


async function avanzarPaso() {
  const respuesta = await fetch("/api/paso", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      segundo,
      delta_t: 1,
    }),
  });

  const datos = await respuesta.json();

  if (!respuesta.ok || !datos.ok) {
    throw new Error(datos.error || "No se pudo avanzar la simulación.");
  }

  $("fase").textContent = datos.fase;
  $("etapa").textContent = datos.etapa;
  $("restantes").textContent = datos.restantes;
  $("ciclo").textContent = datos.ciclo;

  // Mantener sincronizados los dos semáforos de cada fase
  pintarSenal("senalNS", datos.norte_sur);
  pintarSenal("senalSN",datos.norte_sur);

  pintarSenal("senalEO", datos.este_oeste);
  pintarSenal("senalOE", datos.este_oeste);

  pintarVehiculos(datos.vehiculos);
}


function pintarSenal(id, color) {
  const contenedor = document.getElementById(id);

  if (!contenedor) {
    console.warn(`No se encontró el semáforo "${id}".`);
    return;
  }

  const equivalencias = {
    Rojo: "red",
    Amarillo: "yellow",
    Verde: "green"
  };

  const colorIngles = equivalencias[color] || "";

  contenedor.querySelectorAll(".lamp").forEach((luz) => {
    luz.classList.toggle(
      "on",
      luz.dataset.color === colorIngles
    );
  });
}



function pintarVehiculos(vehiculos) {
  const interseccion = document.querySelector(".intersection");

  if (!interseccion || !Array.isArray(vehiculos)) return;

  const ancho = interseccion.clientWidth;
  const alto = interseccion.clientHeight;

  if (!ancho || !alto) return;

  // Obtenemos las dimensiones reales de las dos carreteras.
  const carreteraVertical = interseccion.querySelector(".road.vertical");
  const carreteraHorizontal = interseccion.querySelector(".road.horizontal");

  if (!carreteraVertical || !carreteraHorizontal) return;

  const xInicioCruce = carreteraVertical.offsetLeft;
  const xFinCruce = xInicioCruce + carreteraVertical.offsetWidth;

  const yInicioCruce = carreteraHorizontal.offsetTop;
  const yFinCruce = yInicioCruce + carreteraHorizontal.offsetHeight;

  // Deben coincidir con los valores del modelo Python.
  const lineaAlto = 100;
  const salidaInterseccion = 120;
  const limiteVisual = 220;
  const margen = 8;

  function limitar(valor, minimo, maximo) {
    return Math.max(minimo, Math.min(valor, maximo));
  }

  function interpolar(inicio, fin, proporcion) {
    return inicio + (fin - inicio) * proporcion;
  }

  // Convierte la posición del modelo en una coordenada visual.
  // 0-100: aproximación a la línea de alto.
  // 100-120: recorrido por la intersección.
  // 120-220: salida del cruce.
  function calcularCoordenada(
    posicion,
    inicio,
    puntoAlto,
    puntoSalida,
    final
  ) {
    if (posicion <= lineaAlto) {
      return interpolar(
        inicio,
        puntoAlto,
        posicion / lineaAlto
      );
    }

    if (posicion <= salidaInterseccion) {
      const proporcion =
        (posicion - lineaAlto) /
        (salidaInterseccion - lineaAlto);

      return interpolar(
        puntoAlto,
        puntoSalida,
        proporcion
      );
    }

    const proporcion = limitar(
      (posicion - salidaInterseccion) /
        (limiteVisual - salidaInterseccion),
      0,
      1
    );

    return interpolar(
      puntoSalida,
      final,
      proporcion
    );
  }

  // Centros de los carriles visuales.
  const centroVertical = (xInicioCruce + xFinCruce) / 2;
  const centroHorizontal = (yInicioCruce + yFinCruce) / 2;

  vehiculos.forEach((vehiculo) => {
    const elemento = $(`vehiculo-${vehiculo.id}`);

    if (!elemento) return;

    const posicionOriginal = Number(vehiculo.posicion);

    const posicion = limitar(
      Number.isFinite(posicionOriginal) ? posicionOriginal : 0,
      0,
      limiteVisual
    );

    const anchoVehiculo = elemento.offsetWidth;
    const altoVehiculo = elemento.offsetHeight;

    let x;
    let y;

    // ==========================================
    // NS: NORTE -> SUR
    // Entra por arriba y avanza hacia abajo.
    // ==========================================
    if (vehiculo.eje === "NS") {
      const yEntrada = margen;

      const yAlto = Math.max(
        margen,
        yInicioCruce - altoVehiculo - margen
      );

      const ySalida = yFinCruce;
      const yFinal = alto - altoVehiculo - margen;

      x = centroVertical + 10;

      y = calcularCoordenada(
        posicion,
        yEntrada,
        yAlto,
        ySalida,
        yFinal
      );

    // ==========================================
    // SN: SUR -> NORTE
    // Entra por abajo y avanza hacia arriba.
    // ==========================================
    } else if (vehiculo.eje === "SN") {
      const yEntrada = alto - altoVehiculo - margen;

      const yAlto = Math.min(
        yEntrada,
        yFinCruce + margen
      );

      const ySalida = yInicioCruce - altoVehiculo;
      const yFinal = margen;

      x = centroVertical - 35;

      y = calcularCoordenada(
        posicion,
        yEntrada,
        yAlto,
        ySalida,
        yFinal
      );

    // ==========================================
    // EO: ESTE -> OESTE
    // Entra por la derecha y avanza hacia la izquierda.
    // ==========================================
    } else if (vehiculo.eje === "EO") {
      const xEntrada = ancho - anchoVehiculo - margen;

      const xAlto = Math.min(
        xEntrada,
        xFinCruce + margen
      );

      const xSalida = xInicioCruce - anchoVehiculo;
      const xFinal = margen;

      x = calcularCoordenada(
        posicion,
        xEntrada,
        xAlto,
        xSalida,
        xFinal
      );

      y = centroHorizontal - 37;

    // ==========================================
    // OE: OESTE -> ESTE
    // Entra por la izquierda y avanza hacia la derecha.
    // ==========================================
    } else if (vehiculo.eje === "OE") {
      const xEntrada = margen;

      const xAlto = Math.max(
        margen,
        xInicioCruce - anchoVehiculo - margen
      );

      const xSalida = xFinCruce;
      const xFinal = ancho - anchoVehiculo - margen;

      x = calcularCoordenada(
        posicion,
        xEntrada,
        xAlto,
        xSalida,
        xFinal
      );

      y = centroHorizontal + 12;

    } else {
      // No dibujamos movimientos que el modelo no reconoce.
      return;
    }

    // Limitamos las coordenadas para mantener el vehículo
    // dentro del área visible del simulador.
    x = limitar(
      x,
      margen,
      Math.max(margen, ancho - anchoVehiculo - margen)
    );

    y = limitar(
      y,
      margen,
      Math.max(margen, alto - altoVehiculo - margen)
    );

    elemento.style.left = `${x}px`;
    elemento.style.top = `${y}px`;

    const nombresSentido = {
      NS: "Norte a Sur",
      SN: "Sur a Norte",
      EO: "Este a Oeste",
      OE: "Oeste a Este"
    };

    const posicionTexto = Number.isFinite(posicionOriginal)
      ? posicionOriginal.toFixed(1)
      : "0.0";

    elemento.title =
      `Vehículo ${vehiculo.id} · ${nombresSentido[vehiculo.eje]} · ` +
      `${posicionTexto} m · ${vehiculo.estado}`;

    elemento.dataset.estado = vehiculo.estado;
  });
}



function iniciar() {
  if (ejecutando) return;

  ejecutando = true;

  intervalo = setInterval(async () => {
    segundo += 1;

    try {
      await avanzarPaso();
    } catch (error) {
      pausar();
      $("mensaje").textContent = error.message;
      $("mensaje").classList.add("error");
    }
  }, 1000);
}


function pausar() {
  clearInterval(intervalo);
  intervalo = null;
  ejecutando = false;
}

$("iniciar").addEventListener("click", iniciar);
$("pausar").addEventListener("click", pausar);

$("reiniciar").addEventListener("click", async () => {
  // Detener el temporizador y reiniciar el contador local.
  pausar();
  segundo = 0;

  try {
    // Pedir al servidor que restaure los vehículos.
    const respuesta = await fetch("/api/reiniciar", {
      method: "POST"
    });

    const datos = await respuesta.json();

    if (!respuesta.ok || !datos.ok) {
      throw new Error(
        datos.error || "No se pudo reiniciar la simulación."
      );
    }

    // Volver a consultar semáforos y vehículos.
    await consultarEstado();

    $("mensaje").textContent =
      "Simulación reiniciada. Vehículos en posición inicial.";

    $("mensaje").classList.remove("error");

  } catch (error) {
    $("mensaje").textContent =
      `Error al reiniciar: ${error.message}`;

    $("mensaje").classList.add("error");
  }
});


$("tiempos").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  pausar();
  const formulario = new FormData(evento.currentTarget);
  const datos = Object.fromEntries(formulario.entries());
  for (const clave of Object.keys(datos)) datos[clave] = Number(datos[clave]);

  const mensaje = $("mensaje");
  try {
    const respuesta = await fetch("/api/configurar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    const resultado = await respuesta.json();
    if (!respuesta.ok || !resultado.ok) {
      throw new Error(resultado.error || "No se pudieron aplicar los tiempos.");
    }
    segundo = 0;
    mensaje.textContent = `Tiempos aplicados solo al simulador. Ciclo total: ${resultado.ciclo} s.`;
    mensaje.classList.remove("error");
    await consultarEstado();
  } catch (error) {
    mensaje.textContent = error.message;
    mensaje.classList.add("error");
  }
});

consultarEstado();

// Consultar la jornada operativa actual.
consultarJornadaActiva();

// Consultar el historial de jornadas almacenadas.
consultarHistorialJornadas();

// Conectar con el monitor de controladoras para supervisión en tiempo real.
iniciarSupervisionSSE();

// Conservar la actualización manual con el botón "Actualizar supervisión" para casos de prueba o depuración.
const botonSupervision = $("actualizar-supervision");

if (botonSupervision) {
  botonSupervision.addEventListener(
    "click",
    actualizarSupervision
  );
}

const botonCerrarJornada = $("jornada-cerrar-btn");

if (botonCerrarJornada) {
  botonCerrarJornada.addEventListener(
    "click",
    cerrarJornada
  );
}

// Seleccionar jornadas desde el historial.
const tablaHistorial = $("historial-jornadas-tabla");

if (tablaHistorial) {
  tablaHistorial.addEventListener("click", (evento) => {
    const boton = evento.target.closest(".boton-ver-jornada");

    if (!boton) return;

    seleccionarJornadaHistorial(
      boton.dataset.jornadaId
    );
  });
}