/* Plantilla de la factura de venta y del recibo de abono de DM.
   La renderiza un WebView oculto (facturas/impresora.py) que llama a
   window.__render_factura(datos). Editar a mano. */
(function () {
  "use strict";

  // La hoja carta tiene sitio para 20 filas de productos. Hasta 24 se aprietan
  // para no mandar 3 ítems solos a otra hoja; de ahí en adelante se pagina.
  var FILAS_POR_HOJA = 20;
  var MAX_COMPRIMIDO = 24;
  var ALTO_TABLA_CM = 9.2;

  var FUENTE = '"Segoe UI", "Helvetica Neue", Arial, sans-serif';
  var ANCHO_NOMBRE = 200;
  var ANCHO_DESC = 100;
  var ESCALONES = [
    { clase: "", px: 11.333, esp: 0 },
    { clase: " largo", px: 9.333, esp: -0.01 },
    { clase: " muy-largo", px: 8, esp: -0.02 },
  ];

  function esc(v) {
    return String(v === null || v === undefined ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function moneda(v) {
    return Math.round(Number(v) || 0).toLocaleString("es-CO");
  }

  function repartirEnHojas(items) {
    if (items.length <= MAX_COMPRIMIDO) return [items];
    var hojas = [];
    for (var i = 0; i < items.length; i += FILAS_POR_HOJA) {
      hojas.push(items.slice(i, i + FILAS_POR_HOJA));
    }
    return hojas;
  }

  // Un nombre largo se corta a media palabra: la celda va en una sola línea con
  // altura fija (el reparto en hojas depende de ella). Lo que se ajusta es la
  // letra, y el escalón se decide MIDIENDO el texto (no contando letras: en la
  // columna caben 33 emes pero 49 aes).
  var _medidor = null;
  function anchoTexto(texto, e) {
    if (!_medidor) _medidor = document.createElement("canvas").getContext("2d");
    _medidor.font = e.px + "px " + FUENTE;
    return _medidor.measureText(texto).width + texto.length * e.px * e.esp;
  }
  function claseTextoLargo(texto, ancho) {
    var t = texto || "";
    if (!t) return "";
    for (var i = 0; i < ESCALONES.length; i++) {
      if (anchoTexto(t, ESCALONES[i]) <= ancho) return ESCALONES[i].clase;
    }
    return " muy-largo";
  }

  // ---------------------------------------------------------------- piezas

  var SVG_PIN = '<svg width="8" height="10" viewBox="0 0 24 30" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 18 12 18s12-9 12-18C24 5.4 18.6 0 12 0zm0 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8z"/></svg>';
  var SVG_TEL = '<svg width="9" height="9" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.3 1.2.4 2.5.6 3.8.6.6 0 1 .5 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1z"/></svg>';

  function deco() {
    return '<div class="f-deco f-deco-tl"></div>' +
           '<div class="f-deco f-deco-tl2"></div>' +
           '<div class="f-deco f-deco-b"></div>' +
           '<img class="f-deco f-watermark" src="' + window.FACTURA_EMBLEMA_DATAURI + '" alt="">';
  }

  function contacto(e) {
    var loc = [e.ciudad, e.direccion].filter(Boolean).join(" · ");
    var tel = (e.telefonos || []).filter(Boolean).join("   ");
    var h = "";
    if (loc) h += '<div class="l">' + SVG_PIN + "<span>" + esc(loc) + "</span></div>";
    if (tel) h += '<div class="l">' + SVG_TEL + "<span><b>" + esc(tel) + "</b></span></div>";
    if (e.nit) h += '<div class="l"><span>NIT&nbsp;<b>' + esc(e.nit) + "</b></span></div>";
    return h;
  }

  function membrete(datos, titulo) {
    var e = datos.empresa;
    return '' +
      '<div class="f-enc">' +
        '<div><img class="f-logo" src="' + window.FACTURA_LOGO_DATAURI + '" alt="DM"></div>' +
        '<div class="f-empresa">' +
          '<div class="nombre">' + esc(e.nombre) + "</div>" +
          (e.lema ? '<div class="lema">' + esc(e.lema) + "</div>" : "") +
          '<div class="contacto">' + contacto(e) + "</div>" +
        "</div>" +
        '<div class="f-panel">' +
          '<div class="cab">' + esc(titulo) + "</div>" +
          '<div class="num">' + esc(datos.consecutivo) + "</div>" +
          '<div class="fecha"><span class="r">Fecha de emisión</span>' +
            esc(datos.fecha.dia) + "/" + esc(datos.fecha.mes) + "/" + esc(datos.fecha.anio) +
          "</div>" +
        "</div>" +
      "</div>" +
      '<div class="f-regla"></div>';
  }

  function bloqueCliente(c) {
    function campo(lbl, val, cls) {
      return '<div class="f-campo ' + (cls || "") + '"><label>' + lbl +
             '</label><span class="v">' + esc(val) + "</span></div>";
    }
    return '<div class="f-cliente">' +
      campo("Cliente", c.nombre, "dbl") +
      campo("Documento", c.documento) +
      campo("Teléfono", c.telefono) +
      campo("Ciudad", c.ciudad) +
      campo("Barrio", c.barrio) +
      campo("Dirección", c.direccion, "ancho") +
      "</div>";
  }

  function transaccion(datos, etiquetaVendedor) {
    return '<div class="f-transaccion">' +
      '<div class="t"><label>' + etiquetaVendedor + '</label><span class="v">' + esc(datos.vendedor) + "</span></div>" +
      '<div class="t"><label>Forma de pago</label><span class="v">' + esc(datos.forma_pago) + "</span></div>" +
      "</div>";
  }

  function firmaYLegal(datos) {
    var e = datos.empresa;
    return '<div class="f-pie">' +
      '<div class="f-firma"><div class="linea"></div>' +
        '<div class="r">' + esc(datos.rotulo_firma || "Firma del cliente") + "</div></div>" +
      '<div class="f-legal">' + (e.legal || []).map(function (t) { return "<div>" + esc(t) + "</div>"; }).join("") + "</div>" +
    "</div>";
  }

  // ---------------------------------------------------------------- factura

  function tablaItems(itemsHoja, filasVisibles) {
    var filas = "";
    for (var i = 0; i < filasVisibles; i++) {
      var it = itemsHoja[i];
      filas += it
        ? '<tr>' +
            "<td>" + esc(it.codigo) + "</td>" +
            '<td class="nombre' + claseTextoLargo(it.nombre, ANCHO_NOMBRE) + '"><span>' + esc(it.nombre) + "</span></td>" +
            '<td class="desc' + claseTextoLargo(it.descripcion, ANCHO_DESC) + '"><span>' + esc(it.descripcion) + "</span></td>" +
            "<td>" + esc(it.cantidad) + "</td>" +
            '<td class="der">' + moneda(it.precio_unitario) + "</td>" +
            '<td class="der">' + moneda(it.total) + "</td>" +
          "</tr>"
        : '<tr class="vacia"><td></td><td></td><td></td><td></td><td></td><td></td></tr>';
    }
    return '<table class="f-items">' +
      '<colgroup>' +
        '<col style="width:11%"><col style="width:30%"><col style="width:16%">' +
        '<col style="width:9%"><col style="width:17%"><col style="width:17%">' +
      '</colgroup>' +
      '<thead><tr>' +
        "<th>Código</th><th>Producto</th><th>Descripción</th>" +
        "<th>Cant.</th><th>Vr. unitario</th><th>Total</th>" +
      "</tr></thead>" +
      "<tbody>" + filas + "</tbody></table>";
  }

  function cierreFactura(datos) {
    var monto = datos.items.length ? "$ " + moneda(datos.total) : "";
    return '<div class="f-cierre">' +
      '<div class="f-letras"><label>Son</label><span class="v">' + esc(datos.total_letras) + "</span></div>" +
      '<div class="f-totales">' +
        '<div class="fila"><span class="k">Productos</span><span class="val">' + datos.items.length + "</span></div>" +
        '<div class="fila total"><span class="k">Total a pagar</span><span class="val">' + monto + "</span></div>" +
      "</div>" +
    "</div>";
  }

  function hojaFactura(datos, itemsHoja, indice, totalHojas) {
    var esUltima = indice === totalHojas - 1;
    var filasVisibles =
      totalHojas === 1 && itemsHoja.length > FILAS_POR_HOJA
        ? itemsHoja.length : FILAS_POR_HOJA;
    var altoFila = (ALTO_TABLA_CM / filasVisibles).toFixed(3);

    var pie = esUltima
      ? cierreFactura(datos) + firmaYLegal(datos)
      : '<div class="f-continua">Continúa en la hoja siguiente…</div>';
    var pag = totalHojas > 1
      ? '<div class="f-paginacion">Hoja ' + (indice + 1) + " de " + totalHojas + "</div>" : "";

    return '<div class="factura-hoja" style="--alto-fila: ' + altoFila + 'cm">' +
      deco() +
      '<div class="f-contenido">' +
        membrete(datos, datos.titulo_numero || "Factura de venta No.") +
        bloqueCliente(datos.cliente) +
        transaccion(datos, "Vendedor") +
        tablaItems(itemsHoja, filasVisibles) +
        pie + pag +
      "</div></div>";
  }

  // ----------------------------------------------------------------- abono

  var ABONO_FILAS = 6;

  function tablaAbono(abonos) {
    var filas = "";
    for (var i = 0; i < ABONO_FILAS; i++) {
      var a = abonos[i];
      filas += a
        ? '<tr>' +
            "<td>" + esc(a.factura_numero) + "</td>" +
            "<td>" + esc(a.factura_fecha) + "</td>" +
            '<td class="concepto">' + esc(a.concepto) + "</td>" +
            '<td class="der">' + moneda(a.valor) + "</td>" +
            '<td class="der">' + moneda(a.pendiente) + "</td>" +
          "</tr>"
        : '<tr class="vacia"><td></td><td></td><td></td><td></td><td></td></tr>';
    }
    return '<table class="f-items f-abono">' +
      '<colgroup><col style="width:16%"><col style="width:16%"><col style="width:34%">' +
      '<col style="width:17%"><col style="width:17%"></colgroup>' +
      '<thead>' +
        '<tr class="grupos"><th colspan="3">Factura abonada</th><th colspan="2">Detalle del abono</th></tr>' +
        "<tr><th>N.º</th><th>Fecha</th><th>Concepto</th><th>Abono</th><th>Saldo</th></tr>" +
      "</thead><tbody>" + filas + "</tbody></table>";
  }

  function hojaAbono(datos) {
    return '<div class="factura-hoja" style="--alto-fila: 0.56cm">' +
      deco() +
      '<div class="f-contenido">' +
        membrete(datos, datos.titulo_numero || "Recibo de abono No.") +
        bloqueCliente(datos.cliente) +
        transaccion(datos, "Recibió") +
        tablaAbono(datos.abonos || []) +
        '<div class="f-cierre">' +
          '<div class="f-letras"><label>Son</label><span class="v">' + esc(datos.total_letras) + "</span></div>" +
          '<div class="f-totales">' +
            '<div class="fila"><span class="k">Total abonado</span><span class="val">$ ' + moneda(datos.total_abonado) + "</span></div>" +
            '<div class="fila total"><span class="k">Deuda pendiente</span><span class="val">$ ' + moneda(datos.deuda_pendiente) + "</span></div>" +
          "</div>" +
        "</div>" +
        firmaYLegal(datos) +
      "</div></div>";
  }

  // ---------------------------------------------------- punto de entrada

  window.__render_factura = function (datos) {
    var cont = document.getElementById("area");
    if (datos.tipo_documento === "abono") {
      cont.innerHTML = hojaAbono(datos);
      return;
    }
    var hojas = repartirEnHojas(datos.items);
    cont.innerHTML = hojas.map(function (items, i) {
      return hojaFactura(datos, items, i, hojas.length);
    }).join("");
  };
})();
