// ============================================================================
// ENTRENA SEGUR@ — version corregida y realmente batcheada
// ============================================================================

const NOMBRE_CAL = "Vicente Ballesteros";
const HOJA_CLIENTES = "Clientes";
const HOJA_LOG = "LogSync";
const HOJA_DASHBOARD = "Dashboard";
const HOJA_DEBUG = "DebugPlanificadas";
const MESES = [
  "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
  "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
];

const FILA_NUMEROS_DIA = 3;
const FILA_PRIMER_CLI = 4;
const FILA_CAB_CLIENTES = 2;
const FILA_CLI_SHEET = 3;
const COL_NOMBRE = 1;
const COL_MODALIDAD = 2;
const COL_PRECIO = 3;
const COL_RENOVACION = 5;
const COL_ALIAS = 11;

const CAB_ESTADO = "Estado";
const CAB_PLANIFICADAS = "Planificadas mes";
const CAB_REALIZADAS = "Realizadas mes";

const ESTADO_ACTIVO = "Activo";
const ESTADO_BAJA = "Baja";

const LOG_COL_EVENT_ID = 1;
const MARCA_PLAN = "PLANIFICADAS";
const SEP_PLAN = 2;

var _cacheClientes = null;
var _cacheDatosHojas = {};

// ============================================================================
// MENU
// ============================================================================
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu("Entrena Segur@")
    .addItem("Abrir dashboard", "abrirDashboard")
    .addSeparator()
    .addItem("Sincronizar hoy", "sincronizarHoy")
    .addItem("Actualizar resumen mes actual", "actualizarResumenMesActual")
    .addItem("Actualizar planificadas del mes", "actualizarPlanificadasMesActual")
    .addSeparator()
    .addItem("Diagnóstico planificadas", "diagnosticoPlanificadasMesActual")
    .addItem("Reparar clientes en meses", "repararClientesEnMeses")
    .addItem("Preparar hoja LogSync", "prepararLogSync")
    .addItem("Crear trigger nocturno", "crearTrigger")
    .addToUi();
}

// ============================================================================
// SINCRONIZACION PRINCIPAL
// ============================================================================
function sincronizarHoy() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const fecha = new Date();
  const cal = _getCal();
  if (!cal) {
    alerta("No se encontró el calendario.");
    return;
  }

  const hojaMes = ss.getSheetByName(MESES[fecha.getMonth()]);
  if (!hojaMes) {
    alerta("No existe la hoja del mes actual.");
    return;
  }

  const hojaLog = _asegurarHojaLog(ss);
  const idsProcesados = _cargarIdsProcesados(hojaLog);
  const clientes = _cargarClientes(ss);

  let datosMes = _getSheetData(hojaMes);
  const cabDias = datosMes[FILA_NUMEROS_DIA - 1] || [];
  const mapaFilas = _mapaFilasClientes(datosMes);

  const ini = new Date(fecha);
  const fin = new Date(fecha);
  ini.setHours(0, 0, 0, 0);
  fin.setHours(23, 59, 59, 999);

  const eventos = cal.getEvents(ini, fin).filter(_esEventoValido);
  const cambios = {};
  const filasLog = [];

  let registradas = 0;
  let duplicadas = 0;
  let creados = 0;
  const noUbicados = [];

  eventos.forEach(function(ev) {
    const eventId = _getEventIdSeguro(ev);
    if (!eventId) return;
    if (idsProcesados[eventId]) {
      duplicadas++;
      return;
    }

    const nomEvento = _extraerNombreCliente(ev.getTitle());
    if (!nomEvento) return;

    let cli = _buscarCliente(clientes, nomEvento);
    if (!cli) {
      cli = _crearNuevoCliente(ss, clientes, nomEvento);
      creados++;

      // Refrescamos solo el estado local necesario para evitar usar una matriz stale.
      _registrarFilaNuevaEnDatosMes(hojaMes, datosMes, mapaFilas, cli.nombre);
    }

    const fila = mapaFilas[_normalizar(cli.nombre)];
    if (!fila) {
      noUbicados.push(cli.nombre);
      return;
    }

    const dia = ev.getStartTime().getDate();
    const colDia = _buscarColDiaEnCabecera(cabDias, dia);
    if (colDia === -1) return;

    const key = fila + "," + colDia;
    const filaData = datosMes[fila - 1] || [];
    const actual = cambios[key] !== undefined
      ? cambios[key]
      : (parseInt(filaData[colDia - 1], 10) || 0);
    cambios[key] = actual + 1;

    registradas++;
    filasLog.push([
      eventId,
      ev.getStartTime(),
      cli.nombre,
      ev.getTitle(),
      new Date(),
    ]);
    idsProcesados[eventId] = true;
  });

  _aplicarCambiosBatch(hojaMes, cambios, datosMes);
  _registrarLogEventosBatch(hojaLog, filasLog);

  actualizarResumenMesActual(false);
  actualizarPlanificadasMesActual(false);

  let msg = "Sesiones registradas: " + registradas;
  if (duplicadas) msg += "\nDuplicados ignorados: " + duplicadas;
  if (creados) msg += "\nClientes nuevos: " + creados;
  if (noUbicados.length) msg += "\nNo ubicados: " + noUbicados.join(", ");
  alerta(msg);
}

function _aplicarCambiosBatch(hoja, cambios, datosBase) {
  const keys = Object.keys(cambios);
  if (!keys.length) return;

  const cambiosPorFila = {};
  keys.forEach(function(key) {
    const parts = key.split(",");
    const fila = parseInt(parts[0], 10);
    const col = parseInt(parts[1], 10);
    if (!cambiosPorFila[fila]) cambiosPorFila[fila] = {};
    cambiosPorFila[fila][col] = cambios[key];
  });

  const totalCols = hoja.getLastColumn();
  Object.keys(cambiosPorFila)
    .map(function(v) { return parseInt(v, 10); })
    .sort(function(a, b) { return a - b; })
    .forEach(function(fila) {
      const cambiosFila = cambiosPorFila[fila];
      const cols = Object.keys(cambiosFila)
        .map(function(v) { return parseInt(v, 10); })
        .sort(function(a, b) { return a - b; });
      const colIni = cols[0];
      const colFin = cols[cols.length - 1];

      const base = (datosBase && datosBase[fila - 1])
        ? datosBase[fila - 1].slice()
        : new Array(totalCols).fill("");
      while (base.length < totalCols) base.push("");

      const salida = [];
      for (var col = colIni; col <= colFin; col++) {
        salida.push(
          cambiosFila[col] !== undefined
            ? cambiosFila[col]
            : base[col - 1]
        );
      }
      hoja.getRange(fila, colIni, 1, salida.length).setValues([salida]);
    });

  _invalidateSheetCache(hoja.getSheetName());
}

// ============================================================================
// ACTUALIZAR RESUMEN
// ============================================================================
function actualizarResumenMesActual(mostrarAlerta) {
  if (mostrarAlerta === undefined) mostrarAlerta = true;

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const fecha = new Date();
  const hojaMes = ss.getSheetByName(MESES[fecha.getMonth()]);
  const hojaCli = ss.getSheetByName(HOJA_CLIENTES);
  const cal = _getCal();
  if (!hojaMes || !hojaCli || !cal) {
    if (mostrarAlerta) alerta("Faltan hojas o calendario.");
    return;
  }

  const colEstadoCli = _asegurarColumnaClientes(hojaCli, CAB_ESTADO);
  const colPlanMes = _asegurarColumnaResumenMes(hojaMes, CAB_PLANIFICADAS);
  const colRealMes = _asegurarColumnaResumenMes(hojaMes, CAB_REALIZADAS);
  const colPlanCli = _asegurarColumnaClientes(hojaCli, CAB_PLANIFICADAS);
  const colRealCli = _asegurarColumnaClientes(hojaCli, CAB_REALIZADAS);

  _rellenarEstadoPorDefecto(hojaCli, colEstadoCli);

  const clientes = _cargarClientes(ss, true);
  const rango = _getRangoMesActual(fecha);
  const eventosMes = cal.getEvents(rango.inicio, rango.fin).filter(_esEventoValido);
  const mapaPlan = _contarPlanificadasPorCliente(eventosMes, clientes);

  const datosMes = _getSheetData(hojaMes, true);
  const datosCli = _getSheetData(hojaCli, true);
  const cabDias = datosMes[FILA_NUMEROS_DIA - 1] || [];

  const ultimoMes = _getUltimaFilaZonaReal(hojaMes);
  const numFilasMes = Math.max(ultimoMes - FILA_PRIMER_CLI + 1, 0);
  const planMesVals = Array.from({ length: numFilasMes }, function() { return [""]; });
  const realMesVals = Array.from({ length: numFilasMes }, function() { return [""]; });

  const ultimoCli = hojaCli.getLastRow();
  const numFilasCli = Math.max(ultimoCli - FILA_CLI_SHEET + 1, 0);
  const planCliVals = Array.from({ length: numFilasCli }, function() { return [""]; });
  const realCliVals = Array.from({ length: numFilasCli }, function() { return [""]; });
  const estadoCliVals = Array.from({ length: numFilasCli }, function(_, idx) {
    const fila = FILA_CLI_SHEET + idx;
    return [_texto((datosCli[fila - 1] || [])[colEstadoCli - 1]) || ESTADO_ACTIVO];
  });

  const mapaFilasMes = _mapaFilasClientes(datosMes);
  const mapaFilasCli = {};
  for (var i = FILA_CLI_SHEET - 1; i < datosCli.length; i++) {
    const nombre = _texto((datosCli[i] || [])[COL_NOMBRE - 1]);
    if (nombre) mapaFilasCli[_normalizar(nombre)] = i + 1;
  }

  clientes.forEach(function(cli) {
    const key = _normalizar(cli.nombre);
    const plan = mapaPlan[key] || 0;

    const filaMes = mapaFilasMes[key];
    if (filaMes && filaMes >= FILA_PRIMER_CLI) {
      const realizadas = _sumarFilaConCabecera(datosMes[filaMes - 1] || [], cabDias);
      planMesVals[filaMes - FILA_PRIMER_CLI][0] = plan;
      realMesVals[filaMes - FILA_PRIMER_CLI][0] = realizadas;
    }

    const filaCli = mapaFilasCli[key];
    if (filaCli && filaCli >= FILA_CLI_SHEET) {
      const filaMesRealizadas = filaMes ? _sumarFilaConCabecera(datosMes[filaMes - 1] || [], cabDias) : 0;
      planCliVals[filaCli - FILA_CLI_SHEET][0] = plan;
      realCliVals[filaCli - FILA_CLI_SHEET][0] = filaMesRealizadas;
    }
  });

  if (numFilasMes) {
    hojaMes.getRange(FILA_PRIMER_CLI, colPlanMes, numFilasMes, 1).setValues(planMesVals);
    hojaMes.getRange(FILA_PRIMER_CLI, colRealMes, numFilasMes, 1).setValues(realMesVals);
  }
  if (numFilasCli) {
    hojaCli.getRange(FILA_CLI_SHEET, colEstadoCli, numFilasCli, 1).setValues(estadoCliVals);
    hojaCli.getRange(FILA_CLI_SHEET, colPlanCli, numFilasCli, 1).setValues(planCliVals);
    hojaCli.getRange(FILA_CLI_SHEET, colRealCli, numFilasCli, 1).setValues(realCliVals);
  }

  _invalidateSheetCache(hojaMes.getSheetName());
  _invalidateSheetCache(hojaCli.getSheetName());

  if (mostrarAlerta) alerta("Resumen actualizado.");
}

function _sumarFilaConCabecera(filaData, cabDias) {
  var total = 0;
  for (var c = 0; c < cabDias.length; c++) {
    if (!isNaN(parseInt(cabDias[c], 10))) {
      total += parseInt(filaData[c], 10) || 0;
    }
  }
  return total;
}

// ============================================================================
// PLANIFICADAS
// ============================================================================
function actualizarPlanificadasMesActual(mostrarAlerta) {
  if (mostrarAlerta === undefined) mostrarAlerta = true;

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const fecha = new Date();
  const hojaMes = ss.getSheetByName(MESES[fecha.getMonth()]);
  const cal = _getCal();
  if (!hojaMes || !cal) {
    if (mostrarAlerta) alerta("Falta hoja o calendario.");
    return;
  }

  const clientes = _cargarClientes(ss);
  const estructura = _reconstruirBloquePlanificadas(hojaMes);
  const rango = _getRangoMesActual(fecha);
  const eventos = cal.getEvents(rango.inicio, rango.fin).filter(_esEventoValido);

  const cambios = {};
  const filaDiasVals = hojaMes.getRange(estructura.filaDias, 1, 1, hojaMes.getLastColumn()).getValues()[0];

  eventos.forEach(function(ev) {
    const nom = _extraerNombreCliente(ev.getTitle());
    if (!nom) return;
    const cli = _buscarCliente(clientes, nom);
    if (!cli) return;
    const filaPlan = _buscarFilaClienteEnBloquePlan(hojaMes, cli.nombre, estructura);
    if (!filaPlan) return;

    const dia = ev.getStartTime().getDate();
    const colDia = _buscarColDiaEnCabecera(filaDiasVals, dia);
    if (colDia === -1) return;

    const key = filaPlan + "," + colDia;
    cambios[key] = (cambios[key] || 0) + 1;
  });

  const datosPlan = _getSheetData(hojaMes, true);
  _aplicarCambiosBatch(hojaMes, cambios, datosPlan);

  if (mostrarAlerta) alerta("Planificadas actualizadas.");
}

// ============================================================================
// DIAGNOSTICO
// ============================================================================
function diagnosticoPlanificadasMesActual() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const fecha = new Date();
  const hojaMes = ss.getSheetByName(MESES[fecha.getMonth()]);
  const cal = _getCal();
  const clientes = _cargarClientes(ss);
  if (!hojaMes || !cal) {
    alerta("Falta hoja o calendario.");
    return;
  }

  let hoja = ss.getSheetByName(HOJA_DEBUG);
  if (!hoja) hoja = ss.insertSheet(HOJA_DEBUG);
  hoja.clear();

  hoja
    .getRange(1, 1, 1, 8)
    .setValues([["Titulo", "Fecha", "Valido", "Nombre extraido", "Cliente", "Fila mensual", "Prefijo", "Motivo"]])
    .setFontWeight("bold");

  const rango = _getRangoMesActual(fecha);
  const eventos = cal.getEvents(rango.inicio, rango.fin);
  const filas = eventos.map(function(ev) {
    const titulo = _texto(ev.getTitle());
    const valido = _esEventoValido(ev);
    const nom = _extraerNombreCliente(titulo);
    const cli = nom ? _buscarCliente(clientes, nom) : null;
    const filaMes = cli ? _buscarFilaClienteEnHojaMensual(hojaMes, cli.nombre) : null;
    const prefijo = _getPrefijoDetectado(titulo);

    let motivo = "OK";
    if (!prefijo) motivo = "Título sin prefijo válido (Sesión · o Sesión •)";
    else if (ev.isAllDayEvent()) motivo = "Evento de todo el día";
    else if (!nom) motivo = "No se extrajo nombre";
    else if (!cli) motivo = "No coincide con ningún cliente";
    else if (!filaMes) motivo = "Cliente no encontrado en hoja mensual";

    return [
      titulo,
      ev.getStartTime(),
      valido ? "SÍ" : "NO",
      nom || "",
      cli ? cli.nombre : "",
      filaMes || "",
      prefijo,
      motivo,
    ];
  });

  if (filas.length) hoja.getRange(2, 1, filas.length, 8).setValues(filas);
  alerta("Diagnóstico generado en la hoja '" + HOJA_DEBUG + "'.");
}

// ============================================================================
// CLIENTES
// ============================================================================
function _cargarClientes(ss, force) {
  const hoja = ss.getSheetByName(HOJA_CLIENTES);
  if (!hoja) return [];

  const token = hoja.getLastRow() + ":" + hoja.getLastColumn();
  if (!force && _cacheClientes && _cacheClientes.token === token) {
    return _cacheClientes.values;
  }

  const uf = hoja.getLastRow();
  if (uf < FILA_CLI_SHEET) return [];

  const nc = Math.max(COL_ALIAS, hoja.getLastColumn());
  const datos = hoja.getRange(FILA_CLI_SHEET, 1, uf - FILA_CLI_SHEET + 1, nc).getValues();
  const res = [];
  for (var i = 0; i < datos.length; i++) {
    const nom = datos[i][COL_NOMBRE - 1];
    if (!nom) continue;
    res.push({
      nombre: _texto(nom),
      alias: datos[i][COL_ALIAS - 1] ? _texto(datos[i][COL_ALIAS - 1]) : "",
    });
  }

  _cacheClientes = { token: token, values: res };
  return res;
}

function _cargarClientesConEstado(ss, colEstado, colPlan, colReal) {
  const hoja = ss.getSheetByName(HOJA_CLIENTES);
  if (!hoja) return [];

  const uf = hoja.getLastRow();
  if (uf < FILA_CLI_SHEET) return [];

  const nc = hoja.getLastColumn();
  const datos = hoja.getRange(FILA_CLI_SHEET, 1, uf - FILA_CLI_SHEET + 1, nc).getValues();
  const res = [];
  for (var i = 0; i < datos.length; i++) {
    const nom = datos[i][COL_NOMBRE - 1];
    if (!nom) continue;
    res.push({
      fila: FILA_CLI_SHEET + i,
      nombre: _texto(nom),
      alias: datos[i][COL_ALIAS - 1] ? _texto(datos[i][COL_ALIAS - 1]) : "",
      modalidad: datos[i][COL_MODALIDAD - 1] ? _texto(datos[i][COL_MODALIDAD - 1]) : "Presencial",
      precio: parseFloat(datos[i][COL_PRECIO - 1]) || 0,
      renovacion: datos[i][COL_RENOVACION - 1] ? _texto(datos[i][COL_RENOVACION - 1]) : "",
      estado: datos[i][colEstado - 1] ? _texto(datos[i][colEstado - 1]) : ESTADO_ACTIVO,
      planificadas: parseInt(datos[i][colPlan - 1], 10) || 0,
      realizadas: parseInt(datos[i][colReal - 1], 10) || 0,
    });
  }
  return res;
}

function _buscarCliente(clientes, nombreBuscado) {
  const buscado = _normalizar(nombreBuscado);
  if (!buscado) return null;

  for (var i = 0; i < clientes.length; i++) {
    if (clientes[i].alias && _normalizar(clientes[i].alias) === buscado) return clientes[i];
  }
  for (var j = 0; j < clientes.length; j++) {
    if (_normalizar(clientes[j].nombre) === buscado) return clientes[j];
  }
  for (var k = 0; k < clientes.length; k++) {
    const normalizado = _normalizar(clientes[k].nombre);
    if (buscado.length >= 4 && normalizado.length >= 4 && (buscado.includes(normalizado) || normalizado.includes(buscado))) {
      return clientes[k];
    }
  }
  return null;
}

function _crearNuevoCliente(ss, clientes, nombre) {
  const hojaCli = ss.getSheetByName(HOJA_CLIENTES);
  if (!hojaCli) return null;

  const nombreLimpio = _texto(nombre);
  const existente = _buscarCliente(clientes, nombreLimpio);
  if (existente) return existente;

  const colEstado = _asegurarColumnaClientes(hojaCli, CAB_ESTADO);
  const filaNew = hojaCli.getLastRow() + 1;
  const totalCols = hojaCli.getLastColumn();

  if (filaNew > FILA_CLI_SHEET) {
    hojaCli
      .getRange(filaNew - 1, 1, 1, totalCols)
      .copyFormatToRange(hojaCli, 1, totalCols, filaNew, filaNew);
  }

  const row = new Array(totalCols).fill("");
  row[COL_NOMBRE - 1] = nombreLimpio;
  row[COL_MODALIDAD - 1] = "Presencial";
  row[COL_PRECIO - 1] = 0;
  row[colEstado - 1] = ESTADO_ACTIVO;
  hojaCli.getRange(filaNew, 1, 1, totalCols).setValues([row]);

  MESES.forEach(function(m) {
    const hm = ss.getSheetByName(m);
    if (hm) _insertarClienteEnHojaMes(hm, nombreLimpio);
  });

  _cacheClientes = null;
  _invalidateSheetCache(HOJA_CLIENTES);

  const nuevo = { nombre: nombreLimpio, alias: "" };
  clientes.push(nuevo);
  return nuevo;
}

function _insertarClienteEnHojaMes(hojaMes, nombre) {
  const bloque = _localizarBloquePlanificadas(hojaMes);
  let fila;

  if (bloque) {
    hojaMes.insertRowsBefore(bloque.filaMarca, 1);
    fila = bloque.filaMarca;
  } else {
    fila = Math.max(_getUltimaFilaZonaReal(hojaMes) + 1, FILA_PRIMER_CLI);
  }

  const totalCols = hojaMes.getLastColumn();
  if (fila > FILA_PRIMER_CLI) {
    hojaMes
      .getRange(fila - 1, 1, 1, totalCols)
      .copyFormatToRange(hojaMes, 1, totalCols, fila, fila);
  }
  hojaMes.getRange(fila, COL_NOMBRE).setValue(nombre);
  if (totalCols > 1) {
    hojaMes.getRange(fila, 2, 1, totalCols - 1).clearContent();
  }

  _invalidateSheetCache(hojaMes.getSheetName());
}

function _registrarFilaNuevaEnDatosMes(hojaMes, datosMes, mapaFilas, nombre) {
  const fila = _buscarFilaClienteEnHojaMensual(hojaMes, nombre);
  if (!fila) return null;

  const totalCols = hojaMes.getLastColumn();
  while (datosMes.length < fila) {
    datosMes.push(new Array(totalCols).fill(""));
  }
  if (!datosMes[fila - 1]) {
    datosMes[fila - 1] = new Array(totalCols).fill("");
  }
  while (datosMes[fila - 1].length < totalCols) {
    datosMes[fila - 1].push("");
  }

  datosMes[fila - 1][COL_NOMBRE - 1] = nombre;
  mapaFilas[_normalizar(nombre)] = fila;
  return fila;
}

function _mapaFilasClientes(datos) {
  const mapa = {};
  for (var i = FILA_PRIMER_CLI - 1; i < datos.length; i++) {
    const nom = _texto((datos[i] || [])[0]);
    if (nom && !nom.toUpperCase().includes(MARCA_PLAN)) {
      mapa[_normalizar(nom)] = i + 1;
    }
  }
  return mapa;
}

// ============================================================================
// REPARAR / PREPARAR
// ============================================================================
function repararClientesEnMeses() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const hojaCli = ss.getSheetByName(HOJA_CLIENTES);
  if (!hojaCli) {
    alerta("No existe la hoja 'Clientes'.");
    return;
  }

  const clientes = _cargarClientes(ss, true);
  if (!clientes.length) {
    alerta("No hay clientes.");
    return;
  }

  let insertados = 0;
  MESES.forEach(function(m) {
    const hm = ss.getSheetByName(m);
    if (!hm) return;

    clientes.forEach(function(cli) {
      if (!_buscarFilaClienteEnHojaMensual(hm, cli.nombre)) {
        _insertarClienteEnHojaMes(hm, cli.nombre);
        insertados++;
      }
    });
    _asegurarColumnaResumenMes(hm, CAB_PLANIFICADAS);
    _asegurarColumnaResumenMes(hm, CAB_REALIZADAS);
  });

  _asegurarColumnaClientes(hojaCli, CAB_ESTADO);
  _asegurarColumnaClientes(hojaCli, CAB_PLANIFICADAS);
  _asegurarColumnaClientes(hojaCli, CAB_REALIZADAS);

  alerta("Reparación completada. Filas añadidas: " + insertados);
}

function prepararLogSync() {
  _asegurarHojaLog(SpreadsheetApp.getActiveSpreadsheet());
  alerta("LogSync lista.");
}

function crearTrigger() {
  ScriptApp.getProjectTriggers().forEach(function(t) {
    if (t.getHandlerFunction() === "sincronizarHoy") ScriptApp.deleteTrigger(t);
  });

  ScriptApp
    .newTrigger("sincronizarHoy")
    .timeBased()
    .everyDays(1)
    .atHour(23)
    .create();

  alerta("Trigger creado: sincronizarHoy se ejecutará cada noche a las 23:00.");
}

// ============================================================================
// BLOQUE PLANIFICADAS
// ============================================================================
function _reconstruirBloquePlanificadas(hojaMes) {
  const antigua = _localizarBloquePlanificadas(hojaMes);
  if (antigua) {
    const n = hojaMes.getLastRow() - antigua.filaMarca + 1;
    if (n > 0) hojaMes.deleteRows(antigua.filaMarca, n);
  }

  const ufr = _getUltimaFilaZonaReal(hojaMes);
  const fMarca = ufr + SEP_PLAN;
  const fDias = fMarca + 1;
  const fPri = fMarca + 2;

  hojaMes.getRange(fMarca, 1).setValue(MARCA_PLAN).setFontWeight("bold");
  _copiarFilaCabeceraDias(hojaMes, FILA_NUMEROS_DIA, fDias);

  const nombres = _leerNombresClientesEnHojaMes(hojaMes);
  nombres.forEach(function(nom, idx) {
    const fd = fPri + idx;
    hojaMes
      .getRange(FILA_PRIMER_CLI + idx, 1, 1, hojaMes.getLastColumn())
      .copyFormatToRange(hojaMes, 1, hojaMes.getLastColumn(), fd, fd);
    hojaMes.getRange(fd, COL_NOMBRE).setValue(nom);
    const nc = hojaMes.getLastColumn();
    if (nc > 1) hojaMes.getRange(fd, 2, 1, nc - 1).clearContent();
  });

  _invalidateSheetCache(hojaMes.getSheetName());
  return {
    filaMarca: fMarca,
    filaDias: fDias,
    filaPrimerCliente: fPri,
    filaUltimoCliente: fPri + nombres.length - 1,
  };
}

function _localizarBloquePlanificadas(hojaMes) {
  const datos = _getSheetData(hojaMes);
  for (var i = 0; i < datos.length; i++) {
    if (_texto((datos[i] || [])[0]).toUpperCase() === MARCA_PLAN) {
      return {
        filaMarca: i + 1,
        filaDias: i + 2,
        filaPrimerCliente: i + 3,
      };
    }
  }
  return null;
}

function _buscarFilaClienteEnBloquePlan(hojaMes, nombre, estructura) {
  if (estructura.filaUltimoCliente < estructura.filaPrimerCliente) return null;

  const n = estructura.filaUltimoCliente - estructura.filaPrimerCliente + 1;
  const vals = hojaMes.getRange(estructura.filaPrimerCliente, COL_NOMBRE, n, 1).getValues();
  const objetivo = _normalizar(nombre);
  for (var i = 0; i < vals.length; i++) {
    if (_normalizar(vals[i][0]) === objetivo) return estructura.filaPrimerCliente + i;
  }
  return null;
}

function _leerNombresClientesEnHojaMes(hojaMes) {
  const ufr = _getUltimaFilaZonaReal(hojaMes);
  if (ufr < FILA_PRIMER_CLI) return [];
  const vals = hojaMes.getRange(FILA_PRIMER_CLI, COL_NOMBRE, ufr - FILA_PRIMER_CLI + 1, 1).getValues();
  return vals.map(function(v) { return _texto(v[0]); }).filter(function(v) { return v; });
}

function _getUltimaFilaZonaReal(hojaMes) {
  const bloque = _localizarBloquePlanificadas(hojaMes);
  return bloque ? bloque.filaMarca - 1 : hojaMes.getLastRow();
}

function _buscarFilaClienteEnHojaMensual(hojaMes, nombre) {
  const ufr = _getUltimaFilaZonaReal(hojaMes);
  if (ufr < FILA_PRIMER_CLI) return null;

  const vals = hojaMes.getRange(FILA_PRIMER_CLI, COL_NOMBRE, ufr - FILA_PRIMER_CLI + 1, 1).getValues();
  const objetivo = _normalizar(nombre);
  for (var i = 0; i < vals.length; i++) {
    if (_normalizar(vals[i][0]) === objetivo) return FILA_PRIMER_CLI + i;
  }
  return null;
}

// ============================================================================
// LOG
// ============================================================================
function _asegurarHojaLog(ss) {
  let h = ss.getSheetByName(HOJA_LOG);
  if (!h) h = ss.insertSheet(HOJA_LOG);

  if (h.getLastRow() === 0) {
    h
      .getRange(1, 1, 1, 5)
      .setValues([["eventId", "fechaEvento", "cliente", "titulo", "syncAt"]])
      .setFontWeight("bold");
  }
  return h;
}

function _cargarIdsProcesados(hojaLog) {
  const mapa = {};
  const uf = hojaLog.getLastRow();
  if (uf < 2) return mapa;

  const vals = hojaLog.getRange(2, LOG_COL_EVENT_ID, uf - 1, 1).getValues();
  vals.forEach(function(r) {
    if (r[0]) mapa[r[0].toString()] = true;
  });
  return mapa;
}

function _registrarLogEventosBatch(hojaLog, filas) {
  if (!filas || !filas.length) return;
  const start = hojaLog.getLastRow() + 1;
  hojaLog.getRange(start, 1, filas.length, 5).setValues(filas);
}

function _getEventIdSeguro(ev) {
  try {
    return ev.getId();
  } catch (e) {
    return "";
  }
}

// ============================================================================
// COLUMNAS DE RESUMEN
// ============================================================================
function _asegurarColumnaResumenMes(hojaMes, titulo) {
  const nc = hojaMes.getLastColumn();
  const cab = hojaMes.getRange(FILA_NUMEROS_DIA, 1, 1, nc).getValues()[0];
  for (var i = 0; i < cab.length; i++) {
    if (_texto(cab[i]).toLowerCase() === titulo.toLowerCase()) return i + 1;
  }

  const nuevaCol = nc + 1;
  hojaMes.insertColumnAfter(nc);
  hojaMes.getRange(FILA_NUMEROS_DIA, nuevaCol).setValue(titulo);
  _invalidateSheetCache(hojaMes.getSheetName());
  return nuevaCol;
}

function _asegurarColumnaClientes(hojaCli, titulo) {
  const nc = hojaCli.getLastColumn();
  const cab = hojaCli.getRange(FILA_CAB_CLIENTES, 1, 1, nc).getValues()[0];
  for (var i = 0; i < cab.length; i++) {
    if (_texto(cab[i]).toLowerCase() === titulo.toLowerCase()) return i + 1;
  }

  const nuevaCol = nc + 1;
  hojaCli.insertColumnAfter(nc);
  hojaCli.getRange(FILA_CAB_CLIENTES, nuevaCol).setValue(titulo);
  _cacheClientes = null;
  _invalidateSheetCache(hojaCli.getSheetName());
  return nuevaCol;
}

function _rellenarEstadoPorDefecto(hojaCli, colEstado) {
  const uf = hojaCli.getLastRow();
  if (uf < FILA_CLI_SHEET) return;

  const r = hojaCli.getRange(FILA_CLI_SHEET, colEstado, uf - FILA_CLI_SHEET + 1, 1);
  const vals = r.getValues();
  let cambio = false;
  for (var i = 0; i < vals.length; i++) {
    if (!_texto(vals[i][0])) {
      vals[i][0] = ESTADO_ACTIVO;
      cambio = true;
    }
  }
  if (cambio) {
    r.setValues(vals);
    _invalidateSheetCache(hojaCli.getSheetName());
  }
}

function _contarPlanificadasPorCliente(eventos, clientes) {
  const mapa = {};
  eventos.forEach(function(ev) {
    const nom = _extraerNombreCliente(ev.getTitle());
    if (!nom) return;
    const cli = _buscarCliente(clientes, nom);
    if (!cli) return;
    const key = _normalizar(cli.nombre);
    mapa[key] = (mapa[key] || 0) + 1;
  });
  return mapa;
}

// ============================================================================
// UTILIDADES CORE
// ============================================================================
function _getCal() {
  const cals = CalendarApp.getCalendarsByName(NOMBRE_CAL);
  return (cals && cals.length) ? cals[0] : CalendarApp.getDefaultCalendar();
}

function _getRangoMesActual(f) {
  return _getRangoMes(f.getFullYear(), f.getMonth());
}

function _getRangoMes(a, m) {
  return {
    inicio: new Date(a, m, 1, 0, 0, 0, 0),
    fin: new Date(a, m + 1, 1, 0, 0, 0, 0),
  };
}

function _extraerNombreCliente(titulo) {
  const m = _parseTitulo(titulo);
  return m ? m.nombre : "";
}

function _esEventoValido(ev) {
  if (!ev || ev.isAllDayEvent()) return false;
  return _parseTitulo(_texto(ev.getTitle())) !== null;
}

function _getPrefijoDetectado(titulo) {
  const m = _parseTitulo(titulo);
  return m ? m.prefijo : "";
}

function _parseTitulo(titulo) {
  const m = _texto(titulo).match(/^\s*(sesion|sesi[oó]n)\s*([·•])\s*(.+?)\s*$/i);
  return m ? { prefijo: m[1] + " " + m[2], nombre: _texto(m[3]) } : null;
}

function _normalizar(v) {
  if (!v) return "";
  return v
    .toString()
    .toLowerCase()
    .trim()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ");
}

function _texto(v) {
  return (!v && v !== 0) ? "" : v.toString().trim();
}

function _formatoPct(n) {
  return (n * 100).toFixed(1) + "%";
}

function _buscarColDiaEnCabecera(cabDias, dia) {
  for (var i = 1; i < cabDias.length; i++) {
    if (parseInt(cabDias[i], 10) === dia) return i + 1;
  }
  return -1;
}

function _buscarColumnaDiaEnFila(hoja, filaDias, dia) {
  const vals = hoja.getRange(filaDias, 1, 1, hoja.getLastColumn()).getValues()[0];
  return _buscarColDiaEnCabecera(vals, dia);
}

function _copiarFilaCabeceraDias(hoja, filaOri, filaDest) {
  const nc = hoja.getLastColumn();
  const vals = hoja.getRange(filaOri, 1, 1, nc).getValues();
  hoja.getRange(filaDest, 1, 1, nc).setValues(vals);
}

function _getSheetData(hoja, force) {
  const nombre = hoja.getSheetName();
  const token = hoja.getLastRow() + ":" + hoja.getLastColumn();
  if (!force && _cacheDatosHojas[nombre] && _cacheDatosHojas[nombre].token === token) {
    return _cacheDatosHojas[nombre].values;
  }

  const lastRow = hoja.getLastRow();
  const lastCol = hoja.getLastColumn();
  const values = (lastRow > 0 && lastCol > 0)
    ? hoja.getRange(1, 1, lastRow, lastCol).getValues()
    : [];

  _cacheDatosHojas[nombre] = { token: token, values: values };
  return values;
}

function _invalidateSheetCache(nombre) {
  delete _cacheDatosHojas[nombre];
  if (nombre === HOJA_CLIENTES) _cacheClientes = null;
}

function alerta(msg) {
  SpreadsheetApp.getUi().alert(msg);
}

// ============================================================================
// DASHBOARD
// ============================================================================
function abrirDashboard() {
  const html = HtmlService.createHtmlOutput(_htmlDashboard())
    .setTitle("Dashboard — Entrena Segur@")
    .setWidth(1140)
    .setHeight(720);
  SpreadsheetApp.getUi().showModalDialog(html, "Dashboard — Entrena Segur@");
}

function _getDashboardData(mesSel) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const hojaCli = ss.getSheetByName(HOJA_CLIENTES);
  if (!hojaCli) {
    return { clientes: [], hojasMes: [], mesActivo: null, evolucion: [] };
  }

  const hojasMes = ss.getSheets().map(function(h) { return h.getName(); }).filter(function(n) {
    return MESES.indexOf(n) !== -1;
  });
  const mesActivo = mesSel || hojasMes[hojasMes.length - 1] || null;

  const colEstado = _asegurarColumnaClientes(hojaCli, CAB_ESTADO);
  const colPlan = _asegurarColumnaClientes(hojaCli, CAB_PLANIFICADAS);
  const colReal = _asegurarColumnaClientes(hojaCli, CAB_REALIZADAS);

  const datosCli = _getSheetData(hojaCli, true);
  const clientes = [];
  const precioMap = {};
  const modalMap = {};
  const renovMap = {};

  for (var i = FILA_CLI_SHEET - 1; i < datosCli.length; i++) {
    const row = datosCli[i] || [];
    const nom = _texto(row[COL_NOMBRE - 1]);
    if (!nom) continue;
    const key = _normalizar(nom);

    precioMap[key] = parseFloat(row[COL_PRECIO - 1]) || 0;
    modalMap[key] = _texto(row[COL_MODALIDAD - 1]) || "Presencial";
    renovMap[key] = _texto(row[COL_RENOVACION - 1]);

    clientes.push({
      nombre: nom,
      estado: _texto(row[colEstado - 1]) || ESTADO_ACTIVO,
      planificadas: parseInt(row[colPlan - 1], 10) || 0,
      realizadas: parseInt(row[colReal - 1], 10) || 0,
    });
  }

  const sesionesMes = {};
  const ingresoMes = {};
  if (mesActivo) {
    const hm = ss.getSheetByName(mesActivo);
    if (hm) {
      const datosMes = _getSheetData(hm, true);
      const ufr = _getUltimaFilaZonaReal(hm);
      const cabDias = datosMes[FILA_NUMEROS_DIA - 1] || [];

      for (var r = FILA_PRIMER_CLI - 1; r < ufr; r++) {
        const nom2 = _texto((datosMes[r] || [])[0]);
        if (!nom2) continue;
        const key2 = _normalizar(nom2);
        const ses = _sumarFilaConCabecera(datosMes[r] || [], cabDias);
        sesionesMes[key2] = ses;
        ingresoMes[key2] = Math.round(ses * (precioMap[key2] || 0) * 100) / 100;
      }
    }
  }

  const evolucion = hojasMes.map(function(mes) {
    const hm = ss.getSheetByName(mes);
    if (!hm) return { mes: mes.slice(0, 3), total: 0 };

    const datosMes = _getSheetData(hm, true);
    const ufr = _getUltimaFilaZonaReal(hm);
    const cabDias = datosMes[FILA_NUMEROS_DIA - 1] || [];

    let total = 0;
    for (var r = FILA_PRIMER_CLI - 1; r < ufr; r++) {
      const nom3 = _texto((datosMes[r] || [])[0]);
      if (!nom3) continue;
      const sesiones = _sumarFilaConCabecera(datosMes[r] || [], cabDias);
      total += sesiones * (precioMap[_normalizar(nom3)] || 0);
    }

    return { mes: mes.slice(0, 3), total: Math.round(total) };
  });

  const enriched = clientes.map(function(c) {
    const k = _normalizar(c.nombre);
    return {
      nombre: c.nombre,
      estado: c.estado,
      modalidad: modalMap[k] || "Presencial",
      precio: precioMap[k] || 0,
      renovacion: renovMap[k] || "",
      planificadas: c.planificadas,
      realizadas: c.realizadas,
      sesiones: sesionesMes[k] || 0,
      ingresoReal: ingresoMes[k] || 0,
      notas: "",
    };
  });

  return {
    clientes: enriched,
    hojasMes: hojasMes,
    mesActivo: mesActivo,
    evolucion: evolucion,
  };
}

function _htmlDashboard() {
  const css = `
*{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif}
body{background:#f0f0ed;color:#1A1A2E;padding:16px;font-size:13px}
.top{display:flex;align-items:center;justify-content:space-between;margin-bottom:16px;flex-wrap:wrap;gap:10px}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:8px;height:32px;background:#0F6E56;border-radius:4px}
.brand-text{font-size:17px;font-weight:700;color:#0F6E56;letter-spacing:-.3px}
.brand-mes{font-size:11px;color:#888780;margin-top:1px}
.ctrl{display:flex;gap:6px;flex-wrap:wrap}
select,input{font-size:11px;padding:6px 10px;border-radius:8px;border:1px solid #D3D1C7;background:#fff;color:#1A1A2E;outline:none}
select:focus,input:focus{border-color:#0F6E56}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px}
.metric{background:#fff;border-radius:12px;padding:14px 16px;border:1px solid #E8E6DE;position:relative;overflow:hidden}
.metric::before{content:"";position:absolute;top:0;left:0;width:3px;height:100%;background:#0F6E56;border-radius:3px 0 0 3px}
.metric.warn::before{background:#EF9F27}
.metric.danger::before{background:#E24B4A}
.ml{font-size:10px;color:#888780;text-transform:uppercase;letter-spacing:.05em;margin-bottom:6px}
.mv{font-size:24px;font-weight:700;color:#1A1A2E;line-height:1;letter-spacing:-.5px}
.ms{font-size:11px;color:#888780;margin-top:4px}
.ms.up{color:#0F6E56;font-weight:500}.ms.warn{color:#854F0B}.ms.red{color:#A32D2D}
.grid2{display:grid;grid-template-columns:1.5fr 1fr;gap:12px;margin-bottom:12px}
.grid2b{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px}
.card{background:#fff;border-radius:12px;padding:16px;border:1px solid #E8E6DE}
.ct{font-size:10px;font-weight:700;color:#888780;text-transform:uppercase;letter-spacing:.06em;margin-bottom:12px;display:flex;align-items:center;gap:6px}
.ct-dot{width:6px;height:6px;border-radius:50%;background:#0F6E56;flex-shrink:0}
.cw{position:relative;width:100%}
.leg{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:10px;font-size:11px;color:#5F5E5A}
.leg span{display:flex;align-items:center;gap:4px}
.ld{width:9px;height:9px;border-radius:3px;flex-shrink:0}
table{width:100%;border-collapse:collapse;font-size:11px}
th{text-align:left;padding:6px 8px;font-size:9px;font-weight:700;color:#888780;text-transform:uppercase;letter-spacing:.04em;border-bottom:1.5px solid #E8E6DE;background:#FAFAF8}
td{padding:8px 8px;border-bottom:1px solid #F3F1EC;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:0}
tr:last-child td{border-bottom:none}
tr:hover td{background:#F8F7F4}
.pill{display:inline-flex;align-items:center;font-size:9px;font-weight:700;padding:3px 9px;border-radius:20px;letter-spacing:.02em}
.pA{background:#E1F5EE;color:#085041}.pR{background:#FAEEDA;color:#633806}
.pP{background:#F1EFE8;color:#444441}.pL{background:#E6F1FB;color:#0C447C}.pB{background:#FCEBEB;color:#791F1F}
.bb{background:#E8E6DE;border-radius:4px;height:6px;margin-top:4px;overflow:hidden}
.bf{height:100%;border-radius:4px;transition:width .3s}
.ar{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid #F3F1EC;align-items:flex-start}
.ar:last-child{border-bottom:none}
.ad{width:8px;height:8px;border-radius:50%;flex-shrink:0;margin-top:3px}
.dw{background:#EF9F27}.dok{background:#0F6E56}.di{background:#378ADD}.dr{background:#E24B4A}
.at{font-size:11px;color:#5F5E5A;line-height:1.5}
.at b{color:#1A1A2E;font-weight:600}
.rank-row{padding:6px 0;border-bottom:1px solid #F3F1EC}
.rank-row:last-child{border-bottom:none}
.rank-top{display:flex;justify-content:space-between;font-size:11px;margin-bottom:3px}
.rank-nom{font-weight:600;color:#1A1A2E}
.rank-val{color:#0F6E56;font-weight:700}
.loading{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:60px;gap:12px;color:#888780}
.spinner{width:28px;height:28px;border:3px solid #E1F5EE;border-top-color:#0F6E56;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}`;

  const body = `
<div class="top">
  <div class="brand">
    <div class="logo"></div>
    <div><div class="brand-text">Entrena Segur@</div><div class="brand-mes" id="mlbl">cargando...</div></div>
  </div>
  <div class="ctrl">
    <select id="smes" onchange="cargar()"></select>
    <select id="smod" onchange="filtrar()">
      <option value="">Todas las modalidades</option>
      <option value="Presencial">Presencial</option>
      <option value="Tenis">Tenis</option>
      <option value="Grupo">Grupo</option>
      <option value="Domicilio">Domicilio</option>
    </select>
    <select id="sest" onchange="filtrar()">
      <option value="">Todos los estados</option>
      <option value="Activo">Activos</option>
      <option value="Renovar">Renovar</option>
      <option value="Pausado">Pausados</option>
      <option value="Baja">Baja</option>
    </select>
    <input id="sbuscar" placeholder="Buscar cliente..." style="width:140px" oninput="filtrar()">
  </div>
</div>
<div id="loading" class="loading"><div class="spinner"></div><span>Leyendo tu Sheet...</span></div>
<div id="app" style="display:none">
  <div class="metrics" id="metrics"></div>
  <div class="grid2">
    <div class="card">
      <div class="ct"><div class="ct-dot"></div>Ingresos reales por cliente — <span id="mchart" style="color:#0F6E56;margin-left:4px"></span></div>
      <div class="leg" id="lbar"></div>
      <div class="cw" style="height:230px"><canvas id="cBar"></canvas></div>
    </div>
    <div class="card">
      <div class="ct"><div class="ct-dot"></div>Evolución mensual (€ real)</div>
      <div class="cw" style="height:230px"><canvas id="cLine"></canvas></div>
    </div>
  </div>
  <div class="grid2b">
    <div class="card">
      <div class="ct"><div class="ct-dot"></div>Distribución por modalidad</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;align-items:center">
        <div class="cw" style="height:150px"><canvas id="cDona"></canvas></div>
        <div class="leg" id="ldona" style="flex-direction:column;gap:6px"></div>
      </div>
    </div>
    <div class="card">
      <div class="ct"><div class="ct-dot"></div>Ranking — sesiones este mes</div>
      <div id="ranking"></div>
    </div>
  </div>
  <div class="card" style="margin-bottom:12px">
    <div class="ct"><div class="ct-dot" style="background:#E24B4A"></div>Alertas activas</div>
    <div id="alertas" style="display:grid;grid-template-columns:1fr 1fr;gap:0 20px"></div>
  </div>
  <div class="card">
    <div class="ct"><div class="ct-dot"></div>Detalle completo de clientes</div>
    <div style="overflow-x:auto">
    <table>
      <colgroup>
        <col style="width:20%"><col style="width:10%"><col style="width:7%">
        <col style="width:7%"><col style="width:7%"><col style="width:9%">
        <col style="width:9%"><col style="width:9%"><col style="width:10%"><col style="width:12%">
      </colgroup>
      <thead><tr>
        <th>Cliente</th><th>Modalidad</th><th>€/ses</th>
        <th>Plan.</th><th>Ses.</th><th>€ real mes</th>
        <th>Estado</th><th>Cumpl.</th><th>Renovación</th><th>Notas</th>
      </tr></thead>
      <tbody id="tabla"></tbody>
    </table></div>
  </div>
</div>`;

  const js = `
var TODO=[],EVO=[],MA="",bC,lC,dC;
var COL={Presencial:"#0F6E56",Tenis:"#378ADD",Grupo:"#EF9F27",Domicilio:"#D85A30"};
var PILL={Activo:"pA",Renovar:"pR",Pausado:"pP",Lead:"pL",Baja:"pB"};
function fmt(n){return Math.round(n).toLocaleString("es-ES")+"€";}
function fmtP(n){return Math.round(n)+"%";}

function cargar(){
  var mes=document.getElementById("smes").value||null;
  google.script.run
    .withSuccessHandler(function(d){
      document.getElementById("loading").style.display="none";
      document.getElementById("app").style.display="block";
      var sel=document.getElementById("smes");
      if(!sel.options.length){
        d.hojasMes.forEach(function(h){
          var o=document.createElement("option");
          o.value=h;o.text=h;if(h===d.mesActivo)o.selected=true;sel.appendChild(o);
        });
      }
      MA=d.mesActivo||"";
      document.getElementById("mlbl").textContent=MA;
      document.getElementById("mchart").textContent=MA;
      TODO=d.clientes;EVO=d.evolucion;
      renderEvo();filtrar();
    })
    .withFailureHandler(function(e){
      document.getElementById("loading").innerHTML="<span style='color:#E24B4A'>Error: "+e.message+"</span>";
    })
    ._getDashboardData(mes);
}

function filtrar(){
  var mod=document.getElementById("smod").value;
  var est=document.getElementById("sest").value;
  var q=document.getElementById("sbuscar").value.toLowerCase();
  render(TODO.filter(function(c){
    return(!mod||c.modalidad===mod)&&(!est||c.estado===est)&&(!q||c.nombre.toLowerCase().includes(q));
  }));
}

function render(data){
  var act=data.filter(function(c){return c.estado==="Activo";}).length;
  var tReal=data.reduce(function(s,c){return s+c.ingresoReal;},0);
  var tSes=data.reduce(function(s,c){return s+c.sesiones;},0);
  var tPlan=data.reduce(function(s,c){return s+c.planificadas;},0);
  var conS=data.filter(function(c){return c.sesiones>0;});
  var med=conS.length?tReal/conS.length:0;
  var ren=TODO.filter(function(c){return c.estado==="Renovar";}).length;
  var cum=tPlan>0?Math.round(tSes/tPlan*100):0;
  var cumClass=cum>=80?"up":cum>=50?"warn":"red";

  document.getElementById("metrics").innerHTML=
    '<div class="metric"><div class="ml">Ingresos reales</div><div class="mv">'+fmt(tReal)+'</div><div class="ms">'+tSes+' sesiones · '+MA+'</div></div>'+
    '<div class="metric"><div class="ml">Sesiones planificadas</div><div class="mv">'+tPlan+'</div><div class="ms '+cumClass+'">'+cum+'% completado</div></div>'+
    '<div class="metric"><div class="ml">Clientes activos</div><div class="mv">'+act+'</div><div class="ms">'+data.length+' en filtro · '+TODO.length+' total</div></div>'+
    '<div class="metric '+(ren>0?"warn":"")+'"><div class="ml">Media ingreso/cliente</div><div class="mv">'+fmt(med)+'</div><div class="ms '+(ren>0?"warn":"up")+'">'+(ren>0?ren+" renovaciones pendientes":"Renovaciones al día")+'</div></div>';

  var s=data.filter(function(c){return c.ingresoReal>0;}).sort(function(a,b){return b.ingresoReal-a.ingresoReal;});
  document.getElementById("lbar").innerHTML=Object.entries(COL).map(function(e){
    return '<span><span class="ld" style="background:'+e[1]+'"></span>'+e[0]+'</span>';
  }).join("");
  if(bC)bC.destroy();
  bC=new Chart(document.getElementById("cBar"),{type:"bar",
    data:{labels:s.map(function(c){return c.nombre.length>15?c.nombre.slice(0,13)+"…":c.nombre;}),
          datasets:[{data:s.map(function(c){return Math.round(c.ingresoReal);}),
            backgroundColor:s.map(function(c){return COL[c.modalidad]||"#888";}),
            borderRadius:6,borderSkipped:false}]},
    options:{responsive:true,maintainAspectRatio:false,
      plugins:{legend:{display:false},tooltip:{callbacks:{label:function(ctx){return" "+fmt(ctx.raw);}}}},
      scales:{x:{ticks:{font:{size:9},color:"#888780",maxRotation:40,autoSkip:false},grid:{display:false},border:{display:false}},
              y:{ticks:{font:{size:9},color:"#888780",callback:function(v){return v+"€";}},grid:{color:"rgba(0,0,0,0.04)"},border:{display:false}}}}});

  var mod2={};
  data.forEach(function(c){if(c.ingresoReal>0)mod2[c.modalidad]=(mod2[c.modalidad]||0)+c.ingresoReal;});
  var dL=Object.keys(mod2),dV=Object.values(mod2).map(Math.round),dC2=dL.map(function(m){return COL[m]||"#888";});
  document.getElementById("ldona").innerHTML=dL.map(function(l,i){
    return '<span><span class="ld" style="background:'+dC2[i]+'"></span><span style="font-size:11px;color:#5F5E5A">'+l+' <b style="color:#1A1A2E">'+fmt(dV[i])+'</b></span></span>';
  }).join("");
  if(dC)dC.destroy();
  dC=new Chart(document.getElementById("cDona"),{type:"doughnut",
    data:{labels:dL,datasets:[{data:dV,backgroundColor:dC2,borderWidth:3,borderColor:"#fff",hoverBorderColor:"#fff"}]},
    options:{responsive:true,maintainAspectRatio:false,cutout:"68%",
      plugins:{legend:{display:false},tooltip:{callbacks:{label:function(ctx){return" "+ctx.label+": "+fmt(ctx.raw);}}}}}});

  var rk=TODO.filter(function(c){return c.sesiones>0;}).sort(function(a,b){return b.sesiones-a.sesiones;}).slice(0,6);
  var maxSes=rk[0]?rk[0].sesiones:1;
  document.getElementById("ranking").innerHTML=rk.map(function(c,i){
    return '<div class="rank-row">'+
      '<div class="rank-top">'+
        '<span class="rank-nom">'+(i===0?"🥇 ":"")+c.nombre.slice(0,22)+'</span>'+
        '<span class="rank-val">'+c.sesiones+' ses · '+fmt(c.ingresoReal)+'</span>'+
      '</div>'+
      '<div class="bb"><div class="bf" style="width:'+Math.round(c.sesiones/maxSes*100)+'%;background:'+(COL[c.modalidad]||"#0F6E56")+'"></div></div>'+
      '</div>';
  }).join("");

  var al=[];
  TODO.filter(function(c){return c.estado==="Renovar";}).forEach(function(c){al.push({d:"dw",t:"<b>"+c.nombre+"</b> — renovación "+c.renovacion+". Contactar esta semana."});});
  TODO.filter(function(c){return c.estado==="Activo"&&c.planificadas>0&&c.sesiones===0;}).forEach(function(c){al.push({d:"dr",t:"<b>"+c.nombre+"</b> — "+c.planificadas+" ses. planificadas sin realizar."});});
  TODO.filter(function(c){return c.estado==="Lead";}).forEach(function(c){al.push({d:"di",t:"<b>"+c.nombre+"</b> — lead pendiente de conversión."});});
  TODO.filter(function(c){return c.sesiones>0&&c.planificadas>0&&c.sesiones>=c.planificadas;}).forEach(function(c){al.push({d:"dok",t:"<b>"+c.nombre+"</b> — mes completado. Candidato a referido."});});
  document.getElementById("alertas").innerHTML=al.slice(0,8).map(function(a){
    return '<div class="ar"><div class="ad '+a.d+'"></div><div class="at">'+a.t+'</div></div>';
  }).join("")||'<div class="at" style="padding:8px 0;color:#888780;grid-column:1/-1">Sin alertas activas. Todo en orden.</div>';

  document.getElementById("tabla").innerHTML=data.map(function(c){
    var pct=c.planificadas>0?Math.min(Math.round(c.sesiones/c.planificadas*100),200):0;
    var bc=pct>=80?"#0F6E56":pct>=50?"#EF9F27":"#E24B4A";
    var pc=PILL[c.estado]||"pA";
    return "<tr>"+
      '<td style="font-weight:600" title="'+c.nombre+'">'+c.nombre.slice(0,22)+"</td>"+
      '<td style="color:'+(COL[c.modalidad]||"#888")+';font-weight:600">'+c.modalidad+"</td>"+
      "<td>"+(c.precio%1===0?c.precio:c.precio.toFixed(1))+"€</td>"+
      '<td style="text-align:center;color:#888780">'+c.planificadas+"</td>"+
      '<td style="text-align:center;font-weight:700">'+(c.sesiones||"—")+"</td>"+
      '<td style="font-weight:700;color:#0F6E56">'+(c.ingresoReal>0?fmt(c.ingresoReal):"—")+"</td>"+
      '<td><span class="pill '+pc+'">'+c.estado+"</span></td>'+
      "<td>"+(c.sesiones>0?'<span style="font-size:10px;color:#888780">'+fmtP(pct)+'</span><div class="bb"><div class="bf" style="width:'+Math.min(pct,100)+'%;background:'+bc+'"></div></div>':"—")+"</td>"+
      '<td style="font-size:10px;color:'+(c.renovacion?"#854F0B":"#888780")+'">'+(c.renovacion||"—")+"</td>"+
      '<td style="color:#888780;font-size:10px">'+(c.notas?c.notas.slice(0,18)+"…":"")+"</td>"+
      "</tr>";
  }).join("");
}

function renderEvo(){
  if(lC)lC.destroy();
  lC=new Chart(document.getElementById("cLine"),{type:"line",
    data:{labels:EVO.map(function(e){return e.mes;}),
          datasets:[{data:EVO.map(function(e){return e.total;}),
            borderColor:"#0F6E56",backgroundColor:"rgba(15,110,86,0.06)",
            borderWidth:2.5,pointRadius:4,pointBackgroundColor:"#fff",
            pointBorderColor:"#0F6E56",pointBorderWidth:2,
            fill:true,tension:0.4}]},
    options:{responsive:true,maintainAspectRatio:false,
      plugins:{legend:{display:false},tooltip:{callbacks:{label:function(ctx){return" "+fmt(ctx.raw);}}}},
      scales:{x:{ticks:{font:{size:9},color:"#888780"},grid:{display:false},border:{display:false}},
              y:{ticks:{font:{size:9},color:"#888780",callback:function(v){return v+"€";}},
                 grid:{color:"rgba(0,0,0,0.04)"},border:{display:false}}}}});
}
cargar();`;

  return "<!DOCTYPE html><html><head><meta charset='utf-8'><style>" + css + "</style></head><body>" + body + "<script src='https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js'><\/script><script>" + js + "<\/script></body></html>";
}
