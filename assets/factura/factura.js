/* GENERADO por scripts/extraer_plantilla_factura.py — no editar a mano. */
(function () {
  "use strict";

    // ---------- Factura de venta ----------
    // La hoja carta tiene sitio para 20 filas. Hasta 24 productos se comprimen las
    // filas para no mandar 3 items solos a una segunda hoja; de ahi en adelante se pagina.
    const FACTURA_FILAS_POR_HOJA = 20;
    const FACTURA_MAX_COMPRIMIDO = 24;
    const FACTURA_ALTO_TABLA_CM = 9.2; // 20 filas x 0.46cm

    function esc(valor) {
        return String(valor === null || valor === undefined ? "" : valor)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    // Sin simbolo: en la tabla los valores van pelados y el $ solo va en el total.
    function moneda(valor) {
        return Math.round(Number(valor) || 0).toLocaleString("es-CO");
    }

    function repartirEnHojas(items) {
        if (items.length <= FACTURA_MAX_COMPRIMIDO) return [items];
        const hojas = [];
        for (let i = 0; i < items.length; i += FACTURA_FILAS_POR_HOJA) {
            hojas.push(items.slice(i, i + FACTURA_FILAS_POR_HOJA));
        }
        return hojas;
    }

    // Un nombre largo se cortaba a media palabra: la celda va en una sola línea
    // y con la altura de fila fija, así que lo que sobraba desaparecía sin
    // aviso. La fila no puede crecer sin romper el reparto en hojas, de modo
    // que lo que se ajusta es la letra: cuanto más largo el texto, más pequeña.
    //
    // El escalón se decide MIDIENDO el texto, no contando sus letras. Contarlas
    // dejaba fuera a las mayúsculas: en la columna del nombre caben 33 emes pero
    // 49 aes, así que un nombre en mayúscula sostenida se salía de la celda sin
    // llegar nunca al número de caracteres que disparaba el encogido. Midiendo,
    // el mismo criterio vale para mayúsculas, minúsculas, números y símbolos.
    //
    // Los anchos son fijos porque la hoja lo es: medidos sobre la plantilla ya
    // renderizada, descontando el relleno de la celda.
    const ANCHO_CELDA_NOMBRE = 188;
    const ANCHO_CELDA_DESC = 98;
    const FUENTE_FACTURA = 'Arial, "Segoe UI", sans-serif';

    // Cada escalón con su tamaño y el espaciado que le pone el CSS. El espaciado
    // negativo aprieta las letras, así que cuenta para saber si cabe.
    const ESCALONES_TEXTO = [
        { clase: "", px: 10.6667, espaciado: 0 },
        { clase: " largo", px: 8.8, espaciado: -0.01 },
        { clase: " muy-largo", px: 7.4667, espaciado: -0.02 },
    ];

    let _medidorFactura = null;

    function anchoTextoFactura(texto, escalon) {
        if (!_medidorFactura) {
            _medidorFactura = document.createElement("canvas").getContext("2d");
        }
        _medidorFactura.font = `${escalon.px}px ${FUENTE_FACTURA}`;
        const medido = _medidorFactura.measureText(texto).width;
        return medido + texto.length * escalon.px * escalon.espaciado;
    }

    function claseTextoLargo(texto, ancho) {
        const contenido = texto || "";
        if (!contenido) return "";
        const disponible = ancho || ANCHO_CELDA_NOMBRE;
        for (const escalon of ESCALONES_TEXTO) {
            // El último ya reparte en dos renglones: ahí cabe el doble y no hay
            // escalón más pequeño al que bajar.
            if (anchoTextoFactura(contenido, escalon) <= disponible) return escalon.clase;
        }
        return " muy-largo";
    }

    function filasFactura(items, filasVisibles) {
        let html = "";
        for (let i = 0; i < filasVisibles; i++) {
            const it = items[i];
            html += it
                ? `<tr>
                       <td>${esc(it.codigo)}</td>
                       <td class="nombre${claseTextoLargo(it.nombre, ANCHO_CELDA_NOMBRE)}"><span>${esc(it.nombre)}</span></td>
                       <td class="desc${claseTextoLargo(it.descripcion, ANCHO_CELDA_DESC)}"><span>${esc(it.descripcion)}</span></td>
                       <td>${esc(it.cantidad)}</td>
                       <td>${moneda(it.precio_unitario)}</td>
                       <td>${moneda(it.total)}</td>
                   </tr>`
                : `<tr><td></td><td></td><td></td><td></td><td></td><td></td></tr>`;
        }
        return html;
    }

    // Recibo de abono. Comparte con la factura el membrete, los datos de quien
    // paga y los adornos; lo propio es la tabla: a la izquierda la factura que se
    // esta abonando, a la derecha el detalle del pago.
    const ABONO_FILAS = 9;

    function filasAbono(abonos) {
        let html = "";
        for (let i = 0; i < ABONO_FILAS; i += 1) {
            const a = abonos[i];
            html += a
                ? `<tr>
                       <td>${esc(a.factura_numero)}</td>
                       <td>${esc(a.factura_fecha)}</td>
                       <td class="concepto">${esc(a.concepto)}</td>
                       <td class="valor"><span class="simbolo">$</span>${moneda(a.valor)}</td>
                       <td class="valor"><span class="simbolo">$</span>${moneda(a.pendiente)}</td>
                   </tr>`
                : `<tr><td></td><td></td><td></td><td></td><td></td></tr>`;
        }
        return html;
    }

    function hojaAbono(datos) {
        const empresa = datos.empresa;
        return `
        <div class="factura-hoja factura-hoja-abono">
            <svg class="factura-adorno factura-adorno-sup" viewBox="0 0 470 200" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="var(--azul-oscuro)" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="var(--azul-medio)" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="var(--azul-medio)" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="var(--azul-oscuro)" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(empresa.nombre)}</div>
                        <div class="factura-lema">${esc(empresa.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(empresa.ciudad)}<br />${esc(empresa.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${empresa.telefonos.map(esc).join("<br />")}</div>
                        </div>
                    </div>

                    <div>
                        <div class="factura-caja-numero">
                            <div class="rotulo">${esc(datos.titulo_numero)}</div>
                            <div class="numero">${esc(datos.consecutivo)}</div>
                        </div>
                        <div class="factura-fecha">
                            <div class="rotulo">FECHA DE EMISIÓN:</div>
                            <div class="factura-fecha-campos">
                                <span class="factura-campo">${esc(datos.fecha.dia)}</span>/
                                <span class="factura-campo">${esc(datos.fecha.mes)}</span>/
                                <span class="factura-campo anio">${esc(datos.fecha.anio)}</span>
                            </div>
                        </div>
                    </div>
                </div>

                <hr class="factura-separador" />
                <hr class="factura-separador" />

                <div class="factura-cliente">
                    <div class="factura-fila">
                        <label>Nombre y Apellido:</label>
                        <span class="factura-campo">${esc(datos.cliente.nombre)}</span>
                        <label>Documento de Identidad:</label>
                        <span class="factura-campo corto">${esc(datos.cliente.documento)}</span>
                    </div>
                    <div class="factura-fila">
                        <label>Número de Teléfono:</label>
                        <span class="factura-campo">${esc(datos.cliente.telefono)}</span>
                        <label>Ciudad:</label>
                        <span class="factura-campo">${esc(datos.cliente.ciudad)}</span>
                        <label>Barrio:</label>
                        <span class="factura-campo">${esc(datos.cliente.barrio)}</span>
                    </div>
                    <div class="factura-fila">
                        <label>Dirección:</label>
                        <span class="factura-campo">${esc(datos.cliente.direccion)}</span>
                    </div>
                </div>

                <div class="factura-caja-vendedor">
                    <div>
                        <label>RECIBIÓ:</label>
                        <span class="factura-campo">${esc(datos.vendedor)}</span>
                    </div>
                    <div>
                        <label>FORMA DE PAGO:</label>
                        <span class="factura-campo">${esc(datos.forma_pago)}</span>
                    </div>
                </div>

                <table class="factura-productos tabla-abono">
                    <colgroup>
                        <col style="width: 18%" /><col style="width: 18%" />
                        <col style="width: 28%" /><col style="width: 18%" /><col style="width: 18%" />
                    </colgroup>
                    <thead>
                        <tr class="grupos">
                            <th colspan="2">FACTURA (ANTECEDENTE)</th>
                            <th colspan="3">DETALLE DEL ABONO</th>
                        </tr>
                        <tr>
                            <th>Número de factura</th><th>Fecha de factura</th>
                            <th>Concepto</th><th>Valor del abono</th><th>Deuda pendiente</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${filasAbono(datos.abonos)}
                        <tr class="fila-totales">
                            <td colspan="2" class="sin-borde"></td>
                            <td class="par-total">
                                <span class="rotulo-total">TOTAL ABONADO</span>
                                <span class="valor-total"><span class="simbolo">$</span>${moneda(datos.total_abonado)}</span>
                            </td>
                            <td class="rotulo-total">DEUDA PENDIENTE ACTUAL</td>
                            <td class="valor-total"><span class="simbolo">$</span>${moneda(datos.deuda_pendiente)}</td>
                        </tr>
                    </tbody>
                </table>

                <div class="factura-letras">
                    <div class="primera">
                        <label>TOTAL EN LETRAS:</label>
                        <span class="factura-campo">${esc(datos.total_letras)}</span>
                    </div>
                    <div class="segunda"></div>
                </div>
                <div class="factura-firma">
                    <div class="espacio"></div>
                    <div class="linea"></div>
                    <div class="rotulo">${esc(datos.rotulo_firma)}</div>
                </div>
                <div class="factura-legal">
                    ${empresa.legal.map((x) => `<div>${esc(x)}</div>`).join("")}
                </div>
            </div>
        </div>`;
    }

    function hojaFactura(datos, itemsHoja, indice, totalHojas) {
        const esUltima = indice === totalHojas - 1;
        const empresa = datos.empresa;

        // Con una sola hoja siempre se dibujan 20 filas (aunque sobren vacias), salvo
        // que haya 21-24 productos: ahi se aprieta el alto para que quepan todos.
        const filasVisibles =
            totalHojas === 1 && itemsHoja.length > FACTURA_FILAS_POR_HOJA
                ? itemsHoja.length
                : FACTURA_FILAS_POR_HOJA;
        const altoFila = (FACTURA_ALTO_TABLA_CM / filasVisibles).toFixed(3);

        const pie = esUltima
            ? `<div class="factura-letras">
                   <div class="primera">
                       <label>TOTAL EN LETRAS:</label>
                       <span class="factura-campo">${esc(datos.total_letras)}</span>
                   </div>
                   <div class="segunda"></div>
               </div>
               <div class="factura-firma">
                   <div class="espacio"></div>
                   <div class="linea"></div>
                   <div class="rotulo">${esc(datos.rotulo_firma || "FIRMA DEL CLIENTE")}</div>
               </div>
               <div class="factura-legal">
                   ${empresa.legal.map((t) => `<div>${esc(t)}</div>`).join("")}
               </div>`
            : `<div class="factura-paginacion">Continúa en la hoja siguiente</div>`;

        // Sin productos la plantilla queda en blanco: ni siquiera se imprime un $0.
        const montoTotal = datos.items.length
            ? `<span class="simbolo">$</span>${moneda(datos.total)}`
            : "";
        const totalOTexto = esUltima
            ? `<td class="rotulo-total">TOTAL GENERAL</td>
               <td class="valor-total">${montoTotal}</td>`
            : `<td class="rotulo-total"></td><td class="valor-total"></td>`;

        return `
        <div class="factura-hoja" style="--factura-alto-fila: ${altoFila}cm">
            <svg class="factura-adorno factura-adorno-sup" viewBox="0 0 470 200" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="var(--azul-oscuro)" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="var(--azul-medio)" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="var(--azul-medio)" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="var(--azul-oscuro)" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(empresa.nombre)}</div>
                        <div class="factura-lema">${esc(empresa.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(empresa.ciudad)}<br />${esc(empresa.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${empresa.telefonos.map(esc).join("<br />")}</div>
                        </div>
                    </div>

                    <div>
                        <div class="factura-caja-numero">
                            <div class="rotulo">${esc(datos.titulo_numero || "FACTURA DE VENTA No.")}</div>
                            <div class="numero">${esc(datos.consecutivo)}</div>
                        </div>
                        <div class="factura-fecha">
                            <div class="rotulo">FECHA DE EMISIÓN:</div>
                            <div class="factura-fecha-campos">
                                <span class="factura-campo">${esc(datos.fecha.dia)}</span>/
                                <span class="factura-campo">${esc(datos.fecha.mes)}</span>/
                                <span class="factura-campo anio">${esc(datos.fecha.anio)}</span>
                            </div>
                        </div>
                    </div>
                </div>

                <hr class="factura-separador" />
                <hr class="factura-separador" />

                <div class="factura-cliente">
                    <div class="factura-fila">
                        <label>Nombre y Apellido:</label>
                        <span class="factura-campo">${esc(datos.cliente.nombre)}</span>
                        <label>Documento de Identidad:</label>
                        <span class="factura-campo corto">${esc(datos.cliente.documento)}</span>
                    </div>
                    <div class="factura-fila">
                        <label>Número de Teléfono:</label>
                        <span class="factura-campo">${esc(datos.cliente.telefono)}</span>
                        <label>Ciudad:</label>
                        <span class="factura-campo">${esc(datos.cliente.ciudad)}</span>
                        <label>Barrio:</label>
                        <span class="factura-campo">${esc(datos.cliente.barrio)}</span>
                    </div>
                    <div class="factura-fila">
                        <label>Dirección:</label>
                        <span class="factura-campo">${esc(datos.cliente.direccion)}</span>
                    </div>
                </div>

                <div class="factura-caja-vendedor">
                    <div>
                        <label>VENDIÓ:</label>
                        <span class="factura-campo">${esc(datos.vendedor)}</span>
                    </div>
                    <div>
                        <label>FORMA DE PAGO:</label>
                        <span class="factura-campo">${esc(datos.forma_pago)}</span>
                    </div>
                </div>

                <table class="factura-productos">
                    <colgroup>
                        <col style="width: 13%" /><col style="width: 27%" /><col style="width: 15%" />
                        <col style="width: 10%" /><col style="width: 18%" /><col style="width: 17%" />
                    </colgroup>
                    <thead>
                        <tr>
                            <th>Código del<br />producto</th><th>Nombre del producto</th><th>Descripción</th>
                            <th>Cantidad</th><th>Valor unitario</th><th>Total</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${filasFactura(itemsHoja, filasVisibles)}
                        <tr><td colspan="4" class="sin-borde"></td>${totalOTexto}</tr>
                    </tbody>
                </table>

                ${pie}
                ${totalHojas > 1 ? `<div class="factura-paginacion">Página ${indice + 1} de ${totalHojas}</div>` : ""}
            </div>
        </div>`;
    }

  // Punto de entrada para el motor de impresión de Python.
  window.__render_factura = function (datos) {
    var cont = document.getElementById("area");
    if (datos.tipo_documento === "abono") {
      cont.innerHTML = hojaAbono(datos);
      return;
    }
    var hojas = repartirEnHojas(datos.items);
    cont.innerHTML = hojas
      .map(function (items, i) { return hojaFactura(datos, items, i, hojas.length); })
      .join("");
  };
})();
