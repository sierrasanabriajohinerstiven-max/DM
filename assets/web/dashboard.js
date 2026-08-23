(function () {
    "use strict";

    // Los scrolls (menos el del menú, que sigue siempre oculto) solo se ven
    // mientras se hace scroll: se les agrega .scroll-activo al detectar el
    // evento y se les quita solo si pasa un rato sin volver a hacer scroll.
    (function () {
        const temporizadores = new WeakMap();
        document.addEventListener(
            "scroll",
            (e) => {
                const el = e.target;
                if (!el || el.nodeType !== 1 || el.classList.contains("sidebar")) return;
                el.classList.add("scroll-activo");
                clearTimeout(temporizadores.get(el));
                temporizadores.set(
                    el,
                    setTimeout(() => el.classList.remove("scroll-activo"), 900)
                );
            },
            true
        );
    })();

    // Puntitos del fondo. Se generan aqui y no en el HTML para no dejar treinta
    // spans escritos a mano, y porque repartirlos al azar evita el patron
    // regular que se nota enseguida cuando las posiciones van fijas.
    (function sembrarBurbujas() {
        const capa = document.getElementById("fondo-burbujas");
        if (!capa) return;

        const CUANTAS = 34;
        const azar = (min, max) => min + Math.random() * (max - min);

        for (let i = 0; i < CUANTAS; i += 1) {
            const punto = document.createElement("span");
            punto.className = "burbuja";
            // Nucleo pequeño: lo que se ve grande es el halo, no el punto.
            const tamano = azar(2, 4);
            punto.style.width = `${tamano.toFixed(1)}px`;
            punto.style.height = `${tamano.toFixed(1)}px`;
            punto.style.left = `${azar(0, 100).toFixed(2)}%`;
            punto.style.top = `${azar(0, 100).toFixed(2)}%`;
            // Alta a proposito: por debajo de esto el punto se difumina y vuelve
            // a parecer una mancha. La variedad la dan el tamaño y el halo.
            punto.style.opacity = azar(0.55, 0.95).toFixed(2);
            punto.style.animationDuration = `${azar(4, 9).toFixed(1)}s`;
            // Arrancan desfasados para que no suban todos a la vez.
            punto.style.animationDelay = `-${azar(0, 9).toFixed(1)}s`;
            capa.appendChild(punto);
        }
    })();

    let bridge = null;

    // Categorias disponibles para el modal de producto. Se recargan al abrir el
    // modal por si se creo una nueva desde la ultima vez.
    let categoriasParaProducto = [];

    function cargarCategoriasParaProducto(callback) {
        bridge.listarCategorias((json) => {
            categoriasParaProducto = JSON.parse(json);
            const select = document.getElementById("input-categoria-producto");
            const actual = select.value;
            select.innerHTML = '<option value="0">Sin categoría</option>';
            categoriasParaProducto.forEach((c) => {
                const opt = document.createElement("option");
                opt.value = c.id;
                opt.textContent = c.nombre;
                select.appendChild(opt);
            });
            select.value = actual || "0";
            if (callback) callback();
        });
    }

    const ETIQUETAS_TIPO_DOCUMENTO = { CC: "CC", CE: "CE", TI: "TI", PA: "Pasaporte", NIT: "NIT" };

    // Zonas disponibles para las fichas. Se eligen de la lista y no se escriben:
    // teclear una zona nueva era lo que creaba zonas fantasma, y asi aparecio una
    // sin nombre con clientes dentro.
    let zonasParaFichas = [];

    function cargarZonasParaFichas() {
        bridge.listarZonasSimples((json) => {
            zonasParaFichas = JSON.parse(json);
        });
    }

    function llenarSelectZona(id, seleccionada) {
        const select = document.getElementById(id);
        const nombres = zonasParaFichas.map((z) => z.nombre);
        // Si la ficha trae una zona que ya no esta en el catalogo se ofrece igual:
        // perderla al guardar seria cambiarle la zona a alguien sin avisar.
        if (seleccionada && !nombres.includes(seleccionada)) nombres.push(seleccionada);
        select.innerHTML =
            `<option value="">Sin zona</option>` +
            nombres
                .sort((a, b) => a.localeCompare(b, "es"))
                .map((n) => `<option value="${esc(n)}">${esc(n)}</option>`)
                .join("");
        select.value = seleccionada || "";
    }

    // Iconos de las acciones de una fila. Estaban repetidos en cada tabla; aqui
    // los comparten clientes y vendedores, que ahora salen en la misma lista.
    const ICONO_VER = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>`;
    const ICONO_EDITAR = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>`;
    const ICONO_ABONAR = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><line x1="6" y1="12" x2="6.01" y2="12"/><line x1="18" y1="12" x2="18.01" y2="12"/></svg>`;
    const ICONO_ELIMINAR = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>`;

    function formatoMoneda(valor) {
        const n = Math.round(Number(valor) || 0);
        // El signo va antes del peso: "$-40.000" se lee como si el símbolo fuera
        // parte del número y cuesta un segundo entender que está en rojo.
        return (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString("es-CO");
    }

    function formatoFecha(fecha) {
        return fecha.toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });
    }

    // ---------- Fecha actual ----------
    document.getElementById("fecha-actual").textContent = formatoFecha(new Date());

    // ---------- Navegacion del sidebar ----------
    const SECCIONES_ACTIVAS = new Set(["dashboard", "inventario", "personas", "ubicaciones", "ventas", "facturas", "cartera", "historial", "configuracion"]);
    const TITULOS = {
        dashboard: { titulo: "¡Bienvenido!", subtitulo: "Resumen general de tu negocio" },
        inventario: { titulo: "Inventario", subtitulo: "Administra los productos de la tienda" },
        personas: { titulo: "Clientes", subtitulo: "Los clientes con los que trabajas" },
        ubicaciones: { titulo: "Ubicaciones", subtitulo: "Los lugares donde trabajas, cada uno con su zona" },
        ventas: { titulo: "Ventas", subtitulo: "Registra las ventas directas al cliente" },
        facturas: { titulo: "Facturas", subtitulo: "Consulta e imprime los recibos emitidos" },
        cartera: { titulo: "Cartera", subtitulo: "Lo que te deben los clientes" },
        historial: { titulo: "Historial de acciones", subtitulo: "Todos los movimientos registrados en el sistema" },
        configuracion: { titulo: "Configuración", subtitulo: "Ajustes del negocio y copias de seguridad" },
    };

    const navItems = document.querySelectorAll(".nav-item");
    const tituloBienvenida = document.getElementById("titulo-bienvenida");
    const placeholderTitulo = document.getElementById("placeholder-titulo");

    function mostrarSeccion(nombre) {
        navItems.forEach((item) => item.classList.toggle("activo", item.dataset.seccion === nombre));

        const info = TITULOS[nombre] || { titulo: "Stith", subtitulo: "" };

        document.querySelectorAll(".seccion").forEach((s) => s.classList.remove("activa"));

        if (SECCIONES_ACTIVAS.has(nombre)) {
            document.getElementById(`seccion-${nombre}`).classList.add("activa");
            if (nombre === "inventario") cargarInventario();
            if (nombre === "personas") cargarPersonas();
            if (nombre === "ubicaciones") cargarUbicaciones();
            if (nombre === "facturas") cargarFacturas();
            if (nombre === "cartera") cargarCartera();
            if (nombre === "historial") cargarHistorial();
            // Las copias de seguridad ya no son una seccion propia: viven dentro
            // de Configuracion, asi que se cargan junto con ella.
            if (nombre === "configuracion") {
                cargarConfiguracion();
                cargarBackups();
            }
            if (nombre === "dashboard") cargarDashboard();
        } else {
            placeholderTitulo.textContent = info.titulo;
            document.getElementById("seccion-placeholder").classList.add("activa");
        }
    }

    navItems.forEach((item) => {
        item.addEventListener("click", () => mostrarSeccion(item.dataset.seccion));
    });

    // ---------- Colapsar / expandir sidebar ----------
    document.getElementById("btn-menu").addEventListener("click", () => {
        document.getElementById("sidebar").classList.toggle("colapsado");
    });

    // ---------- Menus desplegables (usuario, notificaciones, nuevo cliente, filtros) ----------
    const contenedoresMenu = [];

    function registrarMenuDesplegable(contenedor, boton) {
        contenedoresMenu.push(contenedor);
        boton.addEventListener("click", (e) => {
            e.stopPropagation();
            const yaAbierto = contenedor.classList.contains("abierto");
            contenedoresMenu.forEach((c) => c.classList.remove("abierto"));
            if (!yaAbierto) contenedor.classList.add("abierto");
        });
    }

    document.addEventListener("click", () => {
        contenedoresMenu.forEach((c) => c.classList.remove("abierto"));
    });

    const contenedorUsuario = document.querySelector(".topbar-usuario-contenedor");
    registrarMenuDesplegable(contenedorUsuario, document.getElementById("btn-usuario-menu"));

    const contenedorNotificaciones = document.getElementById("notificaciones-contenedor");
    registrarMenuDesplegable(contenedorNotificaciones, document.getElementById("btn-notificaciones"));

    const contenedorNuevoCliente = document.getElementById("nueva-persona-contenedor");
    registrarMenuDesplegable(contenedorNuevoCliente, document.getElementById("btn-nuevo-cliente"));

    function cargarNotificaciones() {
        bridge.obtenerProductosBajoStock((json) => {
            const items = JSON.parse(json);
            const lista = document.getElementById("lista-notificaciones");
            const vacio = document.getElementById("notificaciones-vacio");
            const badge = document.getElementById("badge-notificaciones");

            lista.innerHTML = "";

            document.querySelector(".acciones-notificaciones").style.display =
                items.length === 0 ? "none" : "flex";

            if (items.length === 0) {
                vacio.style.display = "block";
                badge.style.display = "none";
            } else {
                vacio.style.display = "none";
                // El contador cuenta solo las que no se han leido: marcarlas
                // como leidas lo apaga sin ocultar nada de la lista.
                const sinLeer = items.filter((p) => !p.leida).length;
                badge.textContent = sinLeer;
                badge.style.display = sinLeer ? "flex" : "none";
                items.forEach((p) => {
                    const li = document.createElement("li");
                    li.className = p.leida ? "item-notificacion leida" : "item-notificacion";
                    li.innerHTML = `
                        <div class="icono-notificacion">
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4M12 17h.01"/></svg>
                        </div>
                        <div class="info">
                            <div class="mensaje">${p.mensaje}</div>
                            <div class="detalle">Quedan ${p.stock_actual} unidades</div>
                        </div>
                    `;
                    lista.appendChild(li);
                });
            }
        });
    }

    // Las dos acciones no cierran el menu: el usuario ve el resultado al momento.
    document.getElementById("btn-marcar-leidas").addEventListener("click", (e) => {
        e.stopPropagation();
        bridge.marcarNotificacionesLeidas(() => cargarNotificaciones());
    });

    document.getElementById("btn-borrar-notificaciones").addEventListener("click", (e) => {
        e.stopPropagation();
        bridge.silenciarNotificaciones(() => cargarNotificaciones());
    });

    function cerrarSesion() {
        bridge.solicitarCerrarSesion();
    }
    document.getElementById("btn-logout-sidebar").addEventListener("click", cerrarSesion);

    // ---------- Usuarios de la aplicacion ----------
    // Quien tenga documento y contraseña aqui entra con acceso completo -- la
    // app no distingue roles mas finos que eso (el de "distribuidor" era del
    // sistema de rutas de vendedor, que quedo dormido).
    const overlayUsuarios = document.getElementById("overlay-usuarios");
    let usuarioActualIdentificacion = "";

    function mostrarErrorUsuarios(mensaje) {
        const p = document.getElementById("error-usuarios");
        p.textContent = mensaje;
        p.style.display = mensaje ? "block" : "none";
    }

    function renderizarUsuarios(usuarios) {
        const cont = document.getElementById("lista-usuarios");
        cont.innerHTML = usuarios
            .map(
                (u) => `
                <div class="fila-usuario">
                    <div>
                        <div class="fila-usuario-documento">${esc(u.identificacion)}${
                    u.identificacion === usuarioActualIdentificacion ? " (tú)" : ""
                }</div>
                        <div class="fila-usuario-rol">${esc(u.rol)}</div>
                    </div>
                    ${
                        u.identificacion === usuarioActualIdentificacion
                            ? ""
                            : `<button class="btn-icono-eliminar icono-css icono-borrar" data-id="${u.id}" title="Eliminar"></button>`
                    }
                </div>`
            )
            .join("");

        cont.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarUsuario(parseInt(btn.dataset.id, 10), (json) => {
                    const res = JSON.parse(json);
                    if (!res.ok) return mostrarErrorUsuarios(res.error);
                    cargarUsuarios();
                });
            });
        });
    }

    function cargarUsuarios() {
        bridge.listarUsuarios((json) => renderizarUsuarios(JSON.parse(json)));
    }

    function abrirModalUsuarios() {
        mostrarErrorUsuarios("");
        document.getElementById("usuario-nuevo-documento").value = "";
        document.getElementById("usuario-nuevo-password").value = "";
        cargarUsuarios();
        overlayUsuarios.classList.add("abierto");
    }

    document.getElementById("btn-gestionar-usuarios").addEventListener("click", () => {
        document.getElementById("menu-usuario").classList.remove("abierto");
        abrirModalUsuarios();
    });
    document.getElementById("btn-cerrar-usuarios").addEventListener("click", () => {
        overlayUsuarios.classList.remove("abierto");
    });
    overlayUsuarios.addEventListener("click", (e) => {
        if (e.target === overlayUsuarios) overlayUsuarios.classList.remove("abierto");
    });

    document.getElementById("btn-crear-usuario").addEventListener("click", () => {
        const documento = document.getElementById("usuario-nuevo-documento").value.trim();
        const password = document.getElementById("usuario-nuevo-password").value;
        if (!documento) return mostrarErrorUsuarios("Escribe el documento del nuevo usuario.");
        if (password.length < 6) return mostrarErrorUsuarios("La contraseña debe tener al menos 6 caracteres.");

        bridge.crearUsuario(documento, password, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) return mostrarErrorUsuarios(res.error);
            document.getElementById("usuario-nuevo-documento").value = "";
            document.getElementById("usuario-nuevo-password").value = "";
            mostrarErrorUsuarios("");
            cargarUsuarios();
        });
    });

    // ---------- Carga del dashboard ----------
    // ---------- Minigraficas de las tarjetas ----------
    // Se dibujan a mano en SVG y no con la libreria de los paneles grandes:
    // aqui no hay ejes, ni rejilla, ni tooltip, solo la forma de la serie.
    const CHISPA_ANCHO = 100;
    const CHISPA_ALTO = 30;

    function pintarChispaLinea(idContenedor, serie) {
        const caja = document.getElementById(idContenedor);
        if (!caja) return;
        const montos = (serie || []).map((p) => p.monto || 0);
        // Con un solo punto no hay linea que trazar y una serie en ceros seria
        // una raya plana que solo ensucia: en esos casos la tarjeta va limpia.
        const tope = Math.max(...montos, 0);
        if (montos.length < 2 || tope <= 0) {
            caja.innerHTML = "";
            return;
        }

        const paso = CHISPA_ANCHO / (montos.length - 1);
        const y = (m) => CHISPA_ALTO - 2 - (m / tope) * (CHISPA_ALTO - 5);
        const puntos = montos.map((m, i) => `${(i * paso).toFixed(2)},${y(m).toFixed(2)}`);
        const area = `M0,${CHISPA_ALTO} L${puntos.join(" L")} L${CHISPA_ANCHO},${CHISPA_ALTO} Z`;

        caja.innerHTML = `
            <svg viewBox="0 0 ${CHISPA_ANCHO} ${CHISPA_ALTO}" preserveAspectRatio="none">
                <path d="${area}" fill="var(--acento)" opacity="0.13"/>
                <polyline points="${puntos.join(" ")}" fill="none" stroke="var(--acento)"
                          stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"
                          vector-effect="non-scaling-stroke"/>
            </svg>`;
    }

    function pintarChispaBarras(idContenedor, serie) {
        const caja = document.getElementById(idContenedor);
        if (!caja) return;
        const montos = (serie || []).map((p) => p.monto || 0);
        const tope = Math.max(...montos, 0);
        if (!montos.length || tope <= 0) {
            caja.innerHTML = "";
            return;
        }

        const paso = CHISPA_ANCHO / montos.length;
        const ancho = Math.max(paso * 0.6, 0.8);
        const barras = montos.map((m, i) => {
            // Los dias sin venta conservan una pizca de barra: asi se distingue
            // un dia flojo de un dia que todavia no ha llegado.
            const alto = Math.max((m / tope) * (CHISPA_ALTO - 3), m > 0 ? 1.5 : 0.9);
            const x = i * paso + (paso - ancho) / 2;
            return `<rect x="${x.toFixed(2)}" y="${(CHISPA_ALTO - alto).toFixed(2)}"
                          width="${ancho.toFixed(2)}" height="${alto.toFixed(2)}" rx="0.5"
                          fill="var(--acento)" opacity="${m > 0 ? 1 : 0.25}"/>`;
        });

        caja.innerHTML = `
            <svg viewBox="0 0 ${CHISPA_ANCHO} ${CHISPA_ALTO}" preserveAspectRatio="none">
                ${barras.join("")}
            </svg>`;
    }

    function cargarDashboard() {
        bridge.obtenerResumenDashboard((json) => {
            const r = JSON.parse(json);
            document.getElementById("stat-ventas-hoy").textContent = formatoMoneda(r.ventas_hoy.monto);
            document.getElementById("stat-ventas-hoy-sub").textContent = `${r.ventas_hoy.cantidad} ventas`;
            document.getElementById("stat-ventas-mes").textContent = formatoMoneda(r.ventas_mes.monto);
            document.getElementById("stat-ventas-mes-sub").textContent = `${r.ventas_mes.cantidad} ventas`;
            document.getElementById("stat-recaudado").textContent = formatoMoneda(r.dinero_recaudado_mes);
            document.getElementById("stat-deudas").textContent = formatoMoneda(r.deudas_pendientes.monto);
            document.getElementById("stat-deudas-sub").textContent = `${r.deudas_pendientes.clientes} clientes`;
            document.getElementById("stat-inventario").textContent = formatoMoneda(r.inventario_total);

            pintarChispaLinea("chispa-ventas-hoy", r.chispa_hoy);
            pintarChispaBarras("chispa-ventas-mes", r.chispa_mes);
        });

        bridge.obtenerProductosBajoStock((json) => {
            const items = JSON.parse(json);
            const lista = document.getElementById("lista-stock-bajo");
            const vacio = document.getElementById("vacio-stock-bajo");
            lista.innerHTML = "";
            if (items.length === 0) {
                vacio.style.display = "flex";
                return;
            }
            vacio.style.display = "none";
            items.forEach((p) => {
                const li = document.createElement("li");
                li.className = "item-stock";
                li.innerHTML = `
                    <div class="icono-producto">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8 12 3 3 8l9 5 9-5Z"/><path d="M3 8v8l9 5 9-5V8"/></svg>
                    </div>
                    <div class="info">
                        <div class="nombre">${p.nombre}</div>
                        <div class="stock-actual">Stock actual: ${p.stock_actual}</div>
                    </div>
                    <div class="minimo">Próximo a agotarse</div>
                `;
                lista.appendChild(li);
            });
        });

        cargarNotificaciones();

        bridge.obtenerDeudasPorCobrar((json) => {
            const items = JSON.parse(json);
            llenarTabla("tabla-deudas", "vacio-deudas", items, (d) => `
                <td>${d.cliente}</td><td>${formatoMoneda(d.monto)}</td><td>${d.ultimo_abono}</td><td>${d.dias}</td>
            `);
        });

        bridge.obtenerVentasUltimosDias((json) => renderizarVentas7Dias(JSON.parse(json)));
        bridge.obtenerProductosMasVendidos((json) => renderizarMasVendidos(JSON.parse(json)));
    }

    function renderizarVentas7Dias(dias, ids) {
        const grafico = document.getElementById((ids && ids.grafico) || "grafico-ventas-7d");
        const vacio = document.getElementById((ids && ids.vacio) || "vacio-ventas-7d");
        const maximo = Math.max(...dias.map((d) => d.monto), 0);

        if (maximo <= 0) {
            grafico.style.display = "none";
            vacio.style.display = "block";
            return;
        }
        grafico.style.display = "flex";
        vacio.style.display = "none";

        grafico.innerHTML = dias
            .map((d) => {
                // Un día con ventas siempre deja ver algo: sin ese mínimo, un día
                // flojo al lado de uno muy bueno se vuelve una barra invisible.
                const alto = d.monto > 0 ? Math.max(4, (d.monto / maximo) * 100) : 0;
                return `
                    <div class="barra-dia" title="${d.etiqueta} ${d.dia_mes}: ${formatoMoneda(d.monto)}">
                        <div class="barra-pista">
                            <div class="barra-columna" style="height:${alto}%">
                                ${d.monto > 0 ? `<span class="barra-valor">${formatoMoneda(d.monto)}</span>` : ""}
                                <div class="barra-relleno"></div>
                            </div>
                        </div>
                        <div class="barra-etiqueta">${d.etiqueta}<span>${d.dia_mes}</span></div>
                    </div>`;
            })
            .join("");
    }

    function renderizarMasVendidos(productos, ids) {
        const lista = document.getElementById((ids && ids.lista) || "lista-mas-vendidos");
        const vacio = document.getElementById((ids && ids.vacio) || "vacio-mas-vendidos");

        if (!productos.length) {
            lista.style.display = "none";
            vacio.style.display = "block";
            return;
        }
        lista.style.display = "block";
        vacio.style.display = "none";

        const maximo = Math.max(...productos.map((p) => p.monto));
        lista.innerHTML = productos
            .map(
                (p) => `
                <li class="fila-ranking">
                    <div class="ranking-texto">
                        <span class="ranking-nombre">${esc(p.nombre)}</span>
                        <span class="ranking-monto">${formatoMoneda(p.monto)}</span>
                    </div>
                    <div class="ranking-pista"><div class="ranking-relleno" style="width:${(p.monto / maximo) * 100}%"></div></div>
                    <span class="ranking-unidades">${p.unidades} unidades</span>
                </li>`
            )
            .join("");
    }

    // ---------- Aviso ----------
    // Para lo que la aplicacion tiene que decir y no cabe debajo de un campo,
    // porque no hay formulario abierto: por ejemplo, por que no deja borrar.
    function mostrarAviso(titulo, texto, detalles) {
        document.getElementById("aviso-titulo").textContent = titulo || "Aviso";
        document.getElementById("aviso-texto").textContent = texto || "";
        const lista = document.getElementById("aviso-lista");
        lista.innerHTML = "";
        (detalles || []).forEach((d) => {
            const li = document.createElement("li");
            li.textContent = d;
            lista.appendChild(li);
        });
        document.getElementById("overlay-aviso").classList.add("abierto");
    }

    function cerrarAviso() {
        document.getElementById("overlay-aviso").classList.remove("abierto");
    }

    document.getElementById("btn-cerrar-aviso").addEventListener("click", cerrarAviso);
    document.getElementById("overlay-aviso").addEventListener("click", (e) => {
        if (e.target.id === "overlay-aviso") cerrarAviso();
    });

    // Escribir en un buscador redibujaba la tabla entera en CADA tecla: con 139
    // productos son unas 4.400 celdas, iconos y botones que se tiran y se vuelven
    // a construir, y eso no cabe entre dos pulsaciones. El resultado era que las
    // letras aparecian tarde.
    //
    // Con esto el redibujado espera a que dejes de teclear. Filtrar no es algo
    // que haya que resolver a mitad de una palabra: el resultado util es el de la
    // palabra completa.
    const ESPERA_BUSQUEDA_MS = 140;

    function alDejarDeEscribir(fn, ms = ESPERA_BUSQUEDA_MS) {
        let temporizador = null;
        const envuelta = (...args) => {
            clearTimeout(temporizador);
            temporizador = setTimeout(() => {
                temporizador = null;
                fn(...args);
            }, ms);
        };
        // Para cuando no se puede esperar: si escribes y pulsas Enter de una, hay
        // que dibujar ya mismo para que Enter mire la lista buena y no la anterior.
        envuelta.yaMismo = (...args) => {
            clearTimeout(temporizador);
            temporizador = null;
            fn(...args);
        };
        envuelta.hayPendiente = () => temporizador !== null;
        return envuelta;
    }

    function llenarTabla(idTabla, idVacio, items, filaHtml) {
        const tabla = document.getElementById(idTabla);
        const vacio = document.getElementById(idVacio);
        const tbody = tabla.querySelector("tbody");
        tbody.innerHTML = "";
        if (items.length === 0) {
            tabla.style.display = "none";
            vacio.style.display = "block";
            return;
        }
        tabla.style.display = "table";
        vacio.style.display = "none";
        items.forEach((item) => {
            const tr = document.createElement("tr");
            tr.innerHTML = filaHtml(item);
            tbody.appendChild(tr);
        });
    }

    // ---------- Inventario ----------
    let productosInventario = [];

    function renderizarInventario() {
        const filtro = document.getElementById("input-buscar-producto").value.trim().toLowerCase();
        const productos = filtro
            ? productosInventario.filter(
                  (p) =>
                      p.nombre.toLowerCase().includes(filtro) ||
                      (p.codigo || "").toLowerCase().includes(filtro) ||
                      (p.codigo_barras || "").toLowerCase().includes(filtro) ||
                      (p.categoria || "").toLowerCase().includes(filtro)
              )
            : productosInventario;

        const tbody = document.getElementById("tabla-inventario-body");
        const vacio = document.getElementById("vacio-inventario");
        const vacioBusqueda = document.getElementById("vacio-busqueda-inventario");
        tbody.innerHTML = "";

        if (productosInventario.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (productos.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        productos.forEach((p) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${p.codigo || ""}</td>
                <td>${p.nombre}</td>
                <td>${p.categoria || "—"}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td class="${p.bajo_stock ? "badge-stock-bajo" : ""}">${p.stock} ${p.unidad_texto || ""}</td>
                <td>${p.stock_minimo}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-editar btn-producir icono-css icono-mas" data-id="${p.id}" title="Registrar producción"></button>
                        <button class="btn-icono-editar btn-ajustar icono-css icono-ajustar" data-id="${p.id}" title="Ajustar stock"></button>
                        <button class="btn-icono-editar icono-css icono-editar" data-id="${p.id}" title="Editar"></button>
                        <button class="btn-icono-eliminar icono-css icono-borrar" data-id="${p.id}" title="Eliminar"></button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-producir").forEach((btn) => {
            btn.addEventListener("click", () => {
                const p = productosInventario.find((x) => x.id === parseInt(btn.dataset.id, 10));
                if (p) abrirModalProduccion(p);
            });
        });

        tbody.querySelectorAll(".btn-ajustar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const p = productosInventario.find((x) => x.id === parseInt(btn.dataset.id, 10));
                if (p) abrirModalAjuste(p);
            });
        });

        // El de editar es el único .btn-icono-editar sin clase propia.
        tbody.querySelectorAll(".btn-icono-editar:not(.btn-producir):not(.btn-ajustar)").forEach((btn) => {
            btn.addEventListener("click", () => {
                const producto = productosInventario.find((p) => p.id === parseInt(btn.dataset.id, 10));
                if (producto) abrirModal(producto);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarProducto(parseInt(btn.dataset.id, 10), (json) => {
                    const r = JSON.parse(json);
                    if (!r.ok) {
                        mostrarAviso(r.titulo, r.error, r.detalles);
                        return;
                    }
                    cargarInventario();
                    cargarNotificaciones();
                });
            });
        });
    }

    function cargarInventario() {
        bridge.listarProductos((json) => {
            productosInventario = JSON.parse(json);
            renderizarInventario();
        });
    }

    document.getElementById("input-buscar-producto").addEventListener("input", alDejarDeEscribir(renderizarInventario));

    // ---------- Modal nuevo / editar producto ----------
    const overlay = document.getElementById("overlay-producto");
    let productoEditandoId = null;
    let contadorFilaPresentacion = 0;

    function filaPresentacionHTML(id, p) {
        const nombre = p ? p.nombre : "";
        const factor = p ? p.factor : "";
        const precio = p ? p.precio : "";
        const predeterminada = p && p.es_predeterminada ? "checked" : "";
        return `
            <div class="fila-presentacion" data-fila="${id}">
                <input type="text" class="presentacion-nombre" placeholder="Ej. Canastilla" value="${nombre}" />
                <input type="number" class="presentacion-factor" placeholder="Factor" min="0.01" step="0.01" value="${factor}" />
                <input type="number" class="presentacion-precio" placeholder="Precio" min="0" step="1" value="${precio}" />
                <label style="display:flex;align-items:center;gap:4px;font-size:11px;white-space:nowrap;">
                    <input type="radio" name="presentacion-predeterminada" class="presentacion-predeterminada" ${predeterminada} />
                    Por defecto
                </label>
                <button class="btn-icono-eliminar icono-css icono-borrar btn-quitar-presentacion" type="button" title="Quitar"></button>
            </div>
        `;
    }

    function agregarFilaPresentacion(p) {
        contadorFilaPresentacion += 1;
        const contenedor = document.getElementById("lista-presentaciones-producto");
        contenedor.insertAdjacentHTML("beforeend", filaPresentacionHTML(contadorFilaPresentacion, p));
        const fila = contenedor.querySelector(`[data-fila="${contadorFilaPresentacion}"]`);
        fila.querySelector(".btn-quitar-presentacion").addEventListener("click", () => fila.remove());
    }

    function limpiarPresentaciones() {
        document.getElementById("lista-presentaciones-producto").innerHTML = "";
        contadorFilaPresentacion = 0;
    }

    function leerPresentaciones() {
        return Array.from(document.querySelectorAll("#lista-presentaciones-producto .fila-presentacion"))
            .map((fila) => ({
                nombre: fila.querySelector(".presentacion-nombre").value.trim(),
                factor: parseFloat(fila.querySelector(".presentacion-factor").value) || 0,
                precio: parseFloat(fila.querySelector(".presentacion-precio").value) || 0,
                es_predeterminada: fila.querySelector(".presentacion-predeterminada").checked,
            }))
            .filter((p) => p.nombre && p.factor > 0);
    }

    document.getElementById("btn-agregar-presentacion").addEventListener("click", () => agregarFilaPresentacion(null));

    document.getElementById("btn-nueva-categoria").addEventListener("click", () => {
        document.getElementById("fila-nueva-categoria").style.display = "flex";
        document.getElementById("input-nueva-categoria").focus();
    });

    document.getElementById("btn-confirmar-nueva-categoria").addEventListener("click", () => {
        const nombre = document.getElementById("input-nueva-categoria").value.trim();
        if (!nombre) return;
        bridge.crearCategoria(nombre, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) return mostrarErrorProducto(res.error);
            document.getElementById("input-nueva-categoria").value = "";
            document.getElementById("fila-nueva-categoria").style.display = "none";
            cargarCategoriasParaProducto(() => {
                document.getElementById("input-categoria-producto").value = res.id;
            });
        });
    });

    // `prellenado` es para el flujo de escaneo: abre el formulario de producto
    // NUEVO (no edición) con el código de barras y, si se encontró en un
    // servicio externo, el nombre ya escritos, para que solo falte revisar y
    // poner precio/stock. Nunca trae id: por eso va aparte de `producto`.
    const abrirModal = (producto, prellenado) => {
        productoEditandoId = producto ? producto.id : null;
        document.getElementById("titulo-modal-producto").textContent = producto ? "Editar producto" : "Nuevo producto";
        document.getElementById("btn-guardar-producto").textContent = producto ? "Guardar cambios" : "Guardar";

        // Al editar no se toca el stock: se mueve con producción o ajuste.
        document.getElementById("campo-stock-inicial").style.display = producto ? "none" : "block";
        document.getElementById("ayuda-stock-editar").style.display = producto ? "block" : "none";

        document.getElementById("input-codigo-producto").value = producto ? producto.codigo : "";
        document.getElementById("input-codigo-barras-producto").value = producto
            ? producto.codigo_barras
            : (prellenado && prellenado.codigo_barras) || "";
        document.getElementById("input-nombre-producto").value = producto
            ? producto.nombre
            : (prellenado && prellenado.nombre) || "";
        document.getElementById("input-precio-producto").value = producto ? producto.precio : "";
        document.getElementById("input-stock-producto").value = "";
        document.getElementById("input-stock-minimo-producto").value = producto ? producto.stock_minimo : "";
        document.getElementById("input-unidad-base-producto").value = producto ? producto.unidad_base : "unidad";
        document.getElementById("fila-nueva-categoria").style.display = "none";

        limpiarPresentaciones();
        (producto ? producto.presentaciones : []).forEach((p) => agregarFilaPresentacion(p));

        cargarCategoriasParaProducto(() => {
            if (producto && producto.categoria_id) {
                document.getElementById("input-categoria-producto").value = producto.categoria_id;
                return;
            }
            const sugerida = prellenado && prellenado.categoria_sugerida;
            const existente = sugerida
                ? categoriasParaProducto.find((c) => c.nombre.toLowerCase() === sugerida.toLowerCase())
                : null;
            if (existente) {
                // Ya existe una categoria igual (o casi): se elige directo, no
                // hace falta que el usuario confirme crear una "nueva".
                document.getElementById("input-categoria-producto").value = existente.id;
            } else {
                document.getElementById("input-categoria-producto").value = "0";
                if (sugerida) {
                    // Se deja lista para crear con un clic, pero sin crearla
                    // sola: la sugerencia viene de internet y puede no ser
                    // exactamente como el usuario organiza su inventario.
                    document.getElementById("fila-nueva-categoria").style.display = "flex";
                    document.getElementById("input-nueva-categoria").value = sugerida;
                }
            }
        });

        ocultarErrorProducto();
        ocultarAvisoDuplicadoProducto();
        overlay.classList.add("abierto");

        if (!producto && prellenado && prellenado.aviso) {
            mostrarErrorProducto(prellenado.aviso, true);
        }
    };

    function mostrarErrorProducto(mensaje, esAviso) {
        const p = document.getElementById("error-producto");
        p.className = esAviso ? "texto-alerta" : "texto-error";
        p.textContent = mensaje;
        p.style.display = "block";
    }

    function ocultarErrorProducto() {
        document.getElementById("error-producto").style.display = "none";
    }

    function ocultarAvisoDuplicadoProducto() {
        document.getElementById("aviso-duplicado-producto").style.display = "none";
    }

    document.getElementById("input-nombre-producto").addEventListener("input", alDejarDeEscribir(() => {
        const nombre = document.getElementById("input-nombre-producto").value.trim();
        const aviso = document.getElementById("aviso-duplicado-producto");
        if (!nombre) return ocultarAvisoDuplicadoProducto();
        bridge.sugerirDuplicadosProducto(nombre, productoEditandoId || 0, (json) => {
            const parecidos = JSON.parse(json);
            if (parecidos.length === 0) return ocultarAvisoDuplicadoProducto();
            aviso.textContent = `Ya existe algo parecido: "${parecidos[0].nombre}" (código ${parecidos[0].codigo}). Revisa antes de crear uno nuevo.`;
            aviso.style.display = "block";
        });
    }));

    const cerrarModal = () => overlay.classList.remove("abierto");

    document.getElementById("btn-nuevo-producto").addEventListener("click", () => abrirModal(null));
    document.getElementById("btn-cancelar-producto").addEventListener("click", cerrarModal);
    overlay.addEventListener("click", (e) => { if (e.target === overlay) cerrarModal(); });

    document.getElementById("btn-guardar-producto").addEventListener("click", () => {
        const codigo = document.getElementById("input-codigo-producto").value.trim();
        const codigoBarras = document.getElementById("input-codigo-barras-producto").value.trim();
        const nombre = document.getElementById("input-nombre-producto").value.trim();
        const precio = parseFloat(document.getElementById("input-precio-producto").value) || 0;
        const stock = parseFloat(document.getElementById("input-stock-producto").value) || 0;
        const minimo = parseFloat(document.getElementById("input-stock-minimo-producto").value) || 15;
        const categoriaId = parseInt(document.getElementById("input-categoria-producto").value, 10) || 0;
        const unidadBase = document.getElementById("input-unidad-base-producto").value;
        const presentaciones = JSON.stringify(leerPresentaciones());

        if (!codigo) return mostrarErrorProducto("El código del producto es obligatorio.");
        if (!nombre) return mostrarErrorProducto("El nombre del producto es obligatorio.");

        const alTerminar = (json) => {
            const res = JSON.parse(json);
            if (!res.ok) return mostrarErrorProducto(res.error);
            cerrarModal();
            cargarInventario();
            cargarNotificaciones();
        };

        if (productoEditandoId !== null) {
            bridge.editarProducto(
                productoEditandoId, codigo, nombre, precio, unidadBase, minimo, categoriaId, codigoBarras, presentaciones, alTerminar
            );
        } else {
            bridge.crearProducto(
                codigo, nombre, precio, stock, unidadBase, minimo, categoriaId, codigoBarras, presentaciones, alTerminar
            );
        }
    });

    // ---------- Escaneo de código de barras ----------
    // 1. Existe localmente -> abre "Registrar producción" para sumarle stock.
    // 2. No existe pero hay internet y el servicio externo lo reconoce -> abre
    //    "Nuevo producto" con nombre y código ya escritos, para revisar y
    //    completar precio/stock.
    // 3. No existe en ningún lado (o no hay internet) -> abre "Nuevo producto"
    //    con solo el código de barras, para cargarlo a mano. Nunca se bloquea.
    // ---------- Escaner de camara (compartido: Inventario y Venta directa) ----------
    // ZXing va vendorizado (assets/web/vendor/zxing.min.js) porque la app tiene
    // que poder abrir y leer la camara sin internet.
    let camaraEscuchando = false;
    let animacionCamaraId = null;
    let streamCamara = null;

    const FORMATOS_NATIVOS = ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "itf"];

    function crearLectorZXing() {
        const hints = new Map();
        hints.set(ZXing.DecodeHintType.TRY_HARDER, true);
        hints.set(ZXing.DecodeHintType.POSSIBLE_FORMATS, [
            ZXing.BarcodeFormat.EAN_13,
            ZXing.BarcodeFormat.EAN_8,
            ZXing.BarcodeFormat.UPC_A,
            ZXing.BarcodeFormat.UPC_E,
            ZXing.BarcodeFormat.CODE_128,
            ZXing.BarcodeFormat.CODE_39,
            ZXing.BarcodeFormat.ITF,
        ]);
        const lector = new ZXing.MultiFormatReader();
        lector.setHints(hints);
        return lector;
    }

    // alEscribirAMano es opcional: solo Inventario ofrece ese respaldo (dar de
    // alta a mano cuando no hay camara util); Venta directa no lo necesita,
    // ahi "a mano" es simplemente buscar el producto por nombre.
    function abrirEscanerCamara(alDetectar, alEscribirAMano) {
        const overlay = document.getElementById("overlay-camara-scanner");
        const video = document.getElementById("camara-scanner-video");
        const error = document.getElementById("error-camara-scanner");
        const btnManual = document.getElementById("btn-camara-scanner-manual");
        error.style.display = "none";
        marcarModoLector("");
        document.getElementById("camara-scanner-depuracion").style.display = "none";
        btnManual.style.display = alEscribirAMano ? "block" : "none";
        btnManual.onclick = alEscribirAMano
            ? () => {
                  cerrarEscanerCamara();
                  alEscribirAMano();
              }
            : null;
        overlay.classList.add("abierto");

        const restricciones = {
            video: {
                facingMode: "environment",
                width: { ideal: 1280 },
                height: { ideal: 720 },
                // Sin pedirlo, algunas camaras se quedan en el enfoque fijo
                // con el que arrancaron (a veces enfocado a lo lejos), y un
                // codigo sostenido cerca sale borroso sin que se note a simple
                // vista en la vista previa. "ideal" y no "exact": si la camara
                // no soporta esta capacidad, sigue conectando igual.
                focusMode: { ideal: "continuous" },
            },
        };

        camaraEscuchando = true;
        navigator.mediaDevices
            .getUserMedia(restricciones)
            .then((stream) => {
                if (!camaraEscuchando) {
                    // El modal se cerro mientras Windows todavia preguntaba el
                    // permiso: no dejar la camara prendida sin que se use.
                    stream.getTracks().forEach((t) => t.stop());
                    return;
                }
                streamCamara = stream;
                video.srcObject = stream;
                video.play();
                video.onloadedmetadata = () => iniciarDeteccion(video, alDetectar);
            })
            .catch((e) => {
                error.textContent =
                    "No se pudo acceder a la cámara" + (e && e.message ? `: ${e.message}` : ".");
                error.style.display = "block";
            });
    }

    function marcarModoLector(texto) {
        const el = document.getElementById("camara-scanner-modo");
        if (el) el.textContent = texto;
    }

    function iniciarDeteccion(video, alDetectar) {
        // El detector de codigo de barras integrado en Chromium (cuando esta
        // disponible: depende de si el paquete de deteccion se pudo descargar
        // alguna vez con internet) es una implementacion nativa en C++, mucho
        // mas rapida y certera que cualquier lector hecho en JavaScript puro.
        // Si no esta -- o dice que existe pero en la practica nunca entrega
        // nada, que pasa en algunos navegadores empotrados sin el paquete de
        // deteccion instalado -- se sigue con ZXing.
        if (typeof BarcodeDetector !== "undefined") {
            iniciarDeteccionNativa(video, alDetectar);
        } else {
            iniciarDeteccionZXing(video, alDetectar);
        }
    }

    function iniciarDeteccionNativa(video, alDetectar) {
        let detector;
        try {
            detector = new BarcodeDetector({ formats: FORMATOS_NATIVOS });
        } catch (e) {
            iniciarDeteccionZXing(video, alDetectar);
            return;
        }

        marcarModoLector("Lector: nativo del sistema");

        // Si el navegador dice tener BarcodeDetector pero el paquete que de
        // verdad hace la deteccion nunca se pudo descargar (pasa en
        // navegadores empotrados sin acceso al servicio de Google que lo
        // distribuye), detect() no tira un cuadro sin codigo -- tira error,
        // cuadro tras cuadro, para siempre. Sin este limite, el escaner se
        // quedaria reintentando un camino roto en vez de pasar al respaldo
        // que si funciona.
        let fallosSeguidos = 0;
        const MAX_FALLOS_SEGUIDOS = 8;

        const intentar = () => {
            if (!camaraEscuchando) return;
            detector
                .detect(video)
                .then((codigos) => {
                    fallosSeguidos = 0;
                    if (codigos.length && camaraEscuchando) {
                        const texto = codigos[0].rawValue;
                        cerrarEscanerCamara();
                        alDetectar(texto);
                        return;
                    }
                    animacionCamaraId = requestAnimationFrame(intentar);
                })
                .catch(() => {
                    fallosSeguidos += 1;
                    if (fallosSeguidos >= MAX_FALLOS_SEGUIDOS) {
                        if (camaraEscuchando) iniciarDeteccionZXing(video, alDetectar);
                        return;
                    }
                    animacionCamaraId = requestAnimationFrame(intentar);
                });
        };
        intentar();
    }

    function iniciarDeteccionZXing(video, alDetectar) {
        if (typeof ZXing === "undefined") {
            const error = document.getElementById("error-camara-scanner");
            error.textContent = "El lector de códigos no está disponible en esta instalación.";
            error.style.display = "block";
            return;
        }

        marcarModoLector("Lector: de respaldo");

        const canvas = document.createElement("canvas");
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        const lector = crearLectorZXing();
        const contenedor = document.querySelector(".camara-scanner-video-contenedor");

        // La vez pasada este recorte salio mal porque calculaba porcentajes
        // sobre video.videoWidth/videoHeight (la resolucion NATIVA de la
        // camara) como si fueran lo mismo que lo que se ve en pantalla -- pero
        // lo que se ve ya paso por object-fit:cover, que recorta la imagen
        // para que quepa en la proporcion del contenedor. El usuario confirmo
        // con la miniatura de depuracion que la captura SI esta bien (se ve
        // nitida), y que el problema es leer toda la etiqueta en vez de solo
        // el codigo -- asi que el recorte si hace falta, pero calculado bien
        // esta vez: primero se calcula cuanto de la imagen nativa es lo que
        // object-fit:cover de verdad deja ver (puede recortar de los lados o
        // de arriba/abajo segun como se comparen las proporciones), y RECIEN
        // ahi se le aplica el porcentaje de .camara-scanner-mira (10%/15% de
        // margen) a esa zona visible -- no a la imagen nativa completa.
        function calcularRecorte() {
            const rectContenedor = contenedor.getBoundingClientRect();
            const arContenedor = rectContenedor.width / rectContenedor.height;
            const arVideo = video.videoWidth / video.videoHeight;

            let visW, visH, visX, visY;
            if (arVideo > arContenedor) {
                // El video es mas ancho que el contenedor: cover recorta los lados.
                visH = video.videoHeight;
                visW = visH * arContenedor;
                visX = (video.videoWidth - visW) / 2;
                visY = 0;
            } else {
                // El video es mas alto/angosto que el contenedor: cover recorta arriba/abajo.
                visW = video.videoWidth;
                visH = visW / arContenedor;
                visX = 0;
                visY = (video.videoHeight - visH) / 2;
            }

            // Mismo inset que .camara-scanner-mira (15% arriba/abajo, 10% a los
            // lados), aplicado sobre la zona VISIBLE que se acaba de calcular.
            return {
                sx: visX + visW * 0.1,
                sy: visY + visH * 0.15,
                sw: visW * 0.8,
                sh: visH * 0.7,
            };
        }

        let cuadrosProbados = 0;
        let ultimoAviso = 0;

        // Una foto de producto real trae menos contraste del que parece a
        // simple vista (luz pareja, reflejo del empaque, ruido de la camara):
        // el negro de las barras nunca es negro puro ni el blanco del fondo es
        // blanco puro, y esa diferencia de un par de docenas de niveles de
        // gris es justo lo que separa un codigo que se lee de uno que no.
        // Estirar el contraste (el gris mas oscuro del recorte pasa a negro,
        // el mas claro a blanco, y todo lo demas se reparte en el medio) no
        // inventa informacion nueva, solo aprovecha mejor la que ya hay.
        function estirarContraste(imageData) {
            const datos = imageData.data;
            let minimo = 255;
            let maximo = 0;
            for (let i = 0; i < datos.length; i += 4) {
                // Gris por promedio simple: alcanza para esto y es mas barato
                // que una conversion de luminancia con pesos por canal.
                const gris = (datos[i] + datos[i + 1] + datos[i + 2]) / 3;
                if (gris < minimo) minimo = gris;
                if (gris > maximo) maximo = gris;
            }
            const rango = maximo - minimo;
            // Si ya casi no hay rango (imagen practicamente de un solo tono,
            // ej. mientras la camara todavia esta enfocando) estirar dividiria
            // por casi cero y exagerarian el ruido en vez de ayudar.
            if (rango < 10) return;
            const escala = 255 / rango;
            for (let i = 0; i < datos.length; i += 4) {
                for (let c = 0; c < 3; c++) {
                    datos[i + c] = Math.max(0, Math.min(255, (datos[i + c] - minimo) * escala));
                }
            }
        }

        const intentar = () => {
            if (!camaraEscuchando) return;

            if (video.videoWidth > 0) {
                const r = calcularRecorte();
                canvas.width = Math.round(r.sw);
                canvas.height = Math.round(r.sh);
                ctx.drawImage(video, r.sx, r.sy, r.sw, r.sh, 0, 0, canvas.width, canvas.height);

                const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
                estirarContraste(imageData);
                ctx.putImageData(imageData, 0, 0);

                try {
                    const luminancia = new ZXing.HTMLCanvasElementLuminanceSource(canvas);
                    const bitmap = new ZXing.BinaryBitmap(new ZXing.HybridBinarizer(luminancia));
                    const resultado = lector.decode(bitmap);
                    if (resultado && camaraEscuchando) {
                        cerrarEscanerCamara();
                        alDetectar(resultado.getText());
                        return;
                    }
                } catch (e) {
                    // NotFoundException/ChecksumException/FormatException: no hay
                    // codigo (legible) en este cuadro todavia. Es el caso normal
                    // en la mayoria de los cuadros, no un error real.
                    //
                    // Cualquier OTRA cosa (ej. SecurityError si el canvas quedara
                    // "manchado" y no se pudiera leer su contenido) antes se
                    // tragaba igual que un cuadro sin codigo, y asi el escaner se
                    // hubiera quedado "buscando" para siempre sin decir por que
                    // nunca encuentra nada. Ahora se distingue y se avisa.
                    const esperado =
                        e instanceof ZXing.NotFoundException ||
                        e instanceof ZXing.ChecksumException ||
                        e instanceof ZXing.FormatException;
                    if (!esperado) {
                        cerrarEscanerCamara();
                        const error = document.getElementById("error-camara-scanner");
                        error.textContent =
                            "El lector encontró un problema inesperado" +
                            (e && e.message ? `: ${e.message}` : ".") +
                            " Prueba escribiendo el código a mano.";
                        error.style.display = "block";
                        return;
                    }
                }

                // Contador visible: si sigue subiendo, la camara SI esta
                // entregando cuadros y el lector SI los esta probando -- solo
                // que ninguno trae un codigo legible todavia. Si se queda
                // pegado en 0, el problema esta antes de llegar al lector.
                cuadrosProbados += 1;
                if (cuadrosProbados - ultimoAviso >= 5) {
                    ultimoAviso = cuadrosProbados;
                    marcarModoLector(`Lector: de respaldo · ${cuadrosProbados} cuadros probados`);
                    // Vista de depuracion: muestra exactamente el cuadro que se
                    // le esta pasando al lector. Si esto sale negro o congelado
                    // aunque el video de arriba se vea bien, el problema esta en
                    // la captura a canvas (drawImage), no en ZXing.
                    const depuracion = document.getElementById("camara-scanner-depuracion");
                    const imgDepuracion = document.getElementById("camara-scanner-depuracion-img");
                    if (depuracion && imgDepuracion) {
                        depuracion.style.display = "block";
                        imgDepuracion.src = canvas.toDataURL("image/jpeg", 0.85);
                    }
                }
            }
            animacionCamaraId = requestAnimationFrame(intentar);
        };
        intentar();
    }

    function cerrarEscanerCamara() {
        camaraEscuchando = false;
        if (animacionCamaraId) {
            cancelAnimationFrame(animacionCamaraId);
            animacionCamaraId = null;
        }
        if (streamCamara) {
            streamCamara.getTracks().forEach((t) => t.stop());
            streamCamara = null;
        }
        const video = document.getElementById("camara-scanner-video");
        video.srcObject = null;
        document.getElementById("overlay-camara-scanner").classList.remove("abierto");
    }

    document.getElementById("btn-cancelar-camara-scanner").addEventListener("click", cerrarEscanerCamara);
    document.getElementById("overlay-camara-scanner").addEventListener("click", (e) => {
        if (e.target.id === "overlay-camara-scanner") cerrarEscanerCamara();
    });

    const overlayEscaneo = document.getElementById("overlay-escaneo");
    const inputEscaneo = document.getElementById("input-escaneo-codigo");

    function mostrarEstadoEscaneo(mensaje) {
        const el = document.getElementById("escaneo-estado");
        el.textContent = mensaje;
        el.style.display = mensaje ? "block" : "none";
    }

    function mostrarErrorEscaneo(mensaje) {
        const el = document.getElementById("error-escaneo");
        el.textContent = mensaje;
        el.style.display = mensaje ? "block" : "none";
    }

    function cerrarModalEscaneo() {
        overlayEscaneo.classList.remove("abierto");
        inputEscaneo.value = "";
        mostrarEstadoEscaneo("");
        mostrarErrorEscaneo("");
    }

    function abrirModalEscaneo() {
        mostrarEstadoEscaneo("");
        mostrarErrorEscaneo("");
        inputEscaneo.value = "";
        overlayEscaneo.classList.add("abierto");
        setTimeout(() => inputEscaneo.focus(), 50);
    }

    function procesarCodigoEscaneado(codigo) {
        codigo = codigo.trim();
        if (!codigo) return;

        mostrarErrorEscaneo("");
        mostrarEstadoEscaneo("Buscando en el inventario...");

        bridge.buscarProductoPorCodigoBarras(codigo, (json) => {
            const res = JSON.parse(json);
            if (res.encontrado) {
                cerrarModalEscaneo();
                abrirModalProduccion(res.producto);
                document.getElementById("produccion-motivo").value = "Entrada por escaneo";
                return;
            }

            mostrarEstadoEscaneo("No está en el inventario. Buscando información en línea...");
            bridge.buscarInfoExternaProducto(codigo, (jsonExterno) => {
                const externo = JSON.parse(jsonExterno);
                cerrarModalEscaneo();
                if (externo.encontrado) {
                    // El contenido neto (330 ml, 1.5 kg...) no dice en que
                    // unidad se controla el stock -- eso lo decide la tienda,
                    // no el empaque -- pero si ayuda a distinguir el tamaño
                    // exacto que se escaneo, asi que se agrega al nombre.
                    const tamano = externo.cantidad_valor
                        ? ` (${externo.cantidad_valor % 1 === 0 ? externo.cantidad_valor : externo.cantidad_valor.toFixed(2)} ${externo.cantidad_unidad})`
                        : "";
                    const nombreConTamano =
                        tamano && !externo.nombre.toLowerCase().includes(tamano.trim().toLowerCase())
                            ? externo.nombre + tamano
                            : externo.nombre;
                    abrirModal(null, {
                        codigo_barras: codigo,
                        nombre: nombreConTamano,
                        categoria_sugerida: externo.categoria_sugerida,
                        aviso: "Datos traídos de internet: revísalos antes de guardar.",
                    });
                } else {
                    abrirModal(null, {
                        codigo_barras: codigo,
                        aviso: "Código nuevo: no se encontró en el inventario ni en línea. Complétalo a mano.",
                    });
                }
            });
        });
    }

    // El boton principal abre la camara directo: es el camino rapido que se
    // usa siempre que hay una camara disponible. El modal para escribir el
    // codigo a mano (abrirModalEscaneo) queda como respaldo, alcanzable desde
    // el link "Escribir el código a mano" dentro del escaner de camara.
    document.getElementById("btn-escanear-producto").addEventListener("click", () => {
        abrirEscanerCamara((codigo) => {
            procesarCodigoEscaneado(codigo);
        }, abrirModalEscaneo);
    });
    document.getElementById("btn-cancelar-escaneo").addEventListener("click", cerrarModalEscaneo);
    overlayEscaneo.addEventListener("click", (e) => { if (e.target === overlayEscaneo) cerrarModalEscaneo(); });
    inputEscaneo.addEventListener("keydown", (e) => {
        if (e.key === "Enter") procesarCodigoEscaneado(inputEscaneo.value);
    });

    // ---------- Producción, ajuste y movimientos ----------
    let productoEnMovimiento = null;

    function abrirModalProduccion(producto) {
        productoEnMovimiento = producto;
        document.getElementById("produccion-producto").textContent = producto.nombre;
        document.getElementById("produccion-stock-actual").textContent = producto.stock;
        document.getElementById("produccion-cantidad").value = "";
        document.getElementById("produccion-motivo").value = "";
        document.getElementById("error-produccion").style.display = "none";
        document.getElementById("overlay-produccion").classList.add("abierto");
    }

    function cerrarModalProduccion() {
        document.getElementById("overlay-produccion").classList.remove("abierto");
        productoEnMovimiento = null;
    }

    document.getElementById("btn-cancelar-produccion").addEventListener("click", cerrarModalProduccion);
    document.getElementById("overlay-produccion").addEventListener("click", (e) => {
        if (e.target.id === "overlay-produccion") cerrarModalProduccion();
    });

    document.getElementById("btn-guardar-produccion").addEventListener("click", () => {
        if (!productoEnMovimiento) return;
        const cantidad = parseInt(document.getElementById("produccion-cantidad").value, 10) || 0;
        const error = document.getElementById("error-produccion");

        if (cantidad <= 0) {
            error.textContent = "La cantidad debe ser mayor a cero.";
            error.style.display = "block";
            return;
        }

        bridge.registrarProduccion(
            productoEnMovimiento.id,
            cantidad,
            document.getElementById("produccion-motivo").value,
            (json) => {
                const res = JSON.parse(json);
                if (!res.ok) {
                    error.textContent = res.error;
                    error.style.display = "block";
                    return;
                }
                cerrarModalProduccion();
                cargarInventario();
                cargarNotificaciones();
            }
        );
    });

    function abrirModalAjuste(producto) {
        productoEnMovimiento = producto;
        document.getElementById("ajuste-producto").textContent = producto.nombre;
        document.getElementById("ajuste-stock-actual").textContent = producto.stock;
        document.getElementById("ajuste-stock-real").value = producto.stock;
        document.getElementById("ajuste-motivo").value = "";
        document.getElementById("error-ajuste").style.display = "none";
        document.getElementById("overlay-ajuste").classList.add("abierto");
    }

    function cerrarModalAjuste() {
        document.getElementById("overlay-ajuste").classList.remove("abierto");
        productoEnMovimiento = null;
    }

    document.getElementById("btn-cancelar-ajuste").addEventListener("click", cerrarModalAjuste);
    document.getElementById("overlay-ajuste").addEventListener("click", (e) => {
        if (e.target.id === "overlay-ajuste") cerrarModalAjuste();
    });

    document.getElementById("btn-guardar-ajuste").addEventListener("click", () => {
        if (!productoEnMovimiento) return;
        const stockReal = parseInt(document.getElementById("ajuste-stock-real").value, 10);
        const motivo = document.getElementById("ajuste-motivo").value.trim();
        const error = document.getElementById("error-ajuste");

        if (Number.isNaN(stockReal) || stockReal < 0) {
            error.textContent = "Escribe cuántas unidades hay de verdad.";
            error.style.display = "block";
            return;
        }
        if (!motivo) {
            error.textContent = "Explica el motivo del ajuste.";
            error.style.display = "block";
            return;
        }

        bridge.registrarAjusteInventario(productoEnMovimiento.id, stockReal, motivo, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            cerrarModalAjuste();
            cargarInventario();
            cargarNotificaciones();
        });
    });

    document.getElementById("btn-ver-movimientos").addEventListener("click", () => {
        // 0 = todos los productos
        bridge.listarMovimientosInventario(0, (json) => {
            renderizarMovimientos(JSON.parse(json));
            document.getElementById("overlay-movimientos").classList.add("abierto");
        });
    });

    document.getElementById("btn-cerrar-movimientos").addEventListener("click", () => {
        document.getElementById("overlay-movimientos").classList.remove("abierto");
    });
    document.getElementById("overlay-movimientos").addEventListener("click", (e) => {
        if (e.target.id === "overlay-movimientos") e.target.classList.remove("abierto");
    });

    function renderizarMovimientos(movimientos) {
        const tbody = document.getElementById("tabla-movimientos-body");
        const vacio = document.getElementById("vacio-movimientos");
        tbody.innerHTML = "";
        vacio.style.display = movimientos.length === 0 ? "block" : "none";

        movimientos.forEach((m) => {
            const entra = m.cantidad > 0;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${m.fecha}</td>
                <td>${esc(m.producto)}</td>
                <td><span class="etiqueta-estado ${entra ? "abierta" : "cerrada"}">${m.tipo_etiqueta}</span></td>
                <td class="${entra ? "saldo-cero" : "saldo-pendiente"}">${entra ? "+" : ""}${m.cantidad}</td>
                <td>${m.stock_resultante}</td>
                <td>${esc(m.motivo)}</td>
            `;
            tbody.appendChild(tr);
        });
    }

    // ---------- Ubicaciones (catálogo compartido) ----------
    let ubicacionesData = [];
    let ubicacionEditandoId = null;

    function opcionesOrdenadas(lista) {
        return [...new Set(lista)].sort((a, b) => a.localeCompare(b, "es"));
    }

    function departamentosUnicos() {
        return opcionesOrdenadas(ubicacionesData.map((u) => u.departamento));
    }

    function municipiosDe(departamento) {
        return opcionesOrdenadas(
            ubicacionesData.filter((u) => u.departamento === departamento).map((u) => u.municipio)
        );
    }

    function llenarSelect(select, opciones, valorActual) {
        const valores = valorActual && !opciones.includes(valorActual) ? [valorActual, ...opciones] : opciones;
        select.innerHTML = valores.map((v) => `<option value="${v}">${v}</option>`).join("");
        if (valorActual) select.value = valorActual;
    }

    // Centro poblado, corregimiento y barrio salen del catálogo de Ubicaciones,
    // igual que departamento y municipio. Siguen siendo opcionales, así que
    // llevan una opción vacía delante: un desplegable sin ella obligaría a
    // elegir algo aunque el cliente no tenga barrio.
    const SIN_ESPECIFICAR = "— Sin especificar —";

    function llenarSelectOpcional(select, opciones, valorActual) {
        const valores = valorActual && !opciones.includes(valorActual) ? [valorActual, ...opciones] : opciones;
        select.innerHTML =
            `<option value="">${SIN_ESPECIFICAR}</option>` +
            valores.map((v) => `<option value="${v}">${v}</option>`).join("");
        select.value = valorActual || "";
    }

    // Cada nivel se filtra por lo elegido en los de arriba. Si arriba no hay nada
    // elegido, ese nivel no filtra: así la lista nunca sale vacía solo porque el
    // catálogo no tenga esa combinación exacta registrada.
    function opcionesNivel(campo, prefix) {
        const valor = (id) => {
            const el = document.getElementById(`${prefix}-${id}`);
            return el ? el.value : "";
        };
        const depto = valor("departamento");
        const muni = valor("municipio");
        const centro = valor("centro-poblado");
        const corregimiento = valor("corregimiento");

        let filas = ubicacionesData.filter((u) => u.departamento === depto && u.municipio === muni);
        if (campo !== "centro_poblado" && centro) {
            filas = filas.filter((u) => (u.centro_poblado || "") === centro);
        }
        if (campo === "barrio" && corregimiento) {
            filas = filas.filter((u) => (u.corregimiento || "") === corregimiento);
        }
        return opcionesOrdenadas(filas.map((u) => u[campo]).filter(Boolean));
    }

    function refrescarNivelesFinos(prefix, valores) {
        valores = valores || {};
        llenarSelectOpcional(
            document.getElementById(`${prefix}-centro-poblado`),
            opcionesNivel("centro_poblado", prefix),
            valores.centro_poblado
        );
        llenarSelectOpcional(
            document.getElementById(`${prefix}-corregimiento`),
            opcionesNivel("corregimiento", prefix),
            valores.corregimiento
        );
        llenarSelectOpcional(
            document.getElementById(`${prefix}-barrio`),
            opcionesNivel("barrio", prefix),
            valores.barrio
        );
    }

    function refrescarSelectoresUbicacionCliente(prefix, departamentoActual, municipioActual, finos) {
        const selectDepto = document.getElementById(`${prefix}-departamento`);
        const selectMuni = document.getElementById(`${prefix}-municipio`);
        const departamentos = departamentosUnicos();

        llenarSelect(selectDepto, departamentos, departamentoActual || departamentos[0] || "");
        llenarSelect(selectMuni, municipiosDe(selectDepto.value), municipioActual);
        refrescarNivelesFinos(prefix, finos);

        document
            .getElementById(`${prefix}-sin-ubicaciones`)
            .classList.toggle("visible", ubicacionesData.length === 0);
    }

    ["natural", "empresa"].forEach((prefix) => {
        document.getElementById(`${prefix}-departamento`).addEventListener("change", (e) => {
            llenarSelect(document.getElementById(`${prefix}-municipio`), municipiosDe(e.target.value), null);
            refrescarNivelesFinos(prefix);
        });
        document.getElementById(`${prefix}-municipio`).addEventListener("change", () => {
            refrescarNivelesFinos(prefix);
        });
        // Al cambiar un nivel se rehacen los de abajo, no los de arriba: si no,
        // elegir un barrio borraría el corregimiento que se acaba de escoger.
        //
        // Lo de abajo conserva su valor solo si sigue siendo válido. Sin esa
        // comprobación, al cambiar de centro poblado quedaba puesto el
        // corregimiento anterior —que ahí ya no existe— y eso dejaba la lista de
        // barrios vacía.
        const rehacerNivel = (campo, id) => {
            const select = document.getElementById(`${prefix}-${id}`);
            const opciones = opcionesNivel(campo, prefix);
            llenarSelectOpcional(select, opciones, opciones.includes(select.value) ? select.value : "");
        };

        document.getElementById(`${prefix}-centro-poblado`).addEventListener("change", () => {
            rehacerNivel("corregimiento", "corregimiento");
            rehacerNivel("barrio", "barrio");
        });
        document.getElementById(`${prefix}-corregimiento`).addEventListener("change", () => {
            rehacerNivel("barrio", "barrio");
        });
    });

    // El catalogo es una tabla, con una columna que dice a que zona pertenece cada
    // lugar. La zona se elige al crear la ubicacion, no fila por fila.
    let zonasSimples = [];

    function renderizarUbicaciones() {
        const filtro = document.getElementById("input-buscar-ubicacion").value.trim().toLowerCase();
        const ubicaciones = filtro
            ? ubicacionesData.filter((u) =>
                  [u.zona, u.departamento, u.municipio, u.centro_poblado, u.corregimiento, u.barrio]
                      .filter(Boolean)
                      .some((v) => v.toLowerCase().includes(filtro))
              )
            : ubicacionesData;

        const tbody = document.getElementById("tabla-ubicaciones-body");
        const vacio = document.getElementById("vacio-ubicaciones");
        const vacioBusqueda = document.getElementById("vacio-busqueda-ubicaciones");
        tbody.innerHTML = "";

        if (ubicacionesData.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (ubicaciones.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        ubicaciones.forEach((u) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${
                    u.zona
                        ? `<span class="badge-zona">${esc(u.zona)}</span>`
                        : `<span class="sin-numero">Sin zona</span>`
                }</td>
                <td>${esc(u.departamento) || "-"}</td>
                <td>${esc(u.municipio) || "-"}</td>
                <td>${esc(u.centro_poblado) || "-"}</td>
                <td>${esc(u.corregimiento) || "-"}</td>
                <td>${esc(u.barrio) || "-"}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-editar" data-id="${u.id}" title="Editar">${ICONO_EDITAR}</button>
                        <button class="btn-icono-eliminar" data-id="${u.id}" title="Eliminar">${ICONO_ELIMINAR}</button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const u = ubicacionesData.find((x) => x.id === parseInt(btn.dataset.id, 10));
                if (u) abrirModalUbicacion(u);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarUbicacion(parseInt(btn.dataset.id, 10), () => cargarUbicaciones());
            });
        });
    }

    function cargarUbicaciones() {
        bridge.listarZonasSimples((json) => {
            zonasSimples = JSON.parse(json);
        });
        bridge.listarUbicacionesConZona((json) => {
            ubicacionesData = JSON.parse(json);
            renderizarUbicaciones();
            poblarFiltroUbicacion("persona");
        });
    }

    document.getElementById("input-buscar-ubicacion").addEventListener("input", alDejarDeEscribir(renderizarUbicaciones));

    // ----- Modal de zona: solo el nombre -----
    const overlayZona = document.getElementById("overlay-zona");

    function abrirModalZona() {
        document.getElementById("zona-nombre").value = "";
        document.getElementById("error-zona").style.display = "none";
        overlayZona.classList.add("abierto");
    }

    const cerrarModalZona = () => overlayZona.classList.remove("abierto");

    document.getElementById("btn-nueva-zona").addEventListener("click", abrirModalZona);
    document.getElementById("btn-cancelar-zona").addEventListener("click", cerrarModalZona);
    overlayZona.addEventListener("click", (e) => { if (e.target === overlayZona) cerrarModalZona(); });

    document.getElementById("btn-guardar-zona").addEventListener("click", () => {
        const error = document.getElementById("error-zona");
        const nombre = document.getElementById("zona-nombre").value.trim();
        if (!nombre) {
            error.textContent = "Ponle un nombre a la zona.";
            error.style.display = "block";
            return;
        }
        bridge.crearZona(nombre, "", (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            cerrarModalZona();
            cargarUbicaciones();
        });
    });

    // ----- Modal de ubicacion -----
    const overlayUbicacion = document.getElementById("overlay-ubicacion");

    function abrirModalUbicacion(ubicacion) {
        ubicacionEditandoId = ubicacion ? ubicacion.id : null;
        document.getElementById("titulo-modal-ubicacion").textContent = ubicacion ? "Editar ubicación" : "Nueva ubicación";
        document.getElementById("btn-guardar-ubicacion").textContent = ubicacion ? "Guardar cambios" : "Guardar";

        // La zona se elige aqui: es el unico momento en que hace falta decidirla.
        const select = document.getElementById("ubicacion-zona");
        select.innerHTML =
            `<option value="">Sin zona</option>` +
            zonasSimples.map((z) => `<option value="${z.id}">${esc(z.nombre)}</option>`).join("");
        select.value = ubicacion && ubicacion.zona_id ? String(ubicacion.zona_id) : "";

        document.getElementById("ubicacion-departamento").value = ubicacion ? ubicacion.departamento : "";
        document.getElementById("ubicacion-municipio").value = ubicacion ? ubicacion.municipio : "";
        document.getElementById("ubicacion-centro-poblado").value = ubicacion ? ubicacion.centro_poblado || "" : "";
        document.getElementById("ubicacion-corregimiento").value = ubicacion ? ubicacion.corregimiento || "" : "";
        document.getElementById("ubicacion-barrio").value = ubicacion ? ubicacion.barrio || "" : "";
        document.getElementById("error-ubicacion").style.display = "none";

        overlayUbicacion.classList.add("abierto");
    }
    const cerrarModalUbicacion = () => overlayUbicacion.classList.remove("abierto");

    document.getElementById("btn-nueva-ubicacion").addEventListener("click", () => abrirModalUbicacion(null));
    document.getElementById("btn-cancelar-ubicacion").addEventListener("click", cerrarModalUbicacion);
    overlayUbicacion.addEventListener("click", (e) => { if (e.target === overlayUbicacion) cerrarModalUbicacion(); });

    document.getElementById("btn-guardar-ubicacion").addEventListener("click", () => {
        const error = document.getElementById("error-ubicacion");
        const datos = {
            zona_id: parseInt(document.getElementById("ubicacion-zona").value, 10) || 0,
            departamento: document.getElementById("ubicacion-departamento").value.trim(),
            municipio: document.getElementById("ubicacion-municipio").value.trim(),
            centro_poblado: document.getElementById("ubicacion-centro-poblado").value.trim(),
            corregimiento: document.getElementById("ubicacion-corregimiento").value.trim(),
            barrio: document.getElementById("ubicacion-barrio").value.trim(),
        };

        const alTerminar = (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            // Se queda abierto al crear: casi siempre se cargan varias seguidas de
            // la misma zona, y cerrarlo obligaria a volver a entrar cada vez.
            if (ubicacionEditandoId === null) {
                ["departamento", "municipio", "centro-poblado", "corregimiento", "barrio"].forEach((c) => {
                    document.getElementById(`ubicacion-${c}`).value = "";
                });
                document.getElementById("ubicacion-departamento").focus();
            } else {
                cerrarModalUbicacion();
            }
            cargarUbicaciones();
        };

        if (ubicacionEditandoId !== null) {
            bridge.editarUbicacion(ubicacionEditandoId, JSON.stringify(datos), alTerminar);
        } else {
            bridge.crearUbicacion(JSON.stringify(datos), alTerminar);
        }
    });

    // ---------- Clientes ----------
    let clientesData = [];
    let clienteEditandoId = null;

    function personasUnificadas() {
        return [...clientesData].sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
    }

    // El filtro se aplica aparte de pintar, para que imprimir use exactamente el
    // mismo criterio que la pantalla y no dos copias que se puedan desincronizar.
    function personasEnPantalla() {
        // Sin tildes: nadie va a escribir «Martínez» con acento para buscarlo, y
        // hasta ahora sin el acento no aparecia.
        const filtro = normalizarBusqueda(document.getElementById("input-buscar-persona").value.trim());
        const zona = document.getElementById("filtro-persona-zona").value;
        const filtroUbicacion = leerFiltroUbicacion("persona");
        return personasUnificadas()
            .filter((p) => !zona || (p.zona || "") === zona)
            .filter(
                (p) =>
                    !filtro ||
                    normalizarBusqueda(p.nombre).includes(filtro) ||
                    normalizarBusqueda(p.identificacion).includes(filtro)
            )
            .filter((p) => coincideFiltroUbicacion(p, filtroUbicacion));
    }

    function renderizarPersonas() {
        poblarFiltroZonaPersonas();

        const todas = personasUnificadas();
        const personas = personasEnPantalla();

        const tbody = document.getElementById("tabla-personas-body");
        const vacio = document.getElementById("vacio-personas");
        const vacioBusqueda = document.getElementById("vacio-busqueda-personas");
        tbody.innerHTML = "";

        if (todas.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (personas.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        const ojo = ICONO_VER;
        const lapiz = ICONO_EDITAR;
        const tacho = ICONO_ELIMINAR;

        personas.forEach((p) => {
            const tipo = `<span class="badge-tipo-cliente ${p.tipo}">${p.tipo === "empresa" ? "Empresa" : "Natural"}</span>`;
            const documento = `${ETIQUETAS_TIPO_DOCUMENTO[p.tipo_documento] || p.tipo_documento} ${p.identificacion}`;
            // El bloqueo se ve aqui para que no sorprenda al intentar la venta.
            const marcaBloqueo = p.bloqueado
                ? ` <span class="badge-bloqueado" title="No se le pueden hacer ventas hasta que abone lo vencido">Bloqueado</span>`
                : "";
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${p.nombre}${marcaBloqueo}</td>
                <td>
                    <span class="badge-zona">${p.es_reparto ? "Reparto" : "Mostrador"}</span>
                </td>
                <td>${tipo}</td>
                <td>${documento}</td>
                <td>${p.telefono || "-"}</td>
                <td>${p.municipio}, ${p.departamento}</td>
                <td>${
                    p.zona
                        ? `<span class="badge-zona">${esc(p.zona)}</span>`
                        : `<span class="sin-numero">Sin zona</span>`
                }</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver btn-historial-cliente" data-id="${p.id}" title="Ver historial de compras">${ojo}</button>
                        <button class="btn-icono-editar" data-id="${p.id}" title="Editar">${lapiz}</button>
                        <button class="btn-icono-eliminar" data-id="${p.id}" title="Eliminar">${tacho}</button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        const buscar = (btn) => clientesData.find((x) => x.id === parseInt(btn.dataset.id, 10));

        tbody.querySelectorAll(".btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => {
                const v = buscar(btn);
                if (!v) return;
                abrirHistorialCliente(v);
            });
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const persona = buscar(btn);
                if (!persona) return;
                if (persona.tipo === "empresa") abrirModalEmpresa(persona);
                else abrirModalNatural(persona);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                // El borrado puede negarse: un cliente con movimientos deja
                // documentos sin dueño. Antes la negativa era una excepcion que
                // moria en el puente y el boton parecia no hacer nada.
                const alTerminar = (json) => {
                    const r = JSON.parse(json);
                    if (!r.ok) {
                        mostrarAviso(r.titulo, r.error, r.detalles);
                        return;
                    }
                    cargarClientes();
                };
                bridge.eliminarCliente(id, alTerminar);
            });
        });
    }

    // ---------- Historial de compras de un cliente ----------
    const overlayHistorialCliente = document.getElementById("overlay-historial-cliente");

    function abrirHistorialCliente(cliente) {
        document.getElementById("historial-cliente-nombre").textContent = cliente.nombre;
        document.getElementById("historial-cliente-cuerpo").innerHTML = `<p class="ayuda-modal">Cargando...</p>`;
        overlayHistorialCliente.classList.add("abierto");

        bridge.obtenerHistorialCliente(cliente.id, (json) => {
            const ventas = JSON.parse(json);
            const cuerpo = document.getElementById("historial-cliente-cuerpo");
            if (ventas.length === 0) {
                cuerpo.innerHTML = `<p class="ayuda-modal">Este cliente todavía no tiene compras registradas.</p>`;
                return;
            }
            cuerpo.innerHTML = ventas
                .map(
                    (v) => `
                    <div class="fila-historial-compra">
                        <div class="fila-historial-compra-cabecera">
                            <strong>Factura ${v.consecutivo}</strong>
                            <span>${v.fecha}</span>
                            <span>${formatoMoneda(v.total)}</span>
                        </div>
                        <div class="fila-historial-compra-items">
                            ${v.items.map((it) => `${it.cantidad}× ${esc(it.producto)}`).join(", ")}
                        </div>
                    </div>`
                )
                .join("");
        });
    }

    document.getElementById("btn-cerrar-historial-cliente").addEventListener("click", () => {
        overlayHistorialCliente.classList.remove("abierto");
    });
    overlayHistorialCliente.addEventListener("click", (e) => {
        if (e.target === overlayHistorialCliente) overlayHistorialCliente.classList.remove("abierto");
    });

    const renderizarClientes = renderizarPersonas;

    function cargarPersonas() {
        mostrarVistaPersonas();
        cargarZonasParaFichas();
        cargarClientes();
        // Los filtros de ubicacion se llenan del catalogo: sin esto quedarian
        // vacios hasta que alguien pasara por la seccion Ubicaciones.
        if (ubicacionesData.length === 0) cargarUbicaciones();
        else poblarFiltroUbicacion("persona");
    }

    function cargarClientes() {
        bridge.listarClientes((json) => {
            clientesData = JSON.parse(json);
            renderizarClientes();
        });
    }

    document.getElementById("input-buscar-persona").addEventListener("input", alDejarDeEscribir(renderizarPersonas));
    document.getElementById("filtro-persona-zona").addEventListener("change", renderizarPersonas);

    // Las zonas del filtro salen de la gente que hay, no de un listado aparte:
    // asi el filtro nunca ofrece una zona en la que no hay nadie.
    function poblarFiltroZonaPersonas() {
        const select = document.getElementById("filtro-persona-zona");
        const actual = select.value;
        const zonas = [...new Set(personasUnificadas().map((p) => p.zona).filter(Boolean))].sort(
            (a, b) => a.localeCompare(b, "es")
        );
        select.innerHTML =
            `<option value="">Todas</option>` +
            zonas.map((z) => `<option value="${esc(z)}">${esc(z)}</option>`).join("");
        select.value = zonas.includes(actual) ? actual : "";
    }

    document.getElementById("btn-nuevo-cliente-natural").addEventListener("click", () => {
        contenedorNuevoCliente.classList.remove("abierto");
        abrirModalNatural(null);
    });
    document.getElementById("btn-nuevo-cliente-empresa").addEventListener("click", () => {
        contenedorNuevoCliente.classList.remove("abierto");
        abrirModalEmpresa(null);
    });

    // La Ubicacion solo importa si se le va a llevar el pedido a domicilio; a un
    // cliente de mostrador (la mayoria en una tienda de barrio) le sobra ese
    // formulario, y encima pide escoger de un catalogo de Ubicaciones que casi
    // nadie llena de entrada. Se muestra/oculta segun el checkbox de reparto.
    function alternarBloqueUbicacionCliente(prefijo) {
        const marcado = document.getElementById(`${prefijo}-es-reparto`).checked;
        document.getElementById(`${prefijo}-bloque-ubicacion`).style.display = marcado ? "" : "none";
    }
    document.getElementById("natural-es-reparto").addEventListener("change", () => alternarBloqueUbicacionCliente("natural"));
    document.getElementById("empresa-es-reparto").addEventListener("change", () => alternarBloqueUbicacionCliente("empresa"));

    // ----- Modal Persona natural -----
    const overlayNatural = document.getElementById("overlay-cliente-natural");

    function abrirModalNatural(cliente) {
        clienteEditandoId = cliente ? cliente.id : null;
        document.getElementById("titulo-modal-cliente-natural").textContent = cliente
            ? "Editar cliente · Persona natural"
            : "Nuevo cliente · Persona natural";
        document.getElementById("btn-guardar-cliente-natural").textContent = cliente ? "Guardar cambios" : "Guardar";

        document.getElementById("natural-nombre").value = cliente ? cliente.nombre : "";
        document.getElementById("natural-tipo-documento").value = cliente ? cliente.tipo_documento : "CC";
        document.getElementById("natural-identificacion").value = cliente ? cliente.identificacion : "";
        document.getElementById("natural-telefono").value = cliente ? cliente.telefono : "";
        document.getElementById("natural-telefono-alterno").value = cliente ? cliente.telefono_alterno || "" : "";
        document.getElementById("natural-es-reparto").checked = cliente ? !!cliente.es_reparto : false;
        // Los tres niveles finos se pasan aqui para que el desplegable ya se
        // abra con lo que tenia el registro, aunque esa combinacion ya no este
        // en el catalogo de Ubicaciones.
        refrescarSelectoresUbicacionCliente(
            "natural",
            cliente ? cliente.departamento : "",
            cliente ? cliente.municipio : "",
            cliente
                ? {
                      centro_poblado: cliente.centro_poblado || "",
                      corregimiento: cliente.corregimiento || "",
                      barrio: cliente.barrio || "",
                  }
                : null
        );
        llenarSelectZona("natural-zona", cliente ? cliente.zona : "");
        document.getElementById("natural-direccion").value = cliente ? cliente.direccion : "";
        document.getElementById("natural-referencia").value = cliente ? cliente.referencia || "" : "";
        alternarBloqueUbicacionCliente("natural");
        document.getElementById("error-cliente-natural").style.display = "none";

        overlayNatural.classList.add("abierto");
    }
    const cerrarModalNatural = () => overlayNatural.classList.remove("abierto");
    overlayNatural.addEventListener("click", (e) => { if (e.target === overlayNatural) cerrarModalNatural(); });

    document.getElementById("btn-guardar-cliente-natural").addEventListener("click", () => {
        const errorEl = document.getElementById("error-cliente-natural");
        errorEl.style.display = "none";

        const nombre = document.getElementById("natural-nombre").value.trim();
        const identificacion = document.getElementById("natural-identificacion").value.trim();
        const esReparto = document.getElementById("natural-es-reparto").checked;
        const direccion = document.getElementById("natural-direccion").value.trim();

        if (!nombre || !identificacion) {
            errorEl.textContent = "El nombre y el número de documento son obligatorios.";
            errorEl.style.display = "block";
            return;
        }
        if (esReparto && !direccion) {
            errorEl.textContent = "Un cliente de reparto necesita al menos una dirección para entregarle.";
            errorEl.style.display = "block";
            return;
        }

        const datos = {
            tipo: "natural",
            nombre,
            tipo_documento: document.getElementById("natural-tipo-documento").value,
            identificacion,
            telefono: document.getElementById("natural-telefono").value.trim(),
            telefono_alterno: document.getElementById("natural-telefono-alterno").value.trim(),
            es_reparto: esReparto,
            departamento: document.getElementById("natural-departamento").value,
            municipio: document.getElementById("natural-municipio").value,
            centro_poblado: document.getElementById("natural-centro-poblado").value.trim(),
            corregimiento: document.getElementById("natural-corregimiento").value.trim(),
            barrio: document.getElementById("natural-barrio").value.trim(),
            zona: document.getElementById("natural-zona").value.trim(),
            direccion,
            referencia: document.getElementById("natural-referencia").value.trim(),
        };

        const alTerminar = () => {
            cerrarModalNatural();
            cargarClientes();
        };
        const alFallar = (json) => {
            const res = JSON.parse(json || "{}");
            errorEl.textContent = res.error || "No se pudo guardar el cliente.";
            errorEl.style.display = "block";
        };

        if (clienteEditandoId !== null) {
            bridge.editarCliente(clienteEditandoId, JSON.stringify(datos), (json) => {
                const res = JSON.parse(json || "{}");
                if (res && res.ok === false) return alFallar(json);
                alTerminar();
            });
        } else {
            bridge.crearCliente(JSON.stringify(datos), (json) => {
                const res = JSON.parse(json || "{}");
                if (res && res.ok === false) return alFallar(json);
                alTerminar();
            });
        }
    });

    // ----- Modal Empresa -----
    const overlayEmpresa = document.getElementById("overlay-cliente-empresa");

    function abrirModalEmpresa(cliente) {
        clienteEditandoId = cliente ? cliente.id : null;
        document.getElementById("titulo-modal-cliente-empresa").textContent = cliente
            ? "Editar cliente · Empresa"
            : "Nuevo cliente · Empresa";
        document.getElementById("btn-guardar-cliente-empresa").textContent = cliente ? "Guardar cambios" : "Guardar";

        document.getElementById("empresa-nombre").value = cliente ? cliente.nombre : "";
        document.getElementById("empresa-nit").value = cliente ? cliente.identificacion : "";
        document.getElementById("empresa-representante").value = cliente ? cliente.representante || "" : "";
        document.getElementById("empresa-telefono").value = cliente ? cliente.telefono : "";
        document.getElementById("empresa-correo").value = cliente ? cliente.correo || "" : "";
        document.getElementById("empresa-es-reparto").checked = cliente ? !!cliente.es_reparto : false;
        // Los tres niveles finos se pasan aqui para que el desplegable ya se
        // abra con lo que tenia el registro, aunque esa combinacion ya no este
        // en el catalogo de Ubicaciones.
        refrescarSelectoresUbicacionCliente(
            "empresa",
            cliente ? cliente.departamento : "",
            cliente ? cliente.municipio : "",
            cliente
                ? {
                      centro_poblado: cliente.centro_poblado || "",
                      corregimiento: cliente.corregimiento || "",
                      barrio: cliente.barrio || "",
                  }
                : null
        );
        llenarSelectZona("empresa-zona", cliente ? cliente.zona : "");
        document.getElementById("empresa-direccion").value = cliente ? cliente.direccion : "";
        document.getElementById("empresa-referencia").value = cliente ? cliente.referencia || "" : "";
        alternarBloqueUbicacionCliente("empresa");
        document.getElementById("error-cliente-empresa").style.display = "none";

        overlayEmpresa.classList.add("abierto");
    }
    const cerrarModalEmpresa = () => overlayEmpresa.classList.remove("abierto");
    overlayEmpresa.addEventListener("click", (e) => { if (e.target === overlayEmpresa) cerrarModalEmpresa(); });

    document.getElementById("btn-guardar-cliente-empresa").addEventListener("click", () => {
        const errorEl = document.getElementById("error-cliente-empresa");
        errorEl.style.display = "none";

        const nombre = document.getElementById("empresa-nombre").value.trim();
        const nit = document.getElementById("empresa-nit").value.trim();
        const esReparto = document.getElementById("empresa-es-reparto").checked;
        const direccion = document.getElementById("empresa-direccion").value.trim();

        if (!nombre || !nit) {
            errorEl.textContent = "El nombre de la empresa y el NIT son obligatorios.";
            errorEl.style.display = "block";
            return;
        }
        if (esReparto && !direccion) {
            errorEl.textContent = "Un cliente de reparto necesita al menos una dirección para entregarle.";
            errorEl.style.display = "block";
            return;
        }

        const datos = {
            tipo: "empresa",
            nombre,
            tipo_documento: "NIT",
            identificacion: nit,
            telefono: document.getElementById("empresa-telefono").value.trim(),
            telefono_alterno: "",
            es_reparto: document.getElementById("empresa-es-reparto").checked,
            representante: document.getElementById("empresa-representante").value.trim(),
            correo: document.getElementById("empresa-correo").value.trim(),
            departamento: document.getElementById("empresa-departamento").value,
            municipio: document.getElementById("empresa-municipio").value,
            centro_poblado: document.getElementById("empresa-centro-poblado").value.trim(),
            corregimiento: document.getElementById("empresa-corregimiento").value.trim(),
            barrio: document.getElementById("empresa-barrio").value.trim(),
            zona: document.getElementById("empresa-zona").value.trim(),
            direccion: document.getElementById("empresa-direccion").value.trim(),
            referencia: document.getElementById("empresa-referencia").value.trim(),
        };

        const alTerminar = () => {
            cerrarModalEmpresa();
            cargarClientes();
        };
        const alFallar = (json) => {
            const res = JSON.parse(json || "{}");
            errorEl.textContent = res.error || "No se pudo guardar el cliente.";
            errorEl.style.display = "block";
        };

        if (clienteEditandoId !== null) {
            bridge.editarCliente(clienteEditandoId, JSON.stringify(datos), (json) => {
                const res = JSON.parse(json || "{}");
                if (res && res.ok === false) return alFallar(json);
                alTerminar();
            });
        } else {
            bridge.crearCliente(JSON.stringify(datos), (json) => {
                const res = JSON.parse(json || "{}");
                if (res && res.ok === false) return alFallar(json);
                alTerminar();
            });
        }
    });

    document.querySelectorAll(".btn-cancelar-cliente").forEach((btn) => {
        btn.addEventListener("click", () => {
            cerrarModalNatural();
            cerrarModalEmpresa();
        });
    });

    // ---------- Filtros de ubicación (Clientes) ----------
    // Las opciones salen siempre del catálogo de Ubicaciones (ubicacionesData),
    // no de los clientes ya cargados, para que aparezcan apenas se registre
    // una ubicación aunque todavía nadie la esté usando.
    function poblarFiltroUbicacion(prefix) {
        const deptoSelect = document.getElementById(`filtro-${prefix}-departamento`);
        const muniSelect = document.getElementById(`filtro-${prefix}-municipio`);
        const centroSelect = document.getElementById(`filtro-${prefix}-centro-poblado`);
        const corSelect = document.getElementById(`filtro-${prefix}-corregimiento`);

        const deptoActual = deptoSelect.value;
        const muniActual = muniSelect.value;
        const centroActual = centroSelect.value;
        const corActual = corSelect.value;

        // Cada nivel ofrece solo lo que cabe dentro de lo ya elegido arriba.
        const departamentos = departamentosUnicos();
        const baseMunicipios = deptoActual ? ubicacionesData.filter((u) => u.departamento === deptoActual) : ubicacionesData;
        const municipios = opcionesOrdenadas(baseMunicipios.map((u) => u.municipio));
        const baseCentros = muniActual ? baseMunicipios.filter((u) => u.municipio === muniActual) : baseMunicipios;
        const centros = opcionesOrdenadas(baseCentros.map((u) => u.centro_poblado).filter(Boolean));
        const baseCorregimientos = centroActual
            ? baseCentros.filter((u) => u.centro_poblado === centroActual)
            : baseCentros;
        const corregimientos = opcionesOrdenadas(baseCorregimientos.map((u) => u.corregimiento).filter(Boolean));

        const construirOpciones = (lista) =>
            `<option value="">Todos</option>` + lista.map((v) => `<option value="${v}">${v}</option>`).join("");

        deptoSelect.innerHTML = construirOpciones(departamentos);
        muniSelect.innerHTML = construirOpciones(municipios);
        centroSelect.innerHTML = construirOpciones(centros);
        corSelect.innerHTML = construirOpciones(corregimientos);

        // Si lo que estaba elegido ya no cabe en la nueva lista, se vuelve a
        // "Todos" en vez de quedarse filtrando por algo que no se ve.
        deptoSelect.value = departamentos.includes(deptoActual) ? deptoActual : "";
        muniSelect.value = municipios.includes(muniActual) ? muniActual : "";
        centroSelect.value = centros.includes(centroActual) ? centroActual : "";
        corSelect.value = corregimientos.includes(corActual) ? corActual : "";
    }

    function leerFiltroUbicacion(prefix) {
        return {
            departamento: document.getElementById(`filtro-${prefix}-departamento`).value,
            municipio: document.getElementById(`filtro-${prefix}-municipio`).value,
            centro_poblado: document.getElementById(`filtro-${prefix}-centro-poblado`).value,
            corregimiento: document.getElementById(`filtro-${prefix}-corregimiento`).value,
        };
    }

    function coincideFiltroUbicacion(item, filtro) {
        if (filtro.departamento && item.departamento !== filtro.departamento) return false;
        if (filtro.municipio && item.municipio !== filtro.municipio) return false;
        if (filtro.centro_poblado && item.centro_poblado !== filtro.centro_poblado) return false;
        if (filtro.corregimiento && item.corregimiento !== filtro.corregimiento) return false;
        return true;
    }

    [{ prefix: "persona", renderizar: () => renderizarPersonas() }].forEach(({ prefix, renderizar }) => {
        const CAMPOS_UBICACION = ["departamento", "municipio", "centro-poblado", "corregimiento"];

        CAMPOS_UBICACION.forEach((campo) => {
            document.getElementById(`filtro-${prefix}-${campo}`).addEventListener("change", () => {
                poblarFiltroUbicacion(prefix);
                renderizar();
            });
        });

        document.getElementById(`btn-limpiar-filtros-${prefix}`).addEventListener("click", () => {
            CAMPOS_UBICACION.forEach((campo) => {
                document.getElementById(`filtro-${prefix}-${campo}`).value = "";
            });
            poblarFiltroUbicacion(prefix);
            renderizar();
        });
    });

    function inicialesDeNombre(nombre) {
        return nombre
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map((p) => p.charAt(0).toUpperCase())
            .join("");
    }

    // ---------- Buscador de cliente ----------
    // Reemplaza el <select> plano de elegir cliente en los modales de venta.
    // Busca por nombre, documento, teléfono o zona a la vez y muestra el
    // resultado con datos suficientes para distinguir homónimos.
    function normalizarBusqueda(texto) {
        return String(texto || "")
            .normalize("NFD")
            .replace(/[̀-ͯ]/g, "") // quita los acentos ya separados por NFD
            .toLowerCase();
    }

    function resaltarCoincidencia(texto, consulta) {
        const original = String(texto || "");
        if (!consulta) return esc(original);
        const normOriginal = normalizarBusqueda(original);
        const normConsulta = normalizarBusqueda(consulta);
        const i = normOriginal.indexOf(normConsulta);
        if (i === -1) return esc(original);
        return (
            esc(original.slice(0, i)) +
            "<mark>" + esc(original.slice(i, i + consulta.length)) + "</mark>" +
            esc(original.slice(i + consulta.length))
        );
    }

    function crearBuscadorCliente(prefijo) {
        const input = document.getElementById(`${prefijo}-cliente-input`);
        const lista = document.getElementById(`${prefijo}-cliente-lista`);
        const btnLimpiar = document.getElementById(`${prefijo}-cliente-limpiar`);
        const contenedor = document.getElementById(`buscador-cliente-${prefijo}`);

        let clientes = [];
        let seleccionado = null;
        let resultados = [];
        let resaltado = -1;

        const CAMPOS_BUSQUEDA = [
            "nombre", "identificacion", "telefono", "telefono_alterno",
            "zona", "municipio", "departamento", "barrio", "direccion", "representante",
        ];

        function buscar(consulta) {
            const q = normalizarBusqueda(consulta.trim());
            if (!q) return clientes.slice(0, 30);
            return clientes
                .filter((c) => CAMPOS_BUSQUEDA.some((campo) => c[campo] && normalizarBusqueda(c[campo]).includes(q)))
                .slice(0, 30);
        }

        function renderizarLista() {
            if (resultados.length === 0) {
                lista.innerHTML = `<div class="buscador-cliente-vacio">Sin resultados.</div>`;
            } else {
                const q = input.value.trim();
                lista.innerHTML = resultados
                    .map((c, i) => {
                        const etiquetaTipo = c.tipo === "empresa" ? "Empresa" : "Natural";
                        const linea2 = [
                            resaltarCoincidencia(c.identificacion, q),
                            c.telefono ? resaltarCoincidencia(c.telefono, q) : "",
                            c.zona ? resaltarCoincidencia(c.zona, q) : "",
                            c.municipio ? esc(c.municipio) : "",
                        ].filter(Boolean).join(" · ");
                        return `
                            <div class="buscador-cliente-item ${i === resaltado ? "activo" : ""}" data-id="${c.id}">
                                <div class="buscador-cliente-item-fila1">
                                    <span class="buscador-cliente-nombre">${resaltarCoincidencia(c.nombre, q)}</span>
                                    <span class="badge-tipo-cliente ${c.tipo}">${etiquetaTipo}</span>
                                </div>
                                <div class="buscador-cliente-item-fila2">${linea2}</div>
                            </div>`;
                    })
                    .join("");
                lista.querySelectorAll(".buscador-cliente-item").forEach((el) => {
                    // mousedown y no click: dispara antes del blur del input, que si no
                    // cerraría la lista primero y el clic caería sobre nada.
                    el.addEventListener("mousedown", (e) => {
                        e.preventDefault();
                        seleccionar(parseInt(el.dataset.id, 10));
                    });
                });
            }
            lista.classList.add("abierta");
        }

        function abrir() {
            resultados = buscar(input.value);
            resaltado = resultados.length ? 0 : -1;
            renderizarLista();
        }

        function cerrar() {
            lista.classList.remove("abierta");
        }

        function seleccionar(id) {
            const c = clientes.find((x) => x.id === id);
            if (!c) return;
            seleccionado = c;
            input.value = `${c.nombre} — ${c.identificacion}`;
            input.readOnly = true;
            btnLimpiar.style.display = "flex";
            cerrar();
        }

        function limpiar() {
            seleccionado = null;
            input.value = "";
            input.readOnly = false;
            btnLimpiar.style.display = "none";
            input.focus();
        }

        input.addEventListener("input", abrir);
        input.addEventListener("focus", () => {
            if (!seleccionado) abrir();
        });
        input.addEventListener("keydown", (e) => {
            if (seleccionado) return;
            if (e.key === "ArrowDown") {
                e.preventDefault();
                if (!lista.classList.contains("abierta")) return abrir();
                resaltado = Math.min(resaltado + 1, resultados.length - 1);
                renderizarLista();
            } else if (e.key === "ArrowUp") {
                e.preventDefault();
                resaltado = Math.max(resaltado - 1, 0);
                renderizarLista();
            } else if (e.key === "Enter") {
                e.preventDefault();
                if (resaltado >= 0 && resultados[resaltado]) seleccionar(resultados[resaltado].id);
            } else if (e.key === "Escape") {
                cerrar();
            }
        });
        btnLimpiar.addEventListener("click", limpiar);
        document.addEventListener("click", (e) => {
            if (!contenedor.contains(e.target)) cerrar();
        });

        return {
            cargar(listaClientes) {
                clientes = listaClientes;
            },
            resetear() {
                limpiar();
            },
            obtenerId() {
                return seleccionado ? seleccionado.id : null;
            },
        };
    }

    const buscadorClienteDirecta = crearBuscadorCliente("directa");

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
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(empresa.nit)}</span></div>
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
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(empresa.nit)}</span></div>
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

    function prepararFactura(datos) {
        // Un abono no es una factura con un renglon: es otro documento, con la
        // factura que se esta pagando al lado y sus dos cifras en el pie.
        if (datos.tipo_documento === "abono") {
            document.getElementById("area-imprimible-factura").innerHTML = hojaAbono(datos);
            activarAreaImprimible("area-imprimible-factura");
            return;
        }
        const hojas = repartirEnHojas(datos.items);
        document.getElementById("area-imprimible-factura").innerHTML = hojas
            .map((items, i) => hojaFactura(datos, items, i, hojas.length))
            .join("");
        activarAreaImprimible("area-imprimible-factura");
    }

    // El documento se pide de tres formas distintas (por venta, por número de recibo
    // o por ciclo de mercancía), pero se dibuja y se imprime siempre igual.
    function conDocumento(pedir, alListo) {
        pedir((json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;
            prepararFactura(datos);
            alListo(datos);
        });
    }

    function nombreArchivoDocumento(datos) {
        const quien = (datos.cliente.nombre || "documento").trim().replace(/\s+/g, "_");
        const clase = datos.titulo_numero && datos.titulo_numero.startsWith("ENTREGA") ? "Entrega" : "Factura";
        return `${clase}_${datos.consecutivo}_${quien}`;
    }
    // ---------- Configuración ----------

    function cargarConfiguracion() {
        bridge.obtenerConfiguracion((json) => {
            const c = JSON.parse(json);
            const campo = document.getElementById("config-dias-plazo");
            campo.value = c.dias_plazo_fiado;
            campo.min = c.plazo_minimo;
            campo.max = c.plazo_maximo;
            document.getElementById("error-config-plazo").style.display = "none";
            document.getElementById("ok-config-plazo").style.display = "none";

            // La confirmacion de borrado no se hereda entre visitas: si quedara
            // escrita, volver a Configuracion dejaria el boton ya armado.
            reiniciarConfirmacionBorrado();
        });
    }

    // ----- Borrar la base de datos -----
    // El boton solo se arma cuando se escribe la palabra exacta: es la unica
    // accion de la aplicacion que destruye datos sin vuelta atras.
    const PALABRA_BORRADO = "BORRAR";
    const campoConfirmarBorrado = document.getElementById("config-confirmar-borrado");
    const botonBorrarBase = document.getElementById("btn-borrar-base");

    function reiniciarConfirmacionBorrado() {
        campoConfirmarBorrado.value = "";
        botonBorrarBase.disabled = true;
        document.getElementById("error-borrar-base").style.display = "none";
        document.getElementById("ok-borrar-base").style.display = "none";
    }

    campoConfirmarBorrado.addEventListener("input", () => {
        botonBorrarBase.disabled = campoConfirmarBorrado.value.trim().toUpperCase() !== PALABRA_BORRADO;
    });

    botonBorrarBase.addEventListener("click", () => {
        if (botonBorrarBase.disabled) return;

        const error = document.getElementById("error-borrar-base");
        const ok = document.getElementById("ok-borrar-base");
        error.style.display = "none";
        ok.style.display = "none";

        botonBorrarBase.disabled = true;
        bridge.borrarBaseDeDatos((json) => {
            const res = JSON.parse(json);
            reiniciarConfirmacionBorrado();

            if (!res.ok) {
                // Cancelar el dialogo de guardado no es un fallo del que haya
                // que avisar: simplemente no se borro nada.
                if (res.error !== "cancelado") {
                    error.textContent = res.error;
                    error.style.display = "block";
                }
                return;
            }
            ok.textContent =
                `Listo. Se guardó la copia en «${res.ruta}» y se borraron ${res.filas_borradas} registros. ` +
                `Queda también la copia «${res.copia_previa}» en la carpeta de copias de seguridad.`;
            ok.style.display = "block";

            // Todo lo que hay en pantalla quedo obsoleto de golpe.
            cargarBackups();
            cargarDashboard();
        });
    });

    document.getElementById("btn-guardar-plazo").addEventListener("click", () => {
        const error = document.getElementById("error-config-plazo");
        const ok = document.getElementById("ok-config-plazo");
        error.style.display = "none";
        ok.style.display = "none";

        const dias = parseInt(document.getElementById("config-dias-plazo").value, 10);
        if (!dias) {
            error.textContent = "Escribe cuántos días de plazo.";
            error.style.display = "block";
            return;
        }

        bridge.guardarDiasPlazoFiado(dias, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            ok.textContent = `Listo: los clientes tienen ${res.dias_plazo_fiado} días para pagar.`;
            ok.style.display = "block";
        });
    });

    // ---------- Listado de clientes deudores ----------
    // Hoja carta aparte de la factura: es un formulario para salir a cobrar, con
    // columnas en blanco que el vendedor llena a mano mientras recoge la plata.
    const LISTADO_FILAS_POR_HOJA = 16;

    function filasListado(filas, hasta) {
        let html = "";
        // Los renglones de aviso tambien ocupan sitio: se descuentan del relleno
        // para que la hoja mida siempre lo mismo.
        const ocupados = filas.length + filas.filter((f) => f && f.descripcion).length;
        for (let i = 0; i < Math.max(filas.length, hasta - (ocupados - filas.length)); i += 1) {
            const f = filas[i];
            if (!f) {
                html += `<tr class="listado-fila-vacia">
                    <td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td>
                </tr>`;
                continue;
            }
            // La columna es angosta: "Vencida hace 15 días" se corta a media palabra.
            // El dato que importa ahí es que ya se pasó; el cuánto está en la fecha.
            const dias = f.estado === "vencida" ? "Vencida" : f.dias;
            html += `<tr${f.bloqueado ? ' class="listado-bloqueado"' : ""}>
                <td>${f.numero}</td>
                <td class="izq">${esc(f.cliente)}</td>
                <td>${esc(f.telefono)}</td>
                <td>${esc(f.referencia)}</td>
                <td>${esc(f.vencimiento)}</td>
                <td class="listado-dias ${f.estado}">${dias}</td>
                <td class="der">${moneda(f.monto)}</td>
                <td class="listado-recibido"><span></span></td>
            </tr>`;
            // La descripcion va en su propio renglon debajo del cliente, no en una
            // columna nueva: las ocho que ya hay no dejan sitio, y el aviso se lee
            // mejor a todo lo ancho.
            if (f.descripcion) {
                html += `<tr class="listado-descripcion">
                    <td></td>
                    <td class="izq" colspan="7">${esc(f.descripcion)}</td>
                </tr>`;
            }
        }
        return html;
    }

    function hojaListado(datos, filas, indice, totalHojas) {
        const e = datos.empresa;
        const esUltima = indice === totalHojas - 1;
        return `
        <div class="factura-hoja listado-hoja">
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
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${e.telefonos.map(esc).join("<br />")}</div>
                        </div>
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(e.nit)}</span></div>
                    </div>

                    <div>
                        <div class="factura-caja-numero listado-caja-numero">
                            <div class="rotulo">LISTADO DE CLIENTES<br />DEUDORES No.</div>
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
                        <label>TOTAL CLIENTES:</label>
                        <span class="factura-campo">${datos.total_clientes}</span>
                        <label>TOTAL CARTERA:</label>
                        <span class="listado-peso">$</span>
                        <span class="factura-campo">${moneda(datos.total_cartera)}</span>
                    </div>
                    <div class="factura-fila">
                        <label>OBSERVACIONES:</label>
                        <span class="factura-campo ancho">${esc(datos.observaciones)}</span>
                    </div>
                    <div class="factura-fila">
                        <span class="factura-campo ancho"></span>
                    </div>
                </div>

                <table class="factura-productos listado-tabla">
                    <colgroup>
                        <col style="width: 5%" /><col style="width: 22%" /><col style="width: 13%" />
                        <col style="width: 12%" /><col style="width: 13%" /><col style="width: 11%" />
                        <col style="width: 12%" /><col style="width: 12%" />
                    </colgroup>
                    <thead>
                        <tr>
                            <th>No.</th><th>NOMBRE DEL CLIENTE</th><th>TELÉFONO</th>
                            <th>FACTURA /<br />REFERENCIA</th><th>FECHA DE<br />VENCIMIENTO</th>
                            <th>DÍAS LÍMITE<br />PARA PAGAR</th><th>MONTO DE<br />LA DEUDA</th>
                            <th>MONTO<br />RECIBIDO</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${filasListado(filas, LISTADO_FILAS_POR_HOJA)}
                        ${
                            esUltima
                                ? `<tr class="listado-totales">
                                       <td colspan="6" class="der">TOTALES</td>
                                       <td class="der">${moneda(datos.total_cartera)}</td>
                                       <td class="listado-recibido"><span></span></td>
                                   </tr>`
                                : ""
                        }
                    </tbody>
                </table>

                ${
                    esUltima
                        ? `
                <div class="listado-recepcion">
                    <div class="factura-fila">
                        <label>TOTAL RECIBIDO DEL LISTADO:</label>
                        <span class="listado-peso">$</span>
                        <span class="factura-campo ancho"></span>
                        <label>FECHA DE RECEPCIÓN:</label>
                        <span class="factura-campo corto"></span>/
                        <span class="factura-campo corto"></span>/
                        <span class="factura-campo corto"></span>
                    </div>
                    <div class="factura-fila">
                        <label>NOMBRE DE QUIEN RECIBE:</label>
                        <span class="factura-campo ancho"></span>
                        <label>OBSERVACIONES:</label>
                        <span class="factura-campo ancho"></span>
                    </div>
                </div>

                <div class="listado-firma">
                    <div class="rotulo">RECIBIDO POR:</div>
                    <div class="linea"></div>
                    <div class="rotulo">NOMBRE Y FIRMA</div>
                </div>

                <div class="factura-legal">
                    ${datos.legal.map((t) => `<div>${esc(t)}</div>`).join("")}
                </div>`
                        : ""
                }
                ${totalHojas > 1 ? `<div class="factura-paginacion">Página ${indice + 1} de ${totalHojas}</div>` : ""}
            </div>
        </div>`;
    }

    // Un cliente bloqueado ocupa dos renglones (el suyo y el del aviso), asi que
    // las hojas se llenan por renglones y no por clientes: contando clientes, una
    // hoja con varios bloqueados se pasaba de alto y se partia en dos paginas.
    function repartirListadoEnHojas(filas) {
        const hojas = [];
        let actual = [];
        let usados = 0;
        filas.forEach((f) => {
            const cuesta = f.descripcion ? 2 : 1;
            if (usados + cuesta > LISTADO_FILAS_POR_HOJA && actual.length) {
                hojas.push(actual);
                actual = [];
                usados = 0;
            }
            actual.push(f);
            usados += cuesta;
        });
        if (actual.length || hojas.length === 0) hojas.push(actual);
        return hojas;
    }

    function prepararListado(datos) {
        const hojas = repartirListadoEnHojas(datos.filas);
        document.getElementById("area-imprimible-deudores").innerHTML = hojas
            .map((filas, i) => hojaListado(datos, filas, i, hojas.length))
            .join("");
        activarAreaImprimible("area-imprimible-deudores");
    }

    function conListado(alListo) {
        const error = document.getElementById("error-listado-deudores");
        error.style.display = "none";

        bridge.obtenerListadoDeudores((json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) {
                error.textContent = datos.error;
                error.style.display = "block";
                return;
            }
            if (!datos.filas.length) {
                error.textContent = "No hay clientes con deuda pendiente.";
                error.style.display = "block";
                return;
            }
            prepararListado(datos);
            alListo(datos);
        });
    }

    function nombreArchivoListado(datos) {
        return `Listado_deudores_${datos.consecutivo}`;
    }

    document.getElementById("btn-imprimir-listado-deudores").addEventListener("click", () => {
        conListado((datos) =>
            previsualizarAreaImprimible(
                "area-imprimible-deudores",
                "Listado de deudores",
                `N.º ${datos.consecutivo}`,
                nombreArchivoListado(datos)
            )
        );
    });

    document.getElementById("btn-pdf-listado-deudores").addEventListener("click", () => {
        conListado((datos) => bridge.exportarFacturaPdf(nombreArchivoListado(datos)));
    });

    function imprimirDocumento(pedir) {
        conDocumento(pedir, () => bridge.imprimirFactura());
    }

    function exportarDocumentoPdf(pedir) {
        conDocumento(pedir, (datos) => bridge.exportarFacturaPdf(nombreArchivoDocumento(datos)));
    }

    const porVenta = (ventaId) => (cb) => bridge.obtenerDatosFactura(ventaId, cb);
    const porRecibo = (numero) => (cb) => bridge.obtenerDatosRecibo(numero, cb);
    const porAbonoCliente = (abonoId) => (cb) => bridge.obtenerDatosAbonoCliente(abonoId, cb);

    function imprimirFactura(ventaId) {
        imprimirDocumento(porVenta(ventaId));
    }

    function exportarFacturaPdf(ventaId) {
        exportarDocumentoPdf(porVenta(ventaId));
    }

    // Lista de facturas de una persona, dentro de su ficha de cartera. Un vendedor
    // puede acumular una por dia del mes, asi que va con scroll propio: treinta
    // filas no pueden empujar el resto de la ficha fuera de la pantalla.
    function listaFacturasHTML(facturas, vacio) {
        if (!facturas.length) {
            return `<div class="lista-facturas en-ficha"><div class="estado-vacio"><p>${vacio}</p></div></div>`;
        }
        return `<div class="lista-facturas en-ficha">${facturas
            .map((f, i) => {
                const rotulo = f.numero ? `Factura N.º ${f.numero}` : "Sin imprimir";
                const saldada = f.pendiente <= 0.01;
                return `
                <div class="factura-opcion${saldada ? " factura-opcion-saldada" : ""}" data-indice="${i}">
                    <div class="factura-opcion-datos">
                        <div class="factura-opcion-numero">${rotulo}</div>
                        <div class="factura-opcion-fecha">${f.fecha} · valor ${formatoMoneda(f.valor)}${
                    f.abonado > 0 ? ` · abonado ${formatoMoneda(f.abonado)}` : ""
                }</div>
                    </div>
                    <div class="factura-opcion-monto">${saldada ? "Pagada" : formatoMoneda(f.pendiente)}</div>
                    <div class="factura-opcion-acciones">
                        <button class="btn-icono-ver btn-factura-ver" data-indice="${i}" title="Ver la factura">${ICONO_VER}</button>
                        ${
                            saldada
                                ? ""
                                : `<button class="btn-icono-editar btn-factura-abonar" data-indice="${i}" title="Registrar abono">${ICONO_ABONAR}</button>`
                        }
                    </div>
                </div>`;
            })
            .join("")}</div>`;
    }

    function activarListaFacturas(raiz, facturas, { ver, abonar }) {
        raiz.querySelectorAll(".btn-factura-ver").forEach((btn) => {
            btn.addEventListener("click", () => ver(facturas[parseInt(btn.dataset.indice, 10)]));
        });
        raiz.querySelectorAll(".btn-factura-abonar").forEach((btn) => {
            btn.addEventListener("click", () => abonar(facturas[parseInt(btn.dataset.indice, 10)]));
        });
    }

    // ---------- Listado de clientes ----------
    // Sale lo que hay en pantalla: si se filtro por zona o se busco un nombre, el
    // papel trae eso mismo. Imprimir un listado completo cuando en pantalla se
    // estaba mirando una zona seria darle a alguien una hoja que no pidio.
    const CLIENTES_FILAS_POR_HOJA = 20;

    function filasListadoClientes(clientes, desde) {
        let html = "";
        for (let i = 0; i < CLIENTES_FILAS_POR_HOJA; i += 1) {
            const c = clientes[i];
            const numero = String(desde + i + 1).padStart(2, "0");
            html += c
                ? `<tr>
                       <td class="num">${numero}</td>
                       <td class="izq">${esc(c.nombre)}</td>
                       <td>${c.tipo === "empresa" ? "Jurídica" : "Natural"}</td>
                       <td>${esc(c.telefono)}</td>
                       <td>${esc(c.zona)}</td>
                       <td>${esc(c.municipio)}</td>
                       <td class="izq">${esc(c.direccion)}</td>
                   </tr>`
                : `<tr><td class="num">${numero}</td><td></td><td></td><td></td><td></td><td></td><td></td></tr>`;
        }
        return html;
    }

    function hojaListadoClientes(datos, clientes, indice, totalHojas) {
        const e = datos.empresa;
        return `
        <div class="factura-hoja listado-hoja">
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
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${e.telefonos.map(esc).join("<br />")}</div>
                        </div>
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(e.nit)}</span></div>
                    </div>

                    <div>
                        <div class="factura-caja-numero listado-caja-numero">
                            <div class="rotulo">${esc(datos.titulo)}</div>
                            <div class="numero-linea">
                                <span class="pre">No.</span>
                                <span class="numero">${esc(datos.consecutivo)}</span>
                            </div>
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

                <div class="listado-titulo">
                    <span class="adorno"></span>
                    <h2>${esc(datos.titulo)}</h2>
                    <span class="adorno"></span>
                </div>

                <table class="factura-productos tabla-clientes">
                    <colgroup>
                        <col style="width: 6%" /><col style="width: 27%" /><col style="width: 11%" />
                        <col style="width: 13%" /><col style="width: 11%" /><col style="width: 13%" />
                        <col style="width: 19%" />
                    </colgroup>
                    <thead>
                        <tr>
                            <th>No.</th><th>Nombre / Razón social</th>
                            <th>Tipo<span class="sub">(Natural / Jurídica)</span></th>
                            <th>Teléfono</th><th>Zona</th><th>Municipio</th><th>Dirección</th>
                        </tr>
                    </thead>
                    <tbody>${filasListadoClientes(clientes, indice * CLIENTES_FILAS_POR_HOJA)}</tbody>
                </table>

                <div class="listado-observaciones">
                    <label>OBSERVACIONES:</label>
                </div>

                <div class="listado-firmas">
                    <div><div class="linea"></div><div class="rotulo">Elaborado por</div></div>
                    <div><div class="linea"></div><div class="rotulo">Aprobado por</div></div>
                </div>
                ${totalHojas > 1 ? `<div class="factura-paginacion">Página ${indice + 1} de ${totalHojas}</div>` : ""}
            </div>
        </div>`;
    }

    // Solo clientes: el papel se titula «listado de clientes» y su columna Tipo es
    // Natural/Jurídica, que a un vendedor no le aplica.
    function clientesFiltrados() {
        return personasEnPantalla().filter((p) => p.rol === "cliente");
    }

    function prepararListadoClientes(datos, clientes) {
        const total = Math.max(1, Math.ceil(clientes.length / CLIENTES_FILAS_POR_HOJA));
        const hojas = [];
        for (let i = 0; i < total; i += 1) {
            hojas.push(clientes.slice(i * CLIENTES_FILAS_POR_HOJA, (i + 1) * CLIENTES_FILAS_POR_HOJA));
        }
        document.getElementById("area-imprimible-clientes").innerHTML = hojas
            .map((f, i) => hojaListadoClientes(datos, f, i, total))
            .join("");
        activarAreaImprimible("area-imprimible-clientes");
    }

    document.getElementById("btn-imprimir-clientes").addEventListener("click", () => {
        const clientes = clientesFiltrados();
        if (!clientes.length) {
            alert("No hay clientes que coincidan con el filtro.");
            return;
        }
        bridge.obtenerCabeceraListadoClientes((json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;
            prepararListadoClientes(datos, clientes);
            previsualizarAreaImprimible(
                "area-imprimible-clientes",
                "Listado de clientes",
                `N.º ${datos.consecutivo} · ${clientes.length} clientes`,
                `Listado_clientes_${datos.consecutivo}`
            );
        });
    });

    // ---------- Listado de inventario (imprimible) ----------
    // Mismo patron que el listado de clientes: numeracion propia, membrete de
    // la empresa, y sale lo que hay en pantalla (si se filtro por nombre o
    // codigo, el papel trae eso mismo).
    const INVENTARIO_FILAS_POR_HOJA = 22;

    function filasListadoInventario(productos, desde) {
        let html = "";
        for (let i = 0; i < INVENTARIO_FILAS_POR_HOJA; i += 1) {
            const p = productos[i];
            const numero = String(desde + i + 1).padStart(2, "0");
            html += p
                ? `<tr>
                       <td class="num">${numero}</td>
                       <td>${esc(p.codigo || "")}</td>
                       <td class="izq">${esc(p.nombre)}</td>
                       <td>${esc(p.categoria || "")}</td>
                       <td>${formatoMoneda(p.precio)}</td>
                       <td class="${p.bajo_stock ? "badge-stock-bajo" : ""}">${p.stock} ${esc(p.unidad_texto || "")}</td>
                       <td>${p.stock_minimo}</td>
                   </tr>`
                : `<tr><td class="num">${numero}</td><td></td><td></td><td></td><td></td><td></td><td></td></tr>`;
        }
        return html;
    }

    function hojaListadoInventario(datos, productos, indice, totalHojas) {
        const e = datos.empresa;
        return `
        <div class="factura-hoja listado-hoja">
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
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${e.telefonos.map(esc).join("<br />")}</div>
                        </div>
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(e.nit)}</span></div>
                    </div>

                    <div>
                        <div class="factura-caja-numero listado-caja-numero">
                            <div class="rotulo">${esc(datos.titulo)}</div>
                            <div class="numero-linea">
                                <span class="pre">No.</span>
                                <span class="numero">${esc(datos.consecutivo)}</span>
                            </div>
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

                <div class="listado-titulo">
                    <span class="adorno"></span>
                    <h2>${esc(datos.titulo)}</h2>
                    <span class="adorno"></span>
                </div>

                <table class="factura-productos tabla-clientes">
                    <colgroup>
                        <col style="width: 6%" /><col style="width: 10%" /><col style="width: 28%" />
                        <col style="width: 16%" /><col style="width: 14%" /><col style="width: 13%" />
                        <col style="width: 13%" />
                    </colgroup>
                    <thead>
                        <tr>
                            <th>No.</th><th>Código</th><th>Nombre</th>
                            <th>Categoría</th><th>Precio</th><th>Stock</th><th>Mínimo</th>
                        </tr>
                    </thead>
                    <tbody>${filasListadoInventario(productos, indice * INVENTARIO_FILAS_POR_HOJA)}</tbody>
                </table>

                <div class="listado-observaciones">
                    <label>OBSERVACIONES:</label>
                </div>

                <div class="listado-firmas">
                    <div><div class="linea"></div><div class="rotulo">Elaborado por</div></div>
                    <div><div class="linea"></div><div class="rotulo">Aprobado por</div></div>
                </div>
                ${totalHojas > 1 ? `<div class="factura-paginacion">Página ${indice + 1} de ${totalHojas}</div>` : ""}
            </div>
        </div>`;
    }

    function prepararListadoInventario(datos, productos) {
        const total = Math.max(1, Math.ceil(productos.length / INVENTARIO_FILAS_POR_HOJA));
        const hojas = [];
        for (let i = 0; i < total; i += 1) {
            hojas.push(productos.slice(i * INVENTARIO_FILAS_POR_HOJA, (i + 1) * INVENTARIO_FILAS_POR_HOJA));
        }
        document.getElementById("area-imprimible-inventario").innerHTML = hojas
            .map((f, i) => hojaListadoInventario(datos, f, i, total))
            .join("");
        activarAreaImprimible("area-imprimible-inventario");
    }

    // Sale lo que hay en pantalla en ese momento: mismo criterio que ya
    // aplica renderizarInventario (busqueda por nombre/codigo/categoria).
    function inventarioFiltradoParaImprimir() {
        const filtro = document.getElementById("input-buscar-producto").value.trim().toLowerCase();
        if (!filtro) return productosInventario;
        return productosInventario.filter(
            (p) =>
                p.nombre.toLowerCase().includes(filtro) ||
                (p.codigo || "").toLowerCase().includes(filtro) ||
                (p.codigo_barras || "").toLowerCase().includes(filtro) ||
                (p.categoria || "").toLowerCase().includes(filtro)
        );
    }

    document.getElementById("btn-imprimir-inventario").addEventListener("click", () => {
        const productos = inventarioFiltradoParaImprimir();
        if (!productos.length) {
            alert("No hay productos que coincidan con el filtro.");
            return;
        }
        bridge.obtenerCabeceraListadoInventario((json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;
            prepararListadoInventario(datos, productos);
            previsualizarAreaImprimible(
                "area-imprimible-inventario",
                "Listado de inventario",
                `N.º ${datos.consecutivo} · ${productos.length} productos`,
                `Listado_inventario_${datos.consecutivo}`
            );
        });
    });

    // ---------- Listado de ventas / facturas (imprimible) ----------
    // Mismo patron que inventario y clientes: numeracion propia, membrete de
    // la empresa, y sale exactamente lo que esta filtrado en pantalla en ese
    // momento (registroVentas ya viene filtrado por cargarRegistroVentas).
    const VENTAS_FILAS_POR_HOJA = 20;

    function filasListadoVentas(filas, desde) {
        let html = "";
        for (let i = 0; i < VENTAS_FILAS_POR_HOJA; i += 1) {
            const r = filas[i];
            const numero = String(desde + i + 1).padStart(2, "0");
            html += r
                ? `<tr>
                       <td class="num">${numero}</td>
                       <td>${r.numero}</td>
                       <td>${esc(r.tipo_etiqueta)}</td>
                       <td>${esc(r.fecha)}</td>
                       <td class="izq">${esc(r.descripcion)}</td>
                       <td>${esc(r.forma_pago)}</td>
                       <td>${formatoMoneda(r.recibido)}</td>
                       <td class="${r.pendiente ? "saldo-pendiente" : ""}">${r.pendiente ? formatoMoneda(r.pendiente) : "—"}</td>
                       <td>${formatoMoneda(r.total)}</td>
                   </tr>`
                : `<tr><td class="num">${numero}</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>`;
        }
        return html;
    }

    function hojaListadoVentas(datos, filas, indice, totalHojas) {
        const e = datos.empresa;
        const total = filas.reduce((s, r) => s + (r ? r.total : 0), 0);
        return `
        <div class="factura-hoja listado-hoja">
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
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="var(--azul-oscuro)"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="var(--azul-oscuro)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${e.telefonos.map(esc).join("<br />")}</div>
                        </div>
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(e.nit)}</span></div>
                    </div>

                    <div>
                        <div class="factura-caja-numero listado-caja-numero">
                            <div class="rotulo">${esc(datos.titulo)}</div>
                            <div class="numero-linea">
                                <span class="pre">No.</span>
                                <span class="numero">${esc(datos.consecutivo)}</span>
                            </div>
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

                <div class="listado-titulo">
                    <span class="adorno"></span>
                    <h2>${esc(datos.titulo)}</h2>
                    <span class="adorno"></span>
                </div>

                <table class="factura-productos tabla-clientes">
                    <colgroup>
                        <col style="width: 5%" /><col style="width: 7%" /><col style="width: 11%" />
                        <col style="width: 10%" /><col style="width: 24%" /><col style="width: 10%" />
                        <col style="width: 11%" /><col style="width: 11%" /><col style="width: 11%" />
                    </colgroup>
                    <thead>
                        <tr>
                            <th>No.</th><th>Recibo</th><th>Tipo</th><th>Fecha</th>
                            <th>Descripción</th><th>Pago</th><th>Recibido</th><th>Pendiente</th><th>Total</th>
                        </tr>
                    </thead>
                    <tbody>${filasListadoVentas(filas, indice * VENTAS_FILAS_POR_HOJA)}</tbody>
                </table>

                ${
                    indice === totalHojas - 1
                        ? `<div class="listado-observaciones"><label>TOTAL DEL LISTADO: ${formatoMoneda(
                              total
                          )}</label></div>`
                        : ""
                }

                <div class="listado-firmas">
                    <div><div class="linea"></div><div class="rotulo">Elaborado por</div></div>
                    <div><div class="linea"></div><div class="rotulo">Aprobado por</div></div>
                </div>
                ${totalHojas > 1 ? `<div class="factura-paginacion">Página ${indice + 1} de ${totalHojas}</div>` : ""}
            </div>
        </div>`;
    }

    function prepararListadoVentas(datos, filas) {
        const total = Math.max(1, Math.ceil(filas.length / VENTAS_FILAS_POR_HOJA));
        const hojas = [];
        for (let i = 0; i < total; i += 1) {
            hojas.push(filas.slice(i * VENTAS_FILAS_POR_HOJA, (i + 1) * VENTAS_FILAS_POR_HOJA));
        }
        document.getElementById("area-imprimible-ventas").innerHTML = hojas
            .map((f, i) => hojaListadoVentas(datos, f, i, total))
            .join("");
        activarAreaImprimible("area-imprimible-ventas");
    }

    document.getElementById("btn-imprimir-ventas").addEventListener("click", () => {
        if (!registroVentas.length) {
            alert("No hay facturas que coincidan con los filtros.");
            return;
        }
        bridge.obtenerCabeceraListadoVentas((json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;
            prepararListadoVentas(datos, registroVentas);
            previsualizarAreaImprimible(
                "area-imprimible-ventas",
                "Listado de ventas",
                `N.º ${datos.consecutivo} · ${registroVentas.length} facturas`,
                `Listado_ventas_${datos.consecutivo}`
            );
        });
    });

    // La tienda ya no tiene mas vista que la tabla de clientes: la funcion se
    // deja tal cual la llama cargarPersonas() para no tocar ese punto de entrada.
    function mostrarVistaPersonas() {
        document.getElementById("personas-vista-tabla").style.display = "block";
    }

    // ---------- Visor de documentos ----------
    // La hoja ya se dibuja completa para imprimir, pero vivia escondida: solo
    // existia camino al papel. Aqui se muestra la misma, sin rehacerla, para
    // poder revisar los productos y los totales antes de gastar tinta.
    // Las dos acciones del visor (Imprimir / Exportar PDF) cambian segun que se
    // este mirando: una factura individual se puede volver a pedir por su id,
    // pero un listado (clientes, inventario...) ya esta armado en su propia
    // area-imprimible y solo hay que mandarlo tal cual.
    let accionImprimirVisor = null;
    let accionExportarPdfVisor = null;

    function mostrarHojasEnVisor(areaId, titulo, subtitulo) {
        const contenedor = document.getElementById("visor-hojas");
        contenedor.innerHTML = "";
        document.querySelectorAll(`#${areaId} .factura-hoja`).forEach((hoja) => {
            const marco = document.createElement("div");
            marco.className = "visor-hoja";
            marco.appendChild(hoja.cloneNode(true));
            contenedor.appendChild(marco);
        });

        document.getElementById("visor-titulo").textContent = titulo || "Documento";
        document.getElementById("visor-subtitulo").textContent = subtitulo || "";

        document.getElementById("overlay-visor-factura").classList.add("abierto");
        // El ancho disponible solo se conoce con el visor ya abierto.
        ajustarEscalaVisor();
    }

    function abrirVisorDocumento(pedir, titulo, alEmitir) {
        pedir((json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) {
                mostrarAvisoVisor(datos.error || "No se pudo abrir el documento.");
                return;
            }
            prepararFactura(datos);
            accionImprimirVisor = () => imprimirDocumento(pedir);
            accionExportarPdfVisor = () => exportarDocumentoPdf(pedir);
            mostrarHojasEnVisor(
                "area-imprimible-factura",
                titulo,
                `N.º ${datos.consecutivo} · ${datos.cliente.nombre} · ${formatoMoneda(datos.total)}`
            );
            if (alEmitir) alEmitir();
        });
    }

    // Vista previa para lo que no es una factura individual (listados de
    // clientes, inventario, deudores, ventas, cierres, ingresos del dia): ya
    // esta armado en su area-imprimible antes de llamar esto, asi que aqui
    // solo se muestra y se deja lista la impresion/export para cuando la
    // persona confirme que si es lo que quiere imprimir.
    function previsualizarAreaImprimible(areaId, titulo, subtitulo, nombreArchivoPdf, imprimir) {
        accionImprimirVisor = imprimir || (() => bridge.imprimirFactura());
        accionExportarPdfVisor = () => bridge.exportarVistaPdf(nombreArchivoPdf);
        mostrarHojasEnVisor(areaId, titulo, subtitulo);
    }

    function ajustarEscalaVisor() {
        const contenedor = document.getElementById("visor-hojas");
        const estilo = getComputedStyle(contenedor);
        const disponible =
            contenedor.clientWidth - parseFloat(estilo.paddingLeft) - parseFloat(estilo.paddingRight);

        contenedor.querySelectorAll(".visor-hoja").forEach((marco) => {
            const hoja = marco.firstElementChild;
            // Se mide sin escalar para no encadenar reducciones al redimensionar.
            hoja.style.transform = "none";
            const ancho = hoja.offsetWidth;
            const alto = hoja.offsetHeight;
            if (!ancho || !alto) return;
            // Nunca se agranda: una hoja mas grande que su tamaño real engaña.
            const escala = Math.min(1, disponible / ancho);
            hoja.style.transform = `scale(${escala})`;
            marco.style.width = `${ancho * escala}px`;
            marco.style.height = `${alto * escala}px`;
        });
    }

    window.addEventListener("resize", () => {
        if (document.getElementById("overlay-visor-factura").classList.contains("abierto")) {
            ajustarEscalaVisor();
        }
    });

    function mostrarAvisoVisor(mensaje) {
        const contenedor = document.getElementById("visor-hojas");
        contenedor.innerHTML = `<div class="estado-vacio" style="padding:40px"><p>${esc(mensaje)}</p></div>`;
        document.getElementById("visor-titulo").textContent = "No se pudo abrir";
        document.getElementById("visor-subtitulo").textContent = "";
        document.getElementById("overlay-visor-factura").classList.add("abierto");
    }

    function cerrarVisor() {
        document.getElementById("overlay-visor-factura").classList.remove("abierto");
        accionImprimirVisor = null;
        accionExportarPdfVisor = null;
    }

    document.getElementById("btn-cerrar-visor").addEventListener("click", cerrarVisor);
    // Escape hace de Volver: es la salida que la gente prueba primero.
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && document.getElementById("overlay-visor-factura").classList.contains("abierto")) {
            cerrarVisor();
        }
    });
    document.getElementById("btn-visor-imprimir").addEventListener("click", () => {
        if (accionImprimirVisor) accionImprimirVisor();
    });
    document.getElementById("btn-visor-pdf").addEventListener("click", () => {
        if (accionExportarPdfVisor) accionExportarPdfVisor();
    });

    // Panel que aparece al guardar algo que se entrega en papel. Lo comparten la
    // venta y la entrega de mercancia: cambia el texto, no el camino de impresion.
    let documentoRecienGuardado = null;

    function mostrarModalDocumento({ pedir, titulo, texto, rotuloImprimir }) {
        documentoRecienGuardado = pedir;
        document.getElementById("factura-modal-titulo").textContent = titulo;
        document.getElementById("factura-modal-texto").innerHTML = texto;
        document.getElementById("btn-imprimir-factura").textContent = rotuloImprimir;
        document.getElementById("overlay-factura").classList.add("abierto");
    }

    function mostrarModalFactura(ventaId, consecutivo) {
        mostrarModalDocumento({
            pedir: porVenta(ventaId),
            titulo: "Venta registrada",
            texto:
                `Se guardó como factura N.º <strong>${String(consecutivo).padStart(4, "0")}</strong>. ` +
                "Puedes imprimirla ahora para entregársela al cliente.",
            rotuloImprimir: "Imprimir factura",
        });
    }

    // Un abono tambien se entrega en papel: es la prueba de que la plata se pago.
    function mostrarModalAbono(pedir) {
        mostrarModalDocumento({
            pedir,
            titulo: "Abono registrado",
            texto:
                "Puedes imprimir el recibo del abono para entregárselo a quien pagó. " +
                "Lleva lo que debía, lo que abonó y lo que le queda.",
            rotuloImprimir: "Imprimir recibo",
        });
    }

    function cerrarModalFactura() {
        document.getElementById("overlay-factura").classList.remove("abierto");
        documentoRecienGuardado = null;
    }

    document.getElementById("btn-cerrar-factura").addEventListener("click", cerrarModalFactura);

    document.getElementById("overlay-factura").addEventListener("click", (e) => {
        if (e.target.id === "overlay-factura") cerrarModalFactura();
    });

    document.getElementById("btn-imprimir-factura").addEventListener("click", () => {
        if (documentoRecienGuardado) imprimirDocumento(documentoRecienGuardado);
    });

    document.getElementById("btn-exportar-factura-pdf").addEventListener("click", () => {
        if (documentoRecienGuardado) exportarDocumentoPdf(documentoRecienGuardado);
    });

    // ---------- Cartera ----------
    let registroVentas = [];

    function cargarCartera() {
        cargarDeudores();
    }

    // El registro de recibos salió de Cartera a su propia sección: Cartera es lo que
    // deben, Facturas es el libro de los papeles que se emitieron.
    function cargarFacturas() {
        cargarRegistroVentas();
    }

    function claseSaldo(saldo) {
        return saldo > 0.5 ? "saldo-pendiente" : "saldo-cero";
    }

    // ----- Pestaña Registro de ventas -----

    function filtrosVentas() {
        const filtros = {};
        const numero = document.getElementById("filtro-ventas-numero").value;
        const tipo = document.getElementById("filtro-ventas-tipo").value;
        const desde = document.getElementById("filtro-ventas-desde").value;
        const hasta = document.getElementById("filtro-ventas-hasta").value;

        const pago = document.getElementById("filtro-ventas-pago").value;

        if (numero) filtros.numero = parseInt(numero, 10);
        if (tipo) filtros.tipo = tipo;
        if (pago) filtros.tipo_pago = pago;
        if (desde) filtros.desde = desde;
        if (hasta) filtros.hasta = hasta;
        return filtros;
    }

    function cargarRegistroVentas() {
        bridge.listarRegistroVentas(JSON.stringify(filtrosVentas()), (json) => {
            registroVentas = JSON.parse(json);
            renderizarRegistroVentas();
        });
    }

    function renderizarRegistroVentas() {
        const tbody = document.getElementById("tabla-registro-ventas-body");
        const vacio = document.getElementById("vacio-registro-ventas");
        tbody.innerHTML = "";
        vacio.style.display = registroVentas.length === 0 ? "block" : "none";

        registroVentas.forEach((r) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${r.numero}</td>
                <td><span class="etiqueta-estado cerrada">${r.tipo_etiqueta}</span></td>
                <td>${r.fecha}</td>
                <td>${esc(r.descripcion)}</td>
                <td>${r.unidades}</td>
                <td>${r.forma_pago}</td>
                <td>${formatoMoneda(r.recibido)}</td>
                <td class="${claseSaldo(r.pendiente)}">${r.pendiente ? formatoMoneda(r.pendiente) : "—"}</td>
                <td>${formatoMoneda(r.total)}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver btn-registro-ver" data-numero="${r.numero_crudo}" title="Ver el documento">${ICONO_VER}</button>
                        <button class="btn-icono-editar btn-registro-imprimir" data-numero="${r.numero_crudo}" title="Imprimir recibo">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>
                        </button>
                        <button class="btn-icono-editar btn-registro-pdf" data-numero="${r.numero_crudo}" title="Exportar recibo a PDF">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><polyline points="14 2 14 8 20 8"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-registro-ver").forEach((btn) => {
            btn.addEventListener("click", () => {
                const numero = parseInt(btn.dataset.numero, 10);
                const fila = registroVentas.find((r) => r.numero_crudo === numero);
                abrirVisorDocumento(porRecibo(numero), fila ? fila.tipo_etiqueta : "Documento");
            });
        });
        tbody.querySelectorAll(".btn-registro-imprimir").forEach((btn) => {
            btn.addEventListener("click", () => imprimirDocumento(porRecibo(parseInt(btn.dataset.numero, 10))));
        });
        tbody.querySelectorAll(".btn-registro-pdf").forEach((btn) => {
            btn.addEventListener("click", () => exportarDocumentoPdf(porRecibo(parseInt(btn.dataset.numero, 10))));
        });
    }

    const FILTROS_REGISTRO = [
        "filtro-ventas-numero",
        "filtro-ventas-tipo",
        "filtro-ventas-pago",
        "filtro-ventas-desde",
        "filtro-ventas-hasta",
    ];

    FILTROS_REGISTRO.forEach((id) => {
        const campo = document.getElementById(id);
        // El número se escribe dígito a dígito: "input" responde sin esperar el blur.
        campo.addEventListener(id === "filtro-ventas-numero" ? "input" : "change", cargarRegistroVentas);
    });

    document.getElementById("btn-limpiar-filtros-ventas").addEventListener("click", () => {
        FILTROS_REGISTRO.forEach((id) => (document.getElementById(id).value = ""));
        cargarRegistroVentas();
    });

    // ---------- Venta directa de la empresa al cliente ----------
    // Estado propio, separado del de la venta del vendedor: son dos flujos
    // distintos y compartir el borrador los enredaría.
    let directaBorrador = [];
    let directaDisponibles = [];
    let contadorLineaDirecta = 0;

    function mostrarErrorDirecta(mensaje) {
        const el = document.getElementById("error-venta-directa");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorDirecta() {
        document.getElementById("error-venta-directa").style.display = "none";
    }

    // Suma en UNIDAD BASE: un mismo producto puede estar dos veces en el
    // borrador con presentaciones distintas (ej. 3 unidades sueltas + 1
    // canastilla), y lo que hay que comparar contra el stock es lo que de
    // verdad se va a descontar, no el numero de canastillas o de unidades.
    function cantidadEnDirecta(productoId) {
        return directaBorrador
            .filter((i) => i.producto_id === productoId)
            .reduce((suma, i) => suma + i.cantidad * i.factor_presentacion, 0);
    }

    // ----- Buscador de productos (mismo flujo que la asignacion) -----
    // La venta directa tenia el inventario entero en una tabla dentro del modal,
    // sin siquiera un campo para buscar: con 139 productos habia que bajar a
    // rueda hasta encontrar el que se vende.
    const buscadorProductoDirecta = document.getElementById("input-buscar-directa-producto");
    const cajaResultadosDirecta = document.getElementById("resultados-productos-directa");
    let resultadosBusquedaDirecta = [];
    let indiceResaltadoDirecta = -1;

    // Escanear en la venta busca SOLO en el inventario local: a diferencia de
    // Inventario, aqui no tiene sentido salir a internet ni dar de alta un
    // producto nuevo a mitad de una venta. Si no existe, se avisa y ya -- se
    // agrega desde Inventario primero.
    document.getElementById("btn-usar-camara-venta").addEventListener("click", () => {
        abrirEscanerCamara((codigo) => {
            bridge.buscarProductoPorCodigoBarras(codigo, (json) => {
                const res = JSON.parse(json);
                if (!res.encontrado) {
                    mostrarErrorDirecta(`Ningún producto tiene el código ${codigo}. Agrégalo primero desde Inventario.`);
                    return;
                }
                const p = res.producto;
                if (p.stock <= 0) {
                    mostrarErrorDirecta(`${p.nombre} no tiene stock disponible.`);
                    return;
                }
                ocultarErrorDirecta();
                elegirProductoParaVenta({
                    producto_id: p.id,
                    nombre: p.nombre,
                    categoria: p.categoria,
                    precio: p.precio,
                    disponible: p.stock,
                    unidad_texto: p.unidad_texto,
                    presentaciones: p.presentaciones,
                });
            });
        });
    });

    function productosParaVenta(filtro) {
        const q = normalizarBusqueda(filtro);
        return directaDisponibles
            .map((p) => ({ ...p, restante: p.disponible - cantidadEnDirecta(p.producto_id) }))
            .filter(
                (p) =>
                    !q ||
                    normalizarBusqueda(p.nombre).includes(q) ||
                    normalizarBusqueda(p.codigo).includes(q)
            );
    }

    function abrirResultadosDirecta() {
        renderizarResultadosDirecta();
        cajaResultadosDirecta.style.display = "block";
    }

    function cerrarResultadosDirecta() {
        cajaResultadosDirecta.style.display = "none";
        indiceResaltadoDirecta = -1;
    }

    function renderizarResultadosDirecta() {
        resultadosBusquedaDirecta = productosParaVenta(buscadorProductoDirecta.value);
        const tbody = document.getElementById("resultados-productos-directa-body");
        const vacio = document.getElementById("resultados-directa-vacio");
        tbody.innerHTML = "";

        if (indiceResaltadoDirecta < 0 || indiceResaltadoDirecta >= resultadosBusquedaDirecta.length) {
            indiceResaltadoDirecta = resultadosBusquedaDirecta.findIndex((p) => p.restante > 0);
        }

        resultadosBusquedaDirecta.forEach((p, idx) => {
            const sinStock = p.restante <= 0;
            const tr = document.createElement("tr");
            tr.className = `${idx === indiceResaltadoDirecta ? "resaltado " : ""}${sinStock ? "sin-stock" : ""}`.trim();
            tr.innerHTML = `
                <td>${celdaProductoAsignacion(esc(p.nombre), esc(p.categoria || ""))}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td class="${sinStock ? "badge-stock-bajo" : ""}">${p.restante}</td>
            `;
            if (!sinStock) {
                tr.addEventListener("mousedown", (e) => {
                    e.preventDefault();
                    elegirProductoParaVenta(p);
                });
            }
            tbody.appendChild(tr);
        });

        vacio.style.display = resultadosBusquedaDirecta.length === 0 ? "block" : "none";
    }

    function moverResaltadoDirecta(paso) {
        const n = resultadosBusquedaDirecta.length;
        if (!n) return;
        let idx = indiceResaltadoDirecta;
        for (let intentos = 0; intentos < n; intentos++) {
            idx = (idx + paso + n) % n;
            if (resultadosBusquedaDirecta[idx].restante > 0) break;
        }
        indiceResaltadoDirecta = idx;
        renderizarResultadosDirecta();
        const fila = document.querySelectorAll("#resultados-productos-directa-body tr")[indiceResaltadoDirecta];
        if (fila) fila.scrollIntoView({ block: "nearest" });
    }

    const redibujarResultadosDirecta = alDejarDeEscribir(abrirResultadosDirecta);

    buscadorProductoDirecta.addEventListener("focus", abrirResultadosDirecta);
    buscadorProductoDirecta.addEventListener("input", () => {
        indiceResaltadoDirecta = -1;
        redibujarResultadosDirecta();
    });
    buscadorProductoDirecta.addEventListener("blur", () => {
        setTimeout(cerrarResultadosDirecta, 120);
    });
    buscadorProductoDirecta.addEventListener("keydown", (e) => {
        if (cajaResultadosDirecta.style.display === "none") return;
        if (e.key === "ArrowDown") {
            e.preventDefault();
            if (redibujarResultadosDirecta.hayPendiente()) redibujarResultadosDirecta.yaMismo();
            moverResaltadoDirecta(1);
        } else if (e.key === "ArrowUp") {
            e.preventDefault();
            if (redibujarResultadosDirecta.hayPendiente()) redibujarResultadosDirecta.yaMismo();
            moverResaltadoDirecta(-1);
        } else if (e.key === "Enter") {
            e.preventDefault();
            if (redibujarResultadosDirecta.hayPendiente()) redibujarResultadosDirecta.yaMismo();
            const p = resultadosBusquedaDirecta[indiceResaltadoDirecta];
            if (p && p.restante > 0) elegirProductoParaVenta(p);
        } else if (e.key === "Escape") {
            cerrarResultadosDirecta();
        }
    });

    // ----- Panelito de "agregar producto" de la venta directa -----
    let productoParaVenta = null;

    function mostrarErrorAgregarDirecta(mensaje) {
        const el = document.getElementById("error-agregar-directa");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorAgregarDirecta() {
        document.getElementById("error-agregar-directa").style.display = "none";
    }

    function restanteDe(producto) {
        return producto.disponible - cantidadEnDirecta(producto.producto_id);
    }

    // Opciones del selector de presentacion: la unidad base siempre esta
    // disponible (factor 1, precio de lista), y cada presentacion del
    // producto se agrega aparte con su propio factor y precio.
    function opcionesPresentacion(producto) {
        return [
            {
                id: "",
                nombre: `${producto.unidad_texto || "unidad"} (suelta)`,
                factor: 1,
                precio: producto.precio,
                es_predeterminada: false,
            },
            ...(producto.presentaciones || []),
        ];
    }

    function presentacionSeleccionada(producto) {
        const select = document.getElementById("input-directa-presentacion");
        const opciones = opcionesPresentacion(producto);
        return opciones.find((o) => String(o.id) === select.value) || opciones[0];
    }

    function actualizarNotaStockDirecta(producto) {
        const opcion = presentacionSeleccionada(producto);
        const restanteBase = restanteDe(producto);
        const restanteEnPresentacion = opcion.factor > 0 ? restanteBase / opcion.factor : 0;
        document.getElementById("agregar-directa-stock").textContent =
            `Disponible: ${redondearVisible(restanteEnPresentacion)} ${opcion.id ? opcion.nombre.toLowerCase() : opcion.nombre}`;
        document.getElementById("input-directa-cantidad").max = restanteEnPresentacion;
    }

    function redondearVisible(n) {
        return Math.round(n * 100) / 100;
    }

    function elegirProductoParaVenta(producto) {
        productoParaVenta = producto;
        cerrarResultadosDirecta();
        ocultarErrorDirecta();
        ocultarErrorAgregarDirecta();

        document.getElementById("agregar-directa-titulo").textContent = producto.nombre;
        document.getElementById("agregar-directa-sub").textContent = producto.categoria || "";

        const opciones = opcionesPresentacion(producto);
        const campoPresentacion = document.getElementById("campo-directa-presentacion");
        const selectPresentacion = document.getElementById("input-directa-presentacion");
        campoPresentacion.style.display = (producto.presentaciones || []).length > 0 ? "block" : "none";
        const predeterminada = opciones.find((o) => o.es_predeterminada) || opciones[0];
        selectPresentacion.innerHTML = opciones
            .map((o) => `<option value="${o.id}">${esc(o.nombre)}</option>`)
            .join("");
        selectPresentacion.value = predeterminada.id;

        const inputCant = document.getElementById("input-directa-cantidad");
        const inputPrecio = document.getElementById("input-directa-precio");
        inputCant.value = "";
        inputPrecio.value = predeterminada.precio;
        actualizarNotaStockDirecta(producto);

        document.getElementById("overlay-agregar-directa").classList.add("abierto");
        setTimeout(() => {
            inputCant.focus();
            inputCant.select();
        }, 30);
    }

    document.getElementById("input-directa-presentacion").addEventListener("change", () => {
        if (!productoParaVenta) return;
        const opcion = presentacionSeleccionada(productoParaVenta);
        document.getElementById("input-directa-precio").value = opcion.precio;
        actualizarNotaStockDirecta(productoParaVenta);
    });

    function cerrarPanelAgregarDirecta() {
        document.getElementById("overlay-agregar-directa").classList.remove("abierto");
        productoParaVenta = null;
        buscadorProductoDirecta.focus();
    }

    function confirmarAgregarVenta() {
        if (!productoParaVenta) return;
        const producto = productoParaVenta;
        const opcion = presentacionSeleccionada(producto);
        const restanteBase = restanteDe(producto);
        const cantidad = parseFloat(document.getElementById("input-directa-cantidad").value) || 0;
        const precioCrudo = parseFloat(document.getElementById("input-directa-precio").value);
        const precio = Number.isFinite(precioCrudo) && precioCrudo >= 0 ? precioCrudo : opcion.precio;

        if (cantidad <= 0) {
            mostrarErrorAgregarDirecta("Escribe una cantidad válida.");
            return;
        }
        if (cantidad * opcion.factor > restanteBase + 0.0001) {
            const restanteEnPresentacion = opcion.factor > 0 ? restanteBase / opcion.factor : 0;
            mostrarErrorAgregarDirecta(`Solo hay ${redondearVisible(restanteEnPresentacion)} disponibles.`);
            return;
        }

        // Se agrupa solo si es la MISMA presentacion: 3 unidades sueltas y 1
        // canastilla del mismo producto son dos lineas, no una.
        const existente = directaBorrador.find(
            (i) => i.producto_id === producto.producto_id && (i.presentacion_id || "") === (opcion.id || "")
        );
        if (existente) {
            existente.cantidad += cantidad;
            existente.precio = precio;
        } else {
            contadorLineaDirecta += 1;
            directaBorrador.push({
                linea_id: contadorLineaDirecta,
                producto_id: producto.producto_id,
                nombre: producto.nombre,
                descripcion: opcion.id ? opcion.nombre : producto.categoria || "",
                // El del inventario queda aparte para poder mostrar el "antes".
                precio_inventario: opcion.precio,
                precio,
                cantidad,
                presentacion_id: opcion.id || null,
                presentacion_nombre: opcion.id ? opcion.nombre : null,
                factor_presentacion: opcion.factor,
            });
        }

        buscadorProductoDirecta.value = "";
        renderizarBorradorDirecta();
        cerrarPanelAgregarDirecta();
    }

    document.getElementById("input-directa-cantidad").addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            e.preventDefault();
            if (!productoParaVenta) return;
            const opcion = presentacionSeleccionada(productoParaVenta);
            const restanteBase = restanteDe(productoParaVenta);
            const cantidad = parseFloat(e.target.value) || 0;
            if (cantidad <= 0) {
                mostrarErrorAgregarDirecta("Escribe una cantidad válida.");
                return;
            }
            if (cantidad * opcion.factor > restanteBase + 0.0001) {
                const restanteEnPresentacion = opcion.factor > 0 ? restanteBase / opcion.factor : 0;
                mostrarErrorAgregarDirecta(`Solo hay ${redondearVisible(restanteEnPresentacion)} disponibles.`);
                return;
            }
            ocultarErrorAgregarDirecta();
            const inputPrecio = document.getElementById("input-directa-precio");
            inputPrecio.focus();
            inputPrecio.select();
        } else if (e.key === "Escape") {
            cerrarPanelAgregarDirecta();
        }
    });

    document.getElementById("input-directa-precio").addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            e.preventDefault();
            confirmarAgregarVenta();
        } else if (e.key === "Escape") {
            cerrarPanelAgregarDirecta();
        }
    });

    document.getElementById("btn-confirmar-agregar-directa").addEventListener("click", confirmarAgregarVenta);
    document.getElementById("btn-cancelar-agregar-directa").addEventListener("click", cerrarPanelAgregarDirecta);
    document.getElementById("overlay-agregar-directa").addEventListener("click", (e) => {
        if (e.target.id === "overlay-agregar-directa") cerrarPanelAgregarDirecta();
    });

    document.getElementById("input-filtrar-directa").addEventListener("input", alDejarDeEscribir(renderizarBorradorDirecta));


    function renderizarBorradorDirecta() {
        const tbody = document.getElementById("tabla-directa-borrador-body");
        const vacio = document.getElementById("vacio-directa-borrador");
        const filtro = normalizarBusqueda(document.getElementById("input-filtrar-directa").value);
        tbody.innerHTML = "";

        // El total cuenta toda la venta, no solo lo que deja ver el filtro.
        let total = 0;
        directaBorrador.forEach((item) => {
            total += item.cantidad * item.precio;
        });

        const visibles = filtro
            ? directaBorrador.filter(
                  (i) =>
                      normalizarBusqueda(i.nombre).includes(filtro) ||
                      normalizarBusqueda(i.descripcion || "").includes(filtro)
              )
            : directaBorrador;

        visibles.forEach((item) => {
            const subtotal = item.cantidad * item.precio;
            const cambiado = item.precio_inventario !== undefined && item.precio !== item.precio_inventario;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${celdaProductoAsignacion(esc(item.nombre), esc(item.descripcion || ""))}</td>
                <td>${redondearVisible(item.cantidad)}</td>
                <td>
                    <div class="celda-precio-asignacion">
                        <input type="number" class="input-precio-directa" min="0" step="1"
                               value="${item.precio}" data-linea="${item.linea_id}" />
                        ${cambiado ? `<span class="precio-cambiado" title="Precio del inventario">antes ${formatoMoneda(item.precio_inventario)}</span>` : ""}
                    </div>
                </td>
                <td>${formatoMoneda(subtotal)}</td>
                <td><button class="btn-icono-eliminar btn-quitar-directa icono-css icono-borrar" data-linea="${item.linea_id}" title="Quitar de la venta"></button></td>
            `;
            tbody.appendChild(tr);
        });

        if (directaBorrador.length === 0) {
            vacio.style.display = "block";
            vacio.querySelector("p").textContent = "Aún no has agregado productos a la venta.";
        } else if (visibles.length === 0) {
            vacio.style.display = "block";
            vacio.querySelector("p").textContent = "Ningún producto agregado coincide con la búsqueda.";
        } else {
            vacio.style.display = "none";
        }
        document.getElementById("directa-total-valor").textContent = formatoMoneda(total);

        // Al salir del campo y no en cada tecla: redibujar mientras se escribe le
        // quitaria el foco al input a media cifra.
        tbody.querySelectorAll(".input-precio-directa").forEach((input) => {
            input.addEventListener("change", () => {
                const linea = parseInt(input.dataset.linea, 10);
                const item = directaBorrador.find((i) => i.linea_id === linea);
                if (!item) return;
                const valor = parseFloat(input.value);
                // Un precio vacio o negativo no dice nada: se vuelve al del inventario.
                item.precio =
                    Number.isFinite(valor) && valor >= 0 ? valor : item.precio_inventario;
                renderizarBorradorDirecta();
            });
        });

        tbody.querySelectorAll(".btn-quitar-directa").forEach((btn) => {
            btn.addEventListener("click", () => {
                const linea = parseInt(btn.dataset.linea, 10);
                directaBorrador = directaBorrador.filter((i) => i.linea_id !== linea);
                renderizarBorradorDirecta();
            });
        });

        actualizarPendienteDirecta();
    }

    function actualizarPendienteDirecta() {
        const total = directaBorrador.reduce((s, i) => s + i.cantidad * i.precio, 0);
        const efectivo = parseFloat(document.getElementById("directa-monto-efectivo").value) || 0;
        const electronico = parseFloat(document.getElementById("directa-monto-electronico").value) || 0;
        const pendiente = Math.max(0, total - efectivo - electronico);
        const el = document.getElementById("directa-monto-pendiente");
        el.textContent = formatoMoneda(pendiente);
        el.classList.toggle("texto-pendiente-resaltado", pendiente > 0);
    }

    ["directa-monto-efectivo", "directa-monto-electronico"].forEach((id) => {
        document.getElementById(id).addEventListener("input", actualizarPendienteDirecta);
    });

    document.getElementById("btn-venta-directa").addEventListener("click", () => {
        directaBorrador = [];
        contadorLineaDirecta = 0;
        ocultarErrorDirecta();
        document.getElementById("directa-monto-efectivo").value = "";
        document.getElementById("directa-monto-electronico").value = "";
        document.getElementById("directa-fecha").value = "";

        buscadorClienteDirecta.resetear();
        bridge.listarClientes((json) => {
            buscadorClienteDirecta.cargar(JSON.parse(json));
        });

        document.getElementById("input-buscar-directa-producto").value = "";
        document.getElementById("input-filtrar-directa").value = "";
        cerrarResultadosDirecta();

        bridge.productosConStock((json) => {
            directaDisponibles = JSON.parse(json);
            renderizarBorradorDirecta();
        });

        document.getElementById("overlay-venta-directa").classList.add("abierto");
    });

    function cerrarVentaDirecta() {
        document.getElementById("overlay-venta-directa").classList.remove("abierto");
    }

    document.getElementById("btn-cancelar-venta-directa").addEventListener("click", cerrarVentaDirecta);
    document.getElementById("overlay-venta-directa").addEventListener("click", (e) => {
        if (e.target.id === "overlay-venta-directa") cerrarVentaDirecta();
    });

    document.getElementById("btn-guardar-venta-directa").addEventListener("click", () => {
        ocultarErrorDirecta();
        const clienteId = buscadorClienteDirecta.obtenerId();
        if (!clienteId) return mostrarErrorDirecta("Selecciona un cliente.");

        if (directaBorrador.length === 0) {
            return mostrarErrorDirecta("Agrega al menos un producto a la venta.");
        }

        const items = directaBorrador.map((i) => ({
            producto_id: i.producto_id,
            cantidad: i.cantidad,
            precio_unitario: i.precio,
            factor_presentacion: i.factor_presentacion,
            presentacion_id: i.presentacion_id,
            presentacion_nombre: i.presentacion_nombre,
        }));

        bridge.crearVentaDirecta(
            clienteId,
            parseFloat(document.getElementById("directa-monto-efectivo").value) || 0,
            parseFloat(document.getElementById("directa-monto-electronico").value) || 0,
            JSON.stringify(items),
            document.getElementById("directa-fecha").value,
            (json) => {
                const res = JSON.parse(json);
                if (!res.ok) return mostrarErrorDirecta(res.error);
                cerrarVentaDirecta();
                // Sale del inventario general, así que el stock acaba de bajar.
                cargarInventario();
                cargarRegistroVentas();
                cargarNotificaciones();
                mostrarModalFactura(res.venta_id, res.consecutivo);
            }
        );
    });

    // ---------- Deudas ----------
    let deudoresData = [];

    function renderizarDeudores() {
        const filtro = document.getElementById("input-buscar-deudor").value.trim().toLowerCase();
        const deudores = filtro
            ? deudoresData.filter(
                  (d) => d.nombre.toLowerCase().includes(filtro) || d.identificacion.toLowerCase().includes(filtro)
              )
            : deudoresData;

        const tbody = document.getElementById("tabla-deudores-body");
        const vacio = document.getElementById("vacio-deudores");
        const vacioBusqueda = document.getElementById("vacio-busqueda-deudores");
        tbody.innerHTML = "";

        if (deudoresData.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (deudores.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        deudores.forEach((d) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${d.nombre}</td>
                <td>${d.identificacion}</td>
                <td>${d.telefono}</td>
                <td>${formatoMoneda(d.monto)}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver" data-id="${d.id}" title="Ver deudas">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => {
                const deudor = deudoresData.find((d) => d.id === parseInt(btn.dataset.id, 10));
                if (deudor) abrirPanelDeuda(deudor);
            });
        });
    }

    function cargarDeudores() {
        bridge.listarDeudores((json) => {
            deudoresData = JSON.parse(json);
            renderizarDeudores();
        });
    }

    document.getElementById("input-buscar-deudor").addEventListener("input", alDejarDeEscribir(renderizarDeudores));

    // ---------- Panel flotante de deuda (info / productos) ----------
    let panelDeudaActual = null;
    let panelDeudaGrupos = [];
    let panelDeudaVista = "info";

    function abrirPanelDeuda(deudor) {
        panelDeudaActual = deudor;

        document.getElementById("panel-deuda-iniciales").textContent = inicialesDeNombre(deudor.nombre);
        document.getElementById("panel-deuda-nombre").textContent = deudor.nombre;
        document.getElementById("panel-deuda-documento").textContent = deudor.identificacion;
        document.getElementById("panel-deuda-monto-total").textContent = formatoMoneda(deudor.monto);

        bridge.listarDeudasPorCliente(deudor.id, (json) => {
            panelDeudaGrupos = JSON.parse(json);
            renderizarGruposPanelDeuda();
        });

        mostrarVistaPanelDeuda("info");
        document.getElementById("overlay-panel-deuda").classList.add("abierto");
    }

    function cerrarPanelDeuda() {
        document.getElementById("overlay-panel-deuda").classList.remove("abierto");
    }

    document.getElementById("btn-cerrar-panel-deuda").addEventListener("click", cerrarPanelDeuda);
    document.getElementById("overlay-panel-deuda").addEventListener("click", (e) => {
        if (e.target.id === "overlay-panel-deuda") cerrarPanelDeuda();
    });

    function mostrarVistaPanelDeuda(vista) {
        panelDeudaVista = vista;
        document.getElementById("panel-deuda-vista-info").style.display = vista === "info" ? "block" : "none";
        document.getElementById("panel-deuda-vista-productos").style.display = vista === "productos" ? "block" : "none";

        const botonAccion = document.getElementById("btn-accion-panel-deuda");
        const titulo = document.getElementById("panel-deuda-titulo");

        if (vista === "info") {
            botonAccion.style.display = "none";
            titulo.textContent = "Deudas del cliente";
        } else {
            botonAccion.style.display = "flex";
            botonAccion.title = "Volver a las deudas";
            titulo.textContent = "Productos de la deuda";
        }
    }

    document.getElementById("btn-accion-panel-deuda").addEventListener("click", () => {
        mostrarVistaPanelDeuda("info");
    });

    function renderizarGruposPanelDeuda() {
        llenarTabla(
            "panel-deuda-tabla-grupos",
            "vacio-panel-deuda-grupos",
            panelDeudaGrupos,
            (g) => `
                <td>${g.numero ? "N.º " + g.numero : "<span class=\"sin-numero\">sin número</span>"}</td>
                <td>${g.fecha}</td><td>${g.vendedor}</td><td>${formatoMoneda(g.monto)}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        ${
                            g.numero_crudo
                                ? `<button class="btn-icono-ver btn-ver-factura-deuda" data-numero="${g.numero_crudo}" title="Ver la factura">${ICONO_VER}</button>`
                                : ""
                        }
                        <button class="btn-icono-lista" data-id="${g.id}" title="Ver productos">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>
                        </button>
                        <button class="btn-icono-editar btn-abonar-deuda" data-id="${g.id}" title="Registrar abono">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>
                        </button>
                    </div>
                </td>
            `
        );

        document.querySelectorAll("#panel-deuda-tabla-grupos .btn-ver-factura-deuda").forEach((btn) => {
            btn.addEventListener("click", () =>
                abrirVisorDocumento(porRecibo(parseInt(btn.dataset.numero, 10)), "Venta")
            );
        });

        document.querySelectorAll("#panel-deuda-tabla-grupos .btn-icono-lista").forEach((btn) => {
            btn.addEventListener("click", () => {
                const grupo = panelDeudaGrupos.find((g) => g.id === btn.dataset.id);
                if (grupo) abrirProductosPanelDeuda(grupo);
            });
        });

        document.querySelectorAll("#panel-deuda-tabla-grupos .btn-abonar-deuda").forEach((btn) => {
            btn.addEventListener("click", () => {
                const grupo = panelDeudaGrupos.find((g) => g.id === btn.dataset.id);
                if (grupo) abrirModalAbonoCliente(grupo);
            });
        });
    }

    function abrirProductosPanelDeuda(grupo) {
        document.getElementById("panel-deuda-productos-subtitulo").textContent =
            `${grupo.fecha} · ${grupo.vendedor} · ${formatoMoneda(grupo.monto)}`;

        const tbody = document.querySelector("#panel-deuda-tabla-productos tbody");
        tbody.innerHTML = "";
        grupo.productos.forEach((p) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `<td>${p.nombre}</td><td>${p.cantidad}</td><td>${formatoMoneda(p.precio)}</td><td>${formatoMoneda(p.subtotal)}</td>`;
            tbody.appendChild(tr);
        });

        mostrarVistaPanelDeuda("productos");
    }

    // ----- Registrar abono de un cliente -----
    let abonoClienteContexto = null;

    function abrirModalAbonoCliente(grupo) {
        abonoClienteContexto = { clienteId: panelDeudaActual.id, grupoId: grupo.id };
        document.getElementById("abono-cliente-nombre").textContent = panelDeudaActual.nombre;
        // Sin numero es una deuda que no nacio de una venta facturada.
        document.getElementById("abono-cliente-factura").textContent = grupo.numero
            ? `factura N.º ${grupo.numero}`
            : `deuda del ${grupo.fecha}`;
        document.getElementById("abono-cliente-saldo").textContent = formatoMoneda(grupo.monto);
        document.getElementById("abono-cliente-monto").value = "";
        document.getElementById("abono-cliente-observaciones").value = "";
        document.getElementById("error-abono-cliente").style.display = "none";
        document.getElementById("overlay-abono-cliente").classList.add("abierto");
    }

    function cerrarModalAbonoCliente() {
        document.getElementById("overlay-abono-cliente").classList.remove("abierto");
        abonoClienteContexto = null;
    }

    document.getElementById("btn-cancelar-abono-cliente").addEventListener("click", cerrarModalAbonoCliente);
    document.getElementById("overlay-abono-cliente").addEventListener("click", (e) => {
        if (e.target.id === "overlay-abono-cliente") cerrarModalAbonoCliente();
    });

    document.getElementById("btn-guardar-abono-cliente").addEventListener("click", () => {
        if (!abonoClienteContexto) return;
        const monto = parseFloat(document.getElementById("abono-cliente-monto").value) || 0;
        const error = document.getElementById("error-abono-cliente");

        if (monto <= 0) {
            error.textContent = "El monto debe ser mayor a cero.";
            error.style.display = "block";
            return;
        }

        bridge.registrarAbonoCliente(
            abonoClienteContexto.clienteId,
            abonoClienteContexto.grupoId,
            monto,
            document.getElementById("abono-cliente-observaciones").value,
            (json) => {
                const res = JSON.parse(json);
                if (!res.ok) {
                    error.textContent = res.error;
                    error.style.display = "block";
                    return;
                }
                const deudor = panelDeudaActual;
                cerrarModalAbonoCliente();
                cargarDeudores();
                // Vuelve a abrir el panel para reflejar el saldo ya actualizado, y si
                // la deuda quedo completamente saldada, cerrarPanelDeuda la deja limpia.
                bridge.listarDeudasPorCliente(deudor.id, (json2) => {
                    const grupos = JSON.parse(json2);
                    const total = grupos.reduce((s, g) => s + g.monto, 0);
                    if (total <= 0.01) {
                        cerrarPanelDeuda();
                    } else {
                        abrirPanelDeuda({ ...deudor, monto: total });
                    }
                    if (res.abono_id) mostrarModalAbono(porAbonoCliente(res.abono_id));
                });
            }
        );
    });

    // ---------- Copias de seguridad ----------
    let backupARestaurar = null;

    const ETIQUETAS_TIPO_BACKUP = {
        auto: "cerrada",
        manual: "abierta",
        importada: "abierta",
        previa: "cerrada",
    };

    function mostrarMensajeBackup(texto, esError) {
        const error = document.getElementById("error-backups");
        const ok = document.getElementById("ok-backups");
        error.style.display = esError ? "block" : "none";
        ok.style.display = esError ? "none" : "block";
        (esError ? error : ok).textContent = texto;
    }

    function limpiarMensajeBackup() {
        document.getElementById("error-backups").style.display = "none";
        document.getElementById("ok-backups").style.display = "none";
    }

    function cargarBackups() {
        bridge.obtenerResumenBackups((json) => {
            const datos = JSON.parse(json);
            document.getElementById("backups-carpeta").textContent = datos.carpeta;
            document.getElementById("backups-total").textContent = datos.total;
            document.getElementById("backups-ultima").textContent = datos.ultima || "Ninguna todavía";
            renderizarBackups(datos.copias);
        });
    }

    function renderizarBackups(copias) {
        const tbody = document.getElementById("tabla-backups-body");
        const vacio = document.getElementById("vacio-backups");
        tbody.innerHTML = "";
        vacio.style.display = copias.length === 0 ? "block" : "none";

        copias.forEach((c) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${c.fecha}</td>
                <td><span class="etiqueta-estado ${ETIQUETAS_TIPO_BACKUP[c.tipo] || "cerrada"}">${c.tipo_etiqueta}</span></td>
                <td>${c.tamano_kb} KB</td>
                <td>${esc(c.nombre)}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-editar btn-restaurar-backup" data-nombre="${esc(c.nombre)}" data-fecha="${c.fecha}" title="Restaurar esta copia">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7"/><polyline points="3 4 3 10 9 10"/></svg>
                        </button>
                        <button class="btn-icono-editar btn-exportar-backup" data-nombre="${esc(c.nombre)}" title="Exportar a otra ubicación">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                        </button>
                        <button class="btn-icono-eliminar btn-eliminar-backup" data-nombre="${esc(c.nombre)}" title="Eliminar copia">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-restaurar-backup").forEach((btn) => {
            btn.addEventListener("click", () => abrirModalRestaurar(btn.dataset.nombre, btn.dataset.fecha));
        });

        tbody.querySelectorAll(".btn-exportar-backup").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.exportarBackup(btn.dataset.nombre, (json) => {
                    const res = JSON.parse(json);
                    if (!res.ok) {
                        if (res.error !== "cancelado") mostrarMensajeBackup(res.error, true);
                        return;
                    }
                    mostrarMensajeBackup(`Copia exportada a ${res.ruta}`, false);
                });
            });
        });

        tbody.querySelectorAll(".btn-eliminar-backup").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarBackup(btn.dataset.nombre, (json) => {
                    const res = JSON.parse(json);
                    if (!res.ok) return mostrarMensajeBackup(res.error, true);
                    limpiarMensajeBackup();
                    cargarBackups();
                });
            });
        });
    }

    document.getElementById("btn-crear-backup").addEventListener("click", () => {
        bridge.crearBackup((json) => {
            const res = JSON.parse(json);
            if (!res.ok) return mostrarMensajeBackup(res.error, true);
            mostrarMensajeBackup("Copia creada.", false);
            cargarBackups();
        });
    });

    document.getElementById("btn-importar-backup").addEventListener("click", () => {
        bridge.importarBackup((json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                if (res.error !== "cancelado") mostrarMensajeBackup(res.error, true);
                return;
            }
            mostrarMensajeBackup(
                "Copia importada. Ya aparece en la lista; para usarla, restáurala desde ahí.",
                false
            );
            cargarBackups();
        });
    });

    document.getElementById("btn-abrir-carpeta-backups").addEventListener("click", () => {
        bridge.abrirCarpetaBackups((json) => {
            const res = JSON.parse(json);
            if (!res.ok) mostrarMensajeBackup(res.error, true);
        });
    });

    // ----- Restaurar (destructivo: siempre pasa por confirmación) -----

    function abrirModalRestaurar(nombre, fecha) {
        backupARestaurar = nombre;
        document.getElementById("restaurar-fecha").textContent = fecha;
        document.getElementById("error-restaurar").style.display = "none";
        document.getElementById("overlay-restaurar").classList.add("abierto");
    }

    function cerrarModalRestaurar() {
        document.getElementById("overlay-restaurar").classList.remove("abierto");
        backupARestaurar = null;
    }

    document.getElementById("btn-cancelar-restaurar").addEventListener("click", cerrarModalRestaurar);
    document.getElementById("overlay-restaurar").addEventListener("click", (e) => {
        if (e.target.id === "overlay-restaurar") cerrarModalRestaurar();
    });

    document.getElementById("btn-confirmar-restaurar").addEventListener("click", () => {
        if (!backupARestaurar) return;
        bridge.restaurarBackup(backupARestaurar, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                const error = document.getElementById("error-restaurar");
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            cerrarModalRestaurar();
            mostrarMensajeBackup(
                `Datos restaurados. El estado anterior quedó guardado como ${res.copia_previa}.`,
                false
            );
            // Los datos de toda la app cambiaron: se recarga lo que está a la vista.
            cargarBackups();
            cargarNotificaciones();
        });
    });

    // ---------- Historial de acciones ----------
    let historialData = [];

    const ETIQUETAS_TIPO_HISTORIAL = {
        venta: "Venta",
        abono_cliente: "Abono de cliente",
        produccion: "Producción",
        ajuste_inventario: "Ajuste de inventario",
    };

    function cargarHistorial() {
        bridge.listarHistorial((json) => {
            historialData = JSON.parse(json);
            renderizarHistorial();
        });
    }

    function renderizarHistorial() {
        const tipo = document.getElementById("historial-filtro-tipo").value;
        const desde = document.getElementById("historial-filtro-desde").value;
        const hasta = document.getElementById("historial-filtro-hasta").value;
        const personas = document.getElementById("historial-filtro-personas").value.trim().toLowerCase();

        const filas = historialData.filter((h) => {
            if (tipo && h.tipo !== tipo) return false;
            if (desde && h.fecha_iso.slice(0, 10) < desde) return false;
            if (hasta && h.fecha_iso.slice(0, 10) > hasta) return false;
            if (personas && !h.involucrados.toLowerCase().includes(personas)) return false;
            return true;
        });

        const tbody = document.getElementById("tabla-historial-body");
        const vacio = document.getElementById("vacio-historial");
        const vacioBusqueda = document.getElementById("vacio-busqueda-historial");
        tbody.innerHTML = "";

        if (historialData.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (filas.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        filas.forEach((h) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${h.fecha}</td>
                <td><span class="badge-tipo-historial ${h.tipo}">${ETIQUETAS_TIPO_HISTORIAL[h.tipo] || h.tipo}</span></td>
                <td>${h.descripcion}</td>
                <td>${h.involucrados}</td>
            `;
            tbody.appendChild(tr);
        });
    }

    document.getElementById("historial-filtro-tipo").addEventListener("change", renderizarHistorial);
    document.getElementById("historial-filtro-desde").addEventListener("change", renderizarHistorial);
    document.getElementById("historial-filtro-hasta").addEventListener("change", renderizarHistorial);
    document.getElementById("historial-filtro-personas").addEventListener("input", alDejarDeEscribir(renderizarHistorial));

    document.getElementById("btn-limpiar-filtros-historial").addEventListener("click", () => {
        document.getElementById("historial-filtro-tipo").value = "";
        document.getElementById("historial-filtro-desde").value = "";
        document.getElementById("historial-filtro-hasta").value = "";
        document.getElementById("historial-filtro-personas").value = "";
        renderizarHistorial();
    });

    // ---------- Conexion con Python ----------
    new QWebChannel(qt.webChannelTransport, (channel) => {
        bridge = channel.objects.bridge;
        bridge.obtenerUsuario((json) => {
            const u = JSON.parse(json);
            const rolCapitalizado = u.rol.charAt(0).toUpperCase() + u.rol.slice(1);

            document.getElementById("sidebar-nombre-usuario").textContent = u.identificacion;
            document.getElementById("sidebar-rol-usuario").textContent = rolCapitalizado;
            document.getElementById("menu-nombre-usuario").textContent = u.identificacion;
            document.getElementById("menu-rol-usuario").textContent = rolCapitalizado;

            document.getElementById("topbar-titulo-app").textContent = `STITH (${rolCapitalizado.toUpperCase()})`;
            tituloBienvenida.textContent = `¡Bienvenido, ${rolCapitalizado}!`;
        });
        cargarInventario();
        cargarUbicaciones();
    });
})();
