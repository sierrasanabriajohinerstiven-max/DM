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
    const SECCIONES_ACTIVAS = new Set(["dashboard", "inventario", "personas", "ubicaciones", "asignacion", "ventas", "facturas", "cartera", "cierre", "calendario", "historial", "configuracion"]);
    const TITULOS = {
        dashboard: { titulo: "¡Bienvenido!", subtitulo: "Resumen general de tu negocio" },
        inventario: { titulo: "Inventario", subtitulo: "Administra los productos de la distribuidora" },
        personas: { titulo: "Clientes", subtitulo: "Los clientes con los que trabajas" },
        ubicaciones: { titulo: "Ubicaciones", subtitulo: "Los lugares donde trabajas, cada uno con su zona" },
        asignacion: { titulo: "Asignación de mercancía", subtitulo: "Entrega productos del inventario a tus vendedores" },
        ventas: { titulo: "Ventas", subtitulo: "Registra las ventas de tus vendedores y las de la empresa" },
        facturas: { titulo: "Facturas", subtitulo: "Consulta e imprime los recibos emitidos" },
        cartera: { titulo: "Cartera", subtitulo: "Lo que te deben los vendedores y los clientes" },
        cierre: { titulo: "Cierre de mercancía", subtitulo: "Verifica el dinero y la mercancía que entrega cada vendedor" },
        calendario: { titulo: "Calendario", subtitulo: "Movimientos de mercancía, ventas y cierres" },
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
            if (nombre === "asignacion") cargarTarjetasVendedores();
            if (nombre === "ventas") cargarMercanciasActivas();
            if (nombre === "facturas") cargarFacturas();
            if (nombre === "cartera") cargarCartera();
            if (nombre === "cierre") cargarTarjetasCierre();
            if (nombre === "calendario") cargarCalendario();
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

        bridge.obtenerUltimasAsignaciones((json) => {
            const items = JSON.parse(json);
            llenarTabla("tabla-asignaciones", "vacio-asignaciones", items, (a) => `
                <td>${a.fecha}</td><td>${a.vendedor}</td><td>${a.productos} productos</td><td>${formatoMoneda(a.valor_total)}</td>
            `);
        });

        bridge.obtenerDeudasPorCobrar((json) => {
            const items = JSON.parse(json);
            llenarTabla("tabla-deudas", "vacio-deudas", items, (d) => `
                <td>${d.cliente}</td><td>${formatoMoneda(d.monto)}</td><td>${d.ultimo_abono}</td><td>${d.dias}</td>
            `);
        });

        bridge.obtenerActividadVendedores((json) => {
            const items = JSON.parse(json);
            llenarTabla("tabla-vendedores", "vacio-vendedores", items, (v) => `
                <td>${v.vendedor}</td><td>${formatoMoneda(v.ventas)}</td><td>${formatoMoneda(v.recaudado)}</td><td>${v.recibos}</td>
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

    ["natural", "empresa", "vendedor"].forEach((prefix) => {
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

    // Clientes y vendedores viven en la misma tabla y se distinguen por el rol.
    // Por dentro siguen siendo cosas distintas -el vendedor tiene zona y
    // mercancia; el cliente, deudas y bloqueo-, asi que cada fila conserva sus
    // propias acciones y su propia ficha.
    function personasUnificadas() {
        return [
            ...clientesData.map((c) => ({ ...c, rol: "cliente" })),
            ...vendedoresData.map((v) => ({ ...v, rol: "vendedor" })),
        ].sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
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
            const esCliente = p.rol === "cliente";
            const tipo = esCliente
                ? `<span class="badge-tipo-cliente ${p.tipo}">${p.tipo === "empresa" ? "Empresa" : "Natural"}</span>`
                : "-";
            const documento = esCliente
                ? `${ETIQUETAS_TIPO_DOCUMENTO[p.tipo_documento] || p.tipo_documento} ${p.identificacion}`
                : p.identificacion;
            // El bloqueo se ve aqui para que no sorprenda al intentar la venta.
            const marcaBloqueo = p.bloqueado
                ? ` <span class="badge-bloqueado" title="No se le pueden hacer ventas hasta que abone lo vencido">Bloqueado</span>`
                : "";
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${p.nombre}${marcaBloqueo}</td>
                <td>
                    <span class="badge-rol ${p.rol}">${esCliente ? "Cliente" : "Vendedor"}</span>
                    ${esCliente ? `<span class="badge-zona">${p.es_reparto ? "Reparto" : "Mostrador"}</span>` : ""}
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
                        ${esCliente
                            ? `<button class="btn-icono-ver btn-historial-cliente" data-rol="cliente" data-id="${p.id}" title="Ver historial de compras">${ojo}</button>`
                            : `<button class="btn-icono-ver" data-rol="vendedor" data-id="${p.id}" title="Ver informacion">${ojo}</button>`}
                        <button class="btn-icono-editar" data-rol="${p.rol}" data-id="${p.id}" title="Editar">${lapiz}</button>
                        <button class="btn-icono-eliminar" data-rol="${p.rol}" data-id="${p.id}" title="Eliminar">${tacho}</button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        const buscar = (btn) =>
            (btn.dataset.rol === "cliente" ? clientesData : vendedoresData).find(
                (x) => x.id === parseInt(btn.dataset.id, 10)
            );

        tbody.querySelectorAll(".btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => {
                const v = buscar(btn);
                if (!v) return;
                if (btn.dataset.rol === "cliente") abrirHistorialCliente(v);
                else abrirDashboardVendedor(v);
            });
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const persona = buscar(btn);
                if (!persona) return;
                if (btn.dataset.rol === "vendedor") abrirModalVendedor(persona);
                else if (persona.tipo === "empresa") abrirModalEmpresa(persona);
                else abrirModalNatural(persona);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                // El borrado puede negarse: una persona con movimientos deja
                // documentos sin dueño. Antes la negativa era una excepcion que
                // moria en el puente y el boton parecia no hacer nada.
                const alTerminar = (json) => {
                    const r = JSON.parse(json);
                    if (!r.ok) {
                        mostrarAviso(r.titulo, r.error, r.detalles);
                        return;
                    }
                    if (btn.dataset.rol === "vendedor") cargarVendedores();
                    else cargarClientes();
                };
                if (btn.dataset.rol === "vendedor") bridge.eliminarEmpleado(id, alTerminar);
                else bridge.eliminarCliente(id, alTerminar);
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

    // Los dos cargadores siguen existiendo porque medio codigo los llama despues
    // de guardar; ahora los dos terminan pintando la misma tabla.
    const renderizarClientes = renderizarPersonas;
    const renderizarVendedores = renderizarPersonas;

    function cargarPersonas() {
        mostrarVistaPersonas("tabla");
        cargarZonasParaFichas();
        cargarClientes();
        // Los vendedores ya no se dan de alta ni se muestran aqui (la tienda
        // no usa el sistema de rutas); vendedoresData se queda vacio a
        // proposito, asi que personasUnificadas() solo trae clientes.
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

    // ---------- Vendedores ----------
    let vendedoresData = [];
    let vendedorEditandoId = null;

    function cargarVendedores() {
        bridge.listarEmpleados((json) => {
            vendedoresData = JSON.parse(json);
            renderizarVendedores();
        });
    }


    const overlayVendedor = document.getElementById("overlay-vendedor");

    function abrirModalVendedor(vendedor) {
        vendedorEditandoId = vendedor ? vendedor.id : null;
        document.getElementById("titulo-modal-vendedor").textContent = vendedor ? "Editar vendedor" : "Nuevo vendedor";
        document.getElementById("btn-guardar-vendedor").textContent = vendedor ? "Guardar cambios" : "Guardar";

        document.getElementById("vendedor-nombre").value = vendedor ? vendedor.nombre : "";
        document.getElementById("vendedor-identificacion").value = vendedor ? vendedor.identificacion : "";
        document.getElementById("vendedor-telefono").value = vendedor ? vendedor.telefono || "" : "";
        document.getElementById("vendedor-correo").value = vendedor ? vendedor.correo : "";
        document.getElementById("vendedor-tipo-sangre").value = vendedor ? vendedor.tipo_sangre || "" : "";
        // Los tres niveles finos se pasan aqui para que el desplegable ya se
        // abra con lo que tenia el registro, aunque esa combinacion ya no este
        // en el catalogo de Ubicaciones.
        refrescarSelectoresUbicacionCliente(
            "vendedor",
            vendedor ? vendedor.departamento : "",
            vendedor ? vendedor.municipio : "",
            vendedor
                ? {
                      centro_poblado: vendedor.centro_poblado || "",
                      corregimiento: vendedor.corregimiento || "",
                      barrio: vendedor.barrio || "",
                  }
                : null
        );
        llenarSelectZona("vendedor-zona", vendedor ? vendedor.zona : "");
        document.getElementById("vendedor-direccion").value = vendedor ? vendedor.direccion : "";
        document.getElementById("vendedor-referencia").value = vendedor ? vendedor.referencia || "" : "";
        document.getElementById("error-vendedor").style.display = "none";

        overlayVendedor.classList.add("abierto");
    }
    const cerrarModalVendedor = () => overlayVendedor.classList.remove("abierto");

    // El boton "Agregar vendedor" se quito del menu (la tienda ya no da de
    // alta vendedores desde aqui), pero el modal se deja intacto por si se
    // vuelve a necesitar el sistema de rutas mas adelante.
    document.getElementById("btn-cancelar-vendedor").addEventListener("click", cerrarModalVendedor);
    overlayVendedor.addEventListener("click", (e) => { if (e.target === overlayVendedor) cerrarModalVendedor(); });

    document.getElementById("btn-guardar-vendedor").addEventListener("click", () => {
        const error = document.getElementById("error-vendedor");
        error.style.display = "none";

        const nombre = document.getElementById("vendedor-nombre").value.trim();
        const identificacion = document.getElementById("vendedor-identificacion").value.trim();
        const correo = document.getElementById("vendedor-correo").value.trim();

        const datos = {
            nombre,
            identificacion,
            telefono: document.getElementById("vendedor-telefono").value.trim(),
            correo,
            tipo_sangre: document.getElementById("vendedor-tipo-sangre").value,
            departamento: document.getElementById("vendedor-departamento").value,
            municipio: document.getElementById("vendedor-municipio").value,
            centro_poblado: document.getElementById("vendedor-centro-poblado").value.trim(),
            corregimiento: document.getElementById("vendedor-corregimiento").value.trim(),
            barrio: document.getElementById("vendedor-barrio").value.trim(),
            zona: document.getElementById("vendedor-zona").value.trim(),
            direccion: document.getElementById("vendedor-direccion").value.trim(),
            referencia: document.getElementById("vendedor-referencia").value.trim(),
        };

        // Antes esto cerraba el modal pasara lo que pasara. Si el guardado
        // fallaba (un documento repetido, un campo obligatorio vacio) el
        // vendedor no quedaba creado y la pantalla no decia nada.
        const alTerminar = (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            cerrarModalVendedor();
            cargarVendedores();
        };

        if (vendedorEditandoId !== null) {
            bridge.editarEmpleado(vendedorEditandoId, JSON.stringify(datos), alTerminar);
        } else {
            bridge.crearEmpleado(JSON.stringify(datos), alTerminar);
        }
    });

    // ---------- Filtros de ubicación (Clientes y Vendedores) ----------
    // Las opciones salen siempre del catálogo de Ubicaciones (ubicacionesData),
    // no de los clientes/vendedores ya cargados, para que aparezcan apenas se
    // registre una ubicación aunque todavía nadie la esté usando.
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

    // ---------- Asignación de mercancía ----------
    let asignacionEmpleados = [];
    let asignacionResumen = {};
    let asignacionEmpleadoActual = null;
    let asignacionInventario = [];
    let asignacionBorrador = []; // lista en construccion: {producto_id, nombre, precio, cantidad}

    function inicialesDeNombre(nombre) {
        return nombre
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map((p) => p.charAt(0).toUpperCase())
            .join("");
    }

    function textoCuentaRegresiva(fechaLimiteIso) {
        if (!fechaLimiteIso) {
            return { clase: "sin-fecha", texto: "No se definió una fecha límite de devolución." };
        }
        const hoy = new Date();
        hoy.setHours(0, 0, 0, 0);
        const limite = new Date(fechaLimiteIso + "T00:00:00");
        const dias = Math.round((limite - hoy) / 86400000);
        const fechaTexto = limite.toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });

        if (dias < 0) {
            return { clase: "vencido", texto: `La fecha límite venció hace ${Math.abs(dias)} día(s) (era el ${fechaTexto}).` };
        }
        if (dias === 0) {
            return { clase: "pronto", texto: `Hoy es el día límite para que el vendedor regrese con la mercancía.` };
        }
        if (dias <= 3) {
            return { clase: "pronto", texto: `Quedan ${dias} día(s) para la devolución (vence el ${fechaTexto}).` };
        }
        return { clase: "ok", texto: `Quedan ${dias} día(s) para la devolución (vence el ${fechaTexto}).` };
    }

    function mostrarVistaAsignacion(vista) {
        document.getElementById("asignacion-vista-tarjetas").style.display = vista === "tarjetas" ? "block" : "none";
        document.getElementById("asignacion-vista-trabajo").style.display = vista === "trabajo" ? "block" : "none";
        document.getElementById("asignacion-vista-detalle").style.display = vista === "detalle" ? "block" : "none";
    }

    function refrescarDatosTarjetasVendedores(alTerminar) {
        bridge.listarEmpleados((json) => {
            asignacionEmpleados = JSON.parse(json).filter((e) => e.activo);
            bridge.obtenerResumenAsignaciones((json2) => {
                asignacionResumen = JSON.parse(json2);
                if (alTerminar) alTerminar();
            });
        });
    }

    function cargarTarjetasVendedores() {
        mostrarVistaAsignacion("tarjetas");
        refrescarDatosTarjetasVendedores(renderizarTarjetasVendedores);
    }

    function renderizarTarjetasVendedores() {
        const filtro = document.getElementById("input-buscar-tarjeta-vendedor").value.trim().toLowerCase();
        const empleados = filtro
            ? asignacionEmpleados.filter((e) => e.nombre.toLowerCase().includes(filtro))
            : asignacionEmpleados;

        const grid = document.getElementById("grid-tarjetas-vendedores");
        const vacio = document.getElementById("vacio-tarjetas-vendedores");
        grid.innerHTML = "";

        if (empleados.length === 0) {
            vacio.style.display = "block";
            return;
        }
        vacio.style.display = "none";

        empleados.forEach((e) => {
            const resumen = asignacionResumen[e.id];
            const tieneAsignacion = !!resumen;
            const infoFecha = tieneAsignacion && resumen.fecha_limite ? textoCuentaRegresiva(resumen.fecha_limite) : null;

            const tarjeta = document.createElement("div");
            tarjeta.className = "tarjeta-vendedor";
            tarjeta.innerHTML = `
                <div class="tarjeta-vendedor-header">
                    <div class="avatar-vendedor">${inicialesDeNombre(e.nombre)}</div>
                    <div>
                        <div class="nombre">${e.nombre}</div>
                        <div class="documento">${e.identificacion}</div>
                    </div>
                </div>
                <div class="tarjeta-vendedor-info">
                    <div>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>
                        ${e.municipio}, ${e.departamento}
                    </div>
                    ${
                        tieneAsignacion
                            ? `
                    <div>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8 12 3 3 8l9 5 9-5Z"/><path d="M3 8v8l9 5 9-5V8"/></svg>
                        ${resumen.productos} productos asignados
                    </div>
                    <div class="valor-mercancia">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/></svg>
                        ${formatoMoneda(resumen.total_valor)} en mercancía
                    </div>
                    ${infoFecha ? `<div class="cuenta-regresiva-mini ${infoFecha.clase}">${infoFecha.texto}</div>` : ""}
                    `
                            : `<div>Sin mercancía asignada todavía.</div>`
                    }
                </div>
                ${
                    tieneAsignacion
                        ? `
                <div class="tarjeta-vendedor-acciones">
                    <button class="boton-secundario boton-ver-detalle-mercancia" data-id="${e.id}">Ver detalles</button>
                    <button class="boton-primario boton-asignar-mercancia" data-id="${e.id}">Agregar mercancía</button>
                </div>
                `
                        : `<button class="boton-primario boton-asignar-mercancia" data-id="${e.id}">Asignar mercancía</button>`
                }
            `;
            tarjeta.querySelector(".boton-asignar-mercancia").addEventListener("click", () => iniciarAsignacion(e));
            const botonDetalle = tarjeta.querySelector(".boton-ver-detalle-mercancia");
            if (botonDetalle) botonDetalle.addEventListener("click", () => abrirDetalleAsignacion(e));
            grid.appendChild(tarjeta);
        });
    }

    document.getElementById("input-buscar-tarjeta-vendedor").addEventListener("input", alDejarDeEscribir(renderizarTarjetasVendedores));
    document.getElementById("btn-volver-asignacion").addEventListener("click", cargarTarjetasVendedores);
    document.getElementById("btn-volver-detalle-asignacion").addEventListener("click", cargarTarjetasVendedores);

    // ----- Sobrantes pendientes de una ronda anterior ya cerrada -----
    let sobrantesEmpleadoActual = null;
    let sobrantesItems = [];
    let sobrantesVerTodo = false;

    function iniciarAsignacion(empleado) {
        bridge.obtenerSobrantesPendientes(empleado.id, (json) => {
            const datos = JSON.parse(json);
            if (datos.existen) abrirModalSobrantes(empleado, datos);
            else abrirTrabajoAsignacion(empleado);
        });
    }

    function abrirModalSobrantes(empleado, datos) {
        sobrantesEmpleadoActual = empleado;
        sobrantesItems = datos.items;
        sobrantesVerTodo = false;

        document.getElementById("sobrantes-nombre-vendedor").textContent = empleado.nombre;
        document.getElementById("sobrantes-total-unidades").textContent = datos.total_unidades;
        document.getElementById("sobrantes-total-valor").textContent = formatoMoneda(datos.total_valor);

        renderizarListaSobrantes();
        document.getElementById("overlay-sobrantes").classList.add("abierto");
    }

    function renderizarListaSobrantes() {
        const tbody = document.querySelector("#tabla-sobrantes tbody");
        tbody.innerHTML = "";
        const items = sobrantesVerTodo ? sobrantesItems : sobrantesItems.slice(0, 4);
        items.forEach((i) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `<td>${i.nombre}</td><td>${i.cantidad}</td><td>${formatoMoneda(i.precio)}</td><td>${formatoMoneda(i.cantidad * i.precio)}</td>`;
            tbody.appendChild(tr);
        });

        const botonVerMas = document.getElementById("btn-sobrantes-ver-mas");
        if (sobrantesItems.length > 4) {
            botonVerMas.style.display = "inline-flex";
            botonVerMas.textContent = sobrantesVerTodo ? "Ver menos" : `Ver más (${sobrantesItems.length - 4})`;
        } else {
            botonVerMas.style.display = "none";
        }
    }

    document.getElementById("btn-sobrantes-ver-mas").addEventListener("click", () => {
        sobrantesVerTodo = !sobrantesVerTodo;
        renderizarListaSobrantes();
    });

    function cerrarModalSobrantes() {
        document.getElementById("overlay-sobrantes").classList.remove("abierto");
    }
    document.getElementById("btn-cerrar-sobrantes").addEventListener("click", cerrarModalSobrantes);

    document.getElementById("btn-sobrantes-nueva").addEventListener("click", () => {
        const empleado = sobrantesEmpleadoActual;
        bridge.resolverSobrantes(empleado.id, "nueva", () => {
            cerrarModalSobrantes();
            abrirTrabajoAsignacion(empleado);
        });
    });

    document.getElementById("btn-sobrantes-inventario").addEventListener("click", () => {
        const empleado = sobrantesEmpleadoActual;
        bridge.resolverSobrantes(empleado.id, "inventario", () => {
            cerrarModalSobrantes();
            abrirTrabajoAsignacion(empleado);
        });
    });

    // ----- Vista de trabajo: construir la lista -----
    function abrirTrabajoAsignacion(empleado) {
        asignacionEmpleadoActual = empleado;
        asignacionBorrador = [];
        document.getElementById("asignacion-nombre-vendedor").textContent = `Asignar mercancía · ${empleado.nombre}`;
        document.getElementById("input-buscar-asignacion-producto").value = "";
        document.getElementById("input-filtrar-asignados").value = "";
        cerrarResultadosBusqueda();
        document.getElementById("texto-fecha-limite-asignacion").textContent = "";
        ocultarErrorAsignacion();
        mostrarVistaAsignacion("trabajo");
        cargarInventarioAsignacion();
        renderizarBorrador();

        bridge.obtenerFechaLimiteMesActual((fechaIso) => {
            const fecha = new Date(fechaIso + "T00:00:00");
            document.getElementById("texto-fecha-limite-asignacion").textContent = fecha.toLocaleDateString("es-CO", {
                weekday: "long",
                day: "numeric",
                month: "long",
                year: "numeric",
            });
        });
    }

    function mostrarErrorAsignacion(mensaje) {
        const el = document.getElementById("mensaje-error-asignacion");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorAsignacion() {
        document.getElementById("mensaje-error-asignacion").style.display = "none";
    }

    function cargarInventarioAsignacion() {
        // Ya no pinta una tabla fija: solo guarda el inventario para que el
        // buscador y el panelito de "agregar" lo consulten.
        bridge.listarProductos((json) => {
            asignacionInventario = JSON.parse(json);
        });
    }

    function cantidadEnBorrador(productoId) {
        const item = asignacionBorrador.find((i) => i.producto_id === productoId);
        return item ? item.cantidad : 0;
    }

    // La categoria ayuda a distinguir dos productos que se llaman igual
    // (mismo nombre en dos categorias distintas), asi que acompana al nombre
    // tanto al elegir como en la lista ya armada.
    function celdaProductoAsignacion(nombre, descripcion) {
        return `
            <div class="celda-producto-asignacion">
                <span>${nombre}</span>
                ${descripcion ? `<span class="desc-producto-fila">${descripcion}</span>` : ""}
            </div>
        `;
    }

    // ----- Buscador de productos (reemplaza la tabla de inventario que vivía fija) -----
    // Antes el inventario completo estaba siempre en pantalla. Ahora se busca: al
    // pararse en el campo aparece una tablita filtrable, y elegir un producto abre
    // un panelito para la cantidad y el precio de esta entrega.
    const buscadorProductoAsig = document.getElementById("input-buscar-asignacion-producto");
    const cajaResultadosAsig = document.getElementById("resultados-productos-asignacion");
    let resultadosBusquedaAsig = [];
    let indiceResaltadoAsig = -1;

    function productosParaAgregar(filtro) {
        const q = normalizarBusqueda(filtro);
        return asignacionInventario
            .map((p) => ({ ...p, disponible: p.stock - cantidadEnBorrador(p.id) }))
            .filter(
                (p) =>
                    !q ||
                    normalizarBusqueda(p.nombre).includes(q) ||
                    normalizarBusqueda(p.codigo).includes(q)
            );
    }

    function abrirResultadosBusqueda() {
        renderizarResultadosBusqueda();
        cajaResultadosAsig.style.display = "block";
    }

    function cerrarResultadosBusqueda() {
        cajaResultadosAsig.style.display = "none";
        indiceResaltadoAsig = -1;
    }

    function renderizarResultadosBusqueda() {
        resultadosBusquedaAsig = productosParaAgregar(buscadorProductoAsig.value);
        const tbody = document.getElementById("resultados-productos-asignacion-body");
        const vacio = document.getElementById("resultados-productos-vacio");
        tbody.innerHTML = "";

        // Si no hay nada resaltado (o quedó fuera de rango), se resalta el primero
        // que tenga stock.
        if (indiceResaltadoAsig < 0 || indiceResaltadoAsig >= resultadosBusquedaAsig.length) {
            indiceResaltadoAsig = resultadosBusquedaAsig.findIndex((p) => p.disponible > 0);
        }

        resultadosBusquedaAsig.forEach((p, idx) => {
            const sinStock = p.disponible <= 0;
            const tr = document.createElement("tr");
            tr.className = `${idx === indiceResaltadoAsig ? "resaltado " : ""}${sinStock ? "sin-stock" : ""}`.trim();
            tr.innerHTML = `
                <td>${celdaProductoAsignacion(p.nombre, p.categoria)}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td class="${sinStock ? "badge-stock-bajo" : ""}">${p.disponible}</td>
            `;
            if (!sinStock) {
                // mousedown y no click: el click llegaría después del blur del
                // input, que ya habría cerrado la tabla.
                tr.addEventListener("mousedown", (e) => {
                    e.preventDefault();
                    elegirProductoParaAgregar(p);
                });
            }
            tbody.appendChild(tr);
        });

        vacio.style.display = resultadosBusquedaAsig.length === 0 ? "block" : "none";
    }

    function moverResaltadoAsig(paso) {
        const n = resultadosBusquedaAsig.length;
        if (!n) return;
        let idx = indiceResaltadoAsig;
        for (let intentos = 0; intentos < n; intentos++) {
            idx = (idx + paso + n) % n;
            if (resultadosBusquedaAsig[idx].disponible > 0) break; // salta los agotados
        }
        indiceResaltadoAsig = idx;
        renderizarResultadosBusqueda();
        const fila = document.querySelectorAll("#resultados-productos-asignacion-body tr")[indiceResaltadoAsig];
        if (fila) fila.scrollIntoView({ block: "nearest" });
    }

    const redibujarResultadosAsig = alDejarDeEscribir(abrirResultadosBusqueda);

    buscadorProductoAsig.addEventListener("focus", abrirResultadosBusqueda);
    buscadorProductoAsig.addEventListener("input", () => {
        indiceResaltadoAsig = -1;
        redibujarResultadosAsig();
    });
    buscadorProductoAsig.addEventListener("blur", () => {
        // Un respiro para dejar pasar el mousedown de una fila antes de cerrar.
        setTimeout(cerrarResultadosBusqueda, 120);
    });
    buscadorProductoAsig.addEventListener("keydown", (e) => {
        if (cajaResultadosAsig.style.display === "none") return;
        if (e.key === "ArrowDown") {
            e.preventDefault();
            if (redibujarResultadosAsig.hayPendiente()) redibujarResultadosAsig.yaMismo();
            moverResaltadoAsig(1);
        } else if (e.key === "ArrowUp") {
            e.preventDefault();
            if (redibujarResultadosAsig.hayPendiente()) redibujarResultadosAsig.yaMismo();
            moverResaltadoAsig(-1);
        } else if (e.key === "Enter") {
            e.preventDefault();
            // Si venias escribiendo rapido, la lista puede ir un paso atras:
            // se dibuja ya mismo para que Enter elija el producto que se ve.
            if (redibujarResultadosAsig.hayPendiente()) redibujarResultadosAsig.yaMismo();
            const p = resultadosBusquedaAsig[indiceResaltadoAsig];
            if (p && p.disponible > 0) elegirProductoParaAgregar(p);
        } else if (e.key === "Escape") {
            cerrarResultadosBusqueda();
        }
    });

    // ----- Panelito de "agregar producto": cantidad + precio de esta entrega -----
    let productoParaAgregar = null;

    function mostrarErrorAgregar(mensaje) {
        const el = document.getElementById("error-agregar-asignacion");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorAgregar() {
        document.getElementById("error-agregar-asignacion").style.display = "none";
    }

    function disponibleDe(producto) {
        return producto.stock - cantidadEnBorrador(producto.id);
    }

    function elegirProductoParaAgregar(producto) {
        productoParaAgregar = producto;
        cerrarResultadosBusqueda();
        ocultarErrorAsignacion();
        ocultarErrorAgregar();

        const disponible = disponibleDe(producto);
        const existente = asignacionBorrador.find((i) => i.producto_id === producto.id);

        document.getElementById("agregar-asignacion-titulo").textContent = producto.nombre;
        document.getElementById("agregar-asignacion-sub").textContent = producto.descripcion || "";
        document.getElementById("agregar-asignacion-stock").textContent = `Disponible: ${disponible}`;

        const inputCant = document.getElementById("input-agregar-cantidad");
        const inputPrecio = document.getElementById("input-agregar-precio");
        inputCant.max = disponible;
        inputCant.value = "";
        // Si el producto ya estaba en la lista, respeta el precio que le pusiste;
        // si es nuevo, arranca con el del inventario.
        inputPrecio.value = existente ? existente.precio_asignacion : producto.precio;

        document.getElementById("overlay-agregar-asignacion").classList.add("abierto");
        // El foco cae de una en la cantidad; el resto del flujo es a punta de Enter.
        setTimeout(() => {
            inputCant.focus();
            inputCant.select();
        }, 30);
    }

    function cerrarPanelAgregar() {
        document.getElementById("overlay-agregar-asignacion").classList.remove("abierto");
        productoParaAgregar = null;
        // Devuelve el foco al buscador para seguir agregando sin tocar el mouse.
        buscadorProductoAsig.focus();
    }

    function confirmarAgregarProducto() {
        if (!productoParaAgregar) return;
        const producto = productoParaAgregar;
        const disponible = disponibleDe(producto);
        const cantidad = parseInt(document.getElementById("input-agregar-cantidad").value, 10) || 0;
        const precioCrudo = parseFloat(document.getElementById("input-agregar-precio").value);
        const precio = Number.isFinite(precioCrudo) && precioCrudo >= 0 ? precioCrudo : producto.precio;

        if (cantidad <= 0) {
            mostrarErrorAgregar("Ingresa una cantidad válida.");
            return;
        }
        if (cantidad > disponible) {
            mostrarErrorAgregar(`Solo hay ${disponible} unidades disponibles.`);
            return;
        }

        const existente = asignacionBorrador.find((i) => i.producto_id === producto.id);
        if (existente) {
            existente.cantidad += cantidad;
            existente.precio_asignacion = precio;
        } else {
            asignacionBorrador.push({
                producto_id: producto.id,
                nombre: producto.nombre,
                descripcion: producto.categoria || "",
                // `precio` es el del inventario; `precio_asignacion`, el de esta entrega.
                precio: producto.precio,
                precio_asignacion: precio,
                cantidad,
            });
        }

        buscadorProductoAsig.value = "";
        renderizarBorrador();
        cerrarPanelAgregar();
    }

    document.getElementById("input-agregar-cantidad").addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            // Enter en cantidad no agrega todavía: valida y salta al precio.
            e.preventDefault();
            if (!productoParaAgregar) return;
            const disponible = disponibleDe(productoParaAgregar);
            const cantidad = parseInt(e.target.value, 10) || 0;
            if (cantidad <= 0) {
                mostrarErrorAgregar("Ingresa una cantidad válida.");
                return;
            }
            if (cantidad > disponible) {
                mostrarErrorAgregar(`Solo hay ${disponible} unidades disponibles.`);
                return;
            }
            ocultarErrorAgregar();
            const inputPrecio = document.getElementById("input-agregar-precio");
            inputPrecio.focus();
            inputPrecio.select();
        } else if (e.key === "Escape") {
            cerrarPanelAgregar();
        }
    });

    document.getElementById("input-agregar-precio").addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            // Enter en precio sí cierra el panel y agrega el producto.
            e.preventDefault();
            confirmarAgregarProducto();
        } else if (e.key === "Escape") {
            cerrarPanelAgregar();
        }
    });

    document.getElementById("btn-confirmar-agregar-asignacion").addEventListener("click", confirmarAgregarProducto);
    document.getElementById("btn-cancelar-agregar-asignacion").addEventListener("click", cerrarPanelAgregar);
    document.getElementById("overlay-agregar-asignacion").addEventListener("click", (e) => {
        if (e.target.id === "overlay-agregar-asignacion") cerrarPanelAgregar();
    });

    document.getElementById("input-filtrar-asignados").addEventListener("input", alDejarDeEscribir(renderizarBorrador));

    function renderizarBorrador() {
        const tbody = document.getElementById("tabla-asignacion-borrador-body");
        const vacio = document.getElementById("vacio-asignacion-borrador");
        const filtro = normalizarBusqueda(document.getElementById("input-filtrar-asignados").value);
        tbody.innerHTML = "";

        // Los totales cuentan TODO lo agregado, no solo lo que deja ver el
        // filtro: el filtro sirve para encontrar una fila, no para recalcular.
        let totalUnidades = 0;
        let totalValor = 0;
        asignacionBorrador.forEach((item) => {
            totalUnidades += item.cantidad;
            totalValor += item.cantidad * item.precio_asignacion;
        });

        const visibles = filtro
            ? asignacionBorrador.filter(
                  (i) =>
                      normalizarBusqueda(i.nombre).includes(filtro) ||
                      normalizarBusqueda(i.descripcion).includes(filtro)
              )
            : asignacionBorrador;

        visibles.forEach((item) => {
            const precio = item.precio_asignacion;
            const cambiado = precio !== item.precio;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${celdaProductoAsignacion(item.nombre, item.descripcion)}</td>
                <td>${item.cantidad}</td>
                <td>
                    <div class="celda-precio-asignacion">
                        <input type="number" class="input-precio-asignacion" min="0" step="1"
                               value="${precio}" data-id="${item.producto_id}" />
                        ${
                            cambiado
                                ? `<span class="precio-cambiado" title="Precio del inventario">antes ${formatoMoneda(item.precio)}</span>`
                                : ""
                        }
                    </div>
                </td>
                <td>${formatoMoneda(item.cantidad * precio)}</td>
                <td>
                    <button class="btn-icono-eliminar" data-id="${item.producto_id}" title="Quitar de la lista">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        if (asignacionBorrador.length === 0) {
            vacio.style.display = "block";
            vacio.querySelector("p").textContent = "Aún no has agregado productos a la lista.";
        } else if (visibles.length === 0) {
            vacio.style.display = "block";
            vacio.querySelector("p").textContent = "Ningún producto agregado coincide con la búsqueda.";
        } else {
            vacio.style.display = "none";
        }
        document.getElementById("asignacion-total-unidades").textContent = totalUnidades;
        document.getElementById("asignacion-total-valor").textContent = formatoMoneda(totalValor);

        // El precio se recalcula al salir del campo y no en cada tecla: redibujar
        // la tabla mientras se escribe le quitaría el foco al input a media cifra.
        tbody.querySelectorAll(".input-precio-asignacion").forEach((input) => {
            input.addEventListener("change", () => {
                const id = parseInt(input.dataset.id, 10);
                const item = asignacionBorrador.find((i) => i.producto_id === id);
                if (!item) return;
                const valor = parseFloat(input.value);
                // Un precio vacío o negativo no dice nada: se vuelve al del inventario.
                item.precio_asignacion = Number.isFinite(valor) && valor >= 0 ? valor : item.precio;
                renderizarBorrador();
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                asignacionBorrador = asignacionBorrador.filter((i) => i.producto_id !== id);
                renderizarBorrador();
            });
        });
    }

    document.getElementById("btn-guardar-lista-asignacion").addEventListener("click", () => {
        ocultarErrorAsignacion();

        if (asignacionBorrador.length === 0) {
            mostrarErrorAsignacion("Agrega al menos un producto a la lista.");
            return;
        }

        const items = asignacionBorrador.map((i) => ({
            producto_id: i.producto_id,
            cantidad: i.cantidad,
            // Va siempre, aunque no se haya tocado: el backend no tiene por qué
            // adivinar cuál de los dos precios se quiso usar.
            precio_unitario: i.precio_asignacion,
        }));

        bridge.guardarListaAsignacion(asignacionEmpleadoActual.id, JSON.stringify(items), (json) => {
            const resultado = JSON.parse(json);
            if (!resultado.ok) {
                mostrarErrorAsignacion(resultado.error);
                return;
            }
            cargarTarjetasVendedores();
            // La entrega acaba de ocurrir y es cuando hay que darle el papel al
            // vendedor, igual que la factura al cerrar una venta.
            if (resultado.entrega_id) mostrarModalEntrega(resultado.entrega_id);
        });
    });

    // ----- Vista de detalle: mercancia ya asignada (solo lectura + exportar/imprimir) -----
    let asignacionDetalleActual = { fecha_limite: null, detalles: [] };

    function mostrarErrorDetalleAsignacion(mensaje) {
        const el = document.getElementById("mensaje-error-detalle-asignacion");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorDetalleAsignacion() {
        document.getElementById("mensaje-error-detalle-asignacion").style.display = "none";
    }

    function abrirDetalleAsignacion(empleado) {
        asignacionEmpleadoActual = empleado;
        document.getElementById("detalle-asignacion-nombre-vendedor").textContent = `Detalles de mercancía · ${empleado.nombre}`;
        ocultarErrorDetalleAsignacion();
        mostrarVistaAsignacion("detalle");
        bridge.obtenerAsignacion(empleado.id, (json) => {
            asignacionDetalleActual = JSON.parse(json);
            renderizarDetalleMercancia();
            renderizarEntregasMercancia();
        });
    }

    function renderizarDetalleMercancia() {
        const { fecha_limite: fechaLimite, detalles } = asignacionDetalleActual;

        const info = textoCuentaRegresiva(fechaLimite);
        const banner = document.getElementById("detalle-asignacion-countdown");
        banner.className = `aviso-vencimiento ${info.clase}`;
        banner.textContent = info.texto;

        const tbody = document.getElementById("tabla-detalle-mercancia-body");
        tbody.innerHTML = "";

        const cerrada = asignacionDetalleActual.cerrada;
        let totalUnidades = 0;
        let totalValor = 0;

        detalles.forEach((d) => {
            totalUnidades += d.cantidad;
            totalValor += d.cantidad * d.precio;
            // Solo se devuelve lo que todavía tiene en la mano, y solo mientras el
            // ciclo siga abierto: en uno cerrado eso ya cuenta como mercancía sobrante.
            const puedeDevolver = !cerrada && d.disponible > 0;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${d.nombre}</td>
                <td>${d.cantidad}</td>
                <td>${d.disponible}</td>
                <td>${d.devuelta > 0 ? d.devuelta : "-"}</td>
                <td>${formatoMoneda(d.precio)}</td>
                <td>${formatoMoneda(d.cantidad * d.precio)}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        ${puedeDevolver ? `
                        <button class="btn-icono-devolver" data-id="${d.detalle_id}" title="Devolver al inventario">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>
                        </button>` : ""}
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-devolver").forEach((btn) => {
            btn.addEventListener("click", () => {
                const detalle = detalles.find(
                    (d) => d.detalle_id === parseInt(btn.dataset.id, 10)
                );
                if (detalle) abrirModalDevolucion(detalle);
            });
        });

        document.getElementById("detalle-total-unidades").textContent = totalUnidades;
        document.getElementById("detalle-total-valor").textContent = formatoMoneda(totalValor);
    }

    function recargarDetalleAsignacion() {
        if (!asignacionEmpleadoActual) return;
        bridge.obtenerAsignacion(asignacionEmpleadoActual.id, (json) => {
            asignacionDetalleActual = JSON.parse(json);
            renderizarDetalleMercancia();
            renderizarEntregasMercancia();
        });
    }

    // ---------------------------------------------------- devolver al inventario
    let devolucionDetalleActual = null;

    function abrirModalDevolucion(detalle) {
        devolucionDetalleActual = detalle;
        document.getElementById("devolucion-producto").textContent = detalle.nombre;
        document.getElementById("devolucion-vendedor").textContent =
            asignacionEmpleadoActual ? asignacionEmpleadoActual.nombre : "El vendedor";
        document.getElementById("devolucion-en-mano").textContent = detalle.disponible;
        const campoCantidad = document.getElementById("devolucion-cantidad");
        campoCantidad.max = detalle.disponible;
        campoCantidad.value = "";
        document.getElementById("devolucion-motivo").value = "";
        document.getElementById("error-devolucion").style.display = "none";
        document.getElementById("overlay-devolucion").classList.add("abierto");
        campoCantidad.focus();
    }

    function cerrarModalDevolucion() {
        document.getElementById("overlay-devolucion").classList.remove("abierto");
        devolucionDetalleActual = null;
    }

    function mostrarErrorDevolucion(mensaje) {
        const el = document.getElementById("error-devolucion");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    document.getElementById("btn-cancelar-devolucion")
        .addEventListener("click", cerrarModalDevolucion);

    document.getElementById("btn-guardar-devolucion").addEventListener("click", () => {
        if (!devolucionDetalleActual) return;
        const cantidad = parseInt(document.getElementById("devolucion-cantidad").value, 10);
        if (!cantidad || cantidad <= 0) {
            mostrarErrorDevolucion("Escribe cuántas unidades devuelve.");
            return;
        }
        if (cantidad > devolucionDetalleActual.disponible) {
            mostrarErrorDevolucion(`Solo tiene ${devolucionDetalleActual.disponible} en la mano.`);
            return;
        }
        const motivo = document.getElementById("devolucion-motivo").value.trim();

        bridge.registrarDevolucionMercancia(
            devolucionDetalleActual.detalle_id,
            cantidad,
            motivo,
            (json) => {
                const resultado = JSON.parse(json);
                if (!resultado.ok) {
                    mostrarErrorDevolucion(resultado.error);
                    return;
                }
                cerrarModalDevolucion();
                recargarDetalleAsignacion();
                // El inventario acaba de subir: la pantalla de productos y la lista
                // desde la que se asigna mercancía tienen que reflejarlo sin
                // necesidad de reabrir la aplicación.
                cargarInventario();
                cargarInventarioAsignacion();
            }
        );
    });

    function renderizarEntregasMercancia() {
        const { entregas, valor_bruto: valorBruto, total_entregado: totalEntregado, saldo } = asignacionDetalleActual;

        document.getElementById("entrega-valor-bruto").textContent = formatoMoneda(valorBruto || 0);
        document.getElementById("entrega-total-entregado").textContent = formatoMoneda(totalEntregado || 0);
        document.getElementById("entrega-saldo").textContent = formatoMoneda(saldo || 0);

        const tbody = document.getElementById("tabla-entregas-body");
        const vacio = document.getElementById("vacio-entregas");
        tbody.innerHTML = "";

        const lista = entregas || [];
        if (lista.length === 0) {
            vacio.style.display = "block";
            return;
        }
        vacio.style.display = "none";

        lista.forEach((e) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `<td>${e.fecha}</td><td>${formatoMoneda(e.monto)}</td><td>${e.observaciones || "-"}</td>`;
            tbody.appendChild(tr);
        });
    }

    function mostrarErrorEntrega(mensaje) {
        const el = document.getElementById("mensaje-error-entrega");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorEntrega() {
        document.getElementById("mensaje-error-entrega").style.display = "none";
    }

    document.getElementById("btn-registrar-entrega").addEventListener("click", () => {
        ocultarErrorEntrega();
        const monto = parseFloat(document.getElementById("entrega-monto").value) || 0;
        if (monto <= 0) {
            mostrarErrorEntrega("Ingresa un monto válido.");
            return;
        }
        const observaciones = document.getElementById("entrega-observaciones").value.trim();

        bridge.registrarEntregaDinero(asignacionEmpleadoActual.id, monto, observaciones, (json) => {
            const resultado = JSON.parse(json);
            if (!resultado.ok) {
                mostrarErrorEntrega(resultado.error);
                return;
            }
            document.getElementById("entrega-monto").value = "";
            document.getElementById("entrega-observaciones").value = "";
            recargarDetalleAsignacion();
        });
    });

    function nombreArchivoAsignacion() {
        const base = asignacionEmpleadoActual ? asignacionEmpleadoActual.nombre : "vendedor";
        return `Mercancia_${base.trim().replace(/\s+/g, "_")}`;
    }

    function activarAreaImprimible(id) {
        document.querySelectorAll(".area-imprimible").forEach((el) => el.classList.remove("activa"));
        document.getElementById(id).classList.add("activa");
    }

    // La mercancía entregada se imprime con el mismo formato de la factura: para el
    // vendedor es una compra a crédito, así que el papel es el recibo de esa entrega.
    document.getElementById("btn-imprimir-asignacion").addEventListener("click", () => {
        if (!asignacionDetalleActual || !asignacionDetalleActual.asignacion_id) return;
        imprimirDocumento(porEntrega(asignacionDetalleActual.asignacion_id));
    });

    document.getElementById("btn-exportar-pdf-asignacion").addEventListener("click", () => {
        if (!asignacionDetalleActual || !asignacionDetalleActual.asignacion_id) return;
        exportarDocumentoPdf(porEntrega(asignacionDetalleActual.asignacion_id));
    });

    document.getElementById("btn-exportar-excel-asignacion").addEventListener("click", () => {
        ocultarErrorDetalleAsignacion();
        bridge.exportarAsignacionExcel(asignacionEmpleadoActual.id, nombreArchivoAsignacion(), (json) => {
            const resultado = JSON.parse(json);
            if (!resultado.ok && resultado.error !== "cancelado") {
                mostrarErrorDetalleAsignacion(resultado.error);
            }
        });
    });

    // ---------- Registrar venta ----------
    let ventaProductosDisponibles = [];
    let ventaBorrador = [];

    function mostrarErrorVenta(mensaje) {
        const el = document.getElementById("mensaje-error-venta");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorVenta() {
        document.getElementById("mensaje-error-venta").style.display = "none";
    }

    function cantidadEnVentaBorrador(productoId) {
        const item = ventaBorrador.find((i) => i.producto_id === productoId);
        return item ? item.cantidad : 0;
    }

    function renderizarProductosDisponiblesVenta(cantidadesPendientes) {
        const tbody = document.getElementById("tabla-venta-productos-body");

        // Conserva las cantidades escritas pero aún no agregadas, para no perderlas al re-renderizar.
        const pendientes = cantidadesPendientes || leerCantidadesPendientesVenta(tbody);

        tbody.innerHTML = "";

        ventaProductosDisponibles.forEach((p) => {
            const restante = p.disponible - cantidadEnVentaBorrador(p.producto_id);
            const sinStock = restante <= 0;
            const tr = document.createElement("tr");
            const valorPendiente = pendientes[p.producto_id];
            const valorInput = valorPendiente && valorPendiente <= restante ? valorPendiente : "";
            tr.innerHTML = `
                <td>${p.nombre}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td>${restante}</td>
                <td><input type="number" min="1" max="${restante}" class="input-cantidad-asignar" data-id="${p.producto_id}" placeholder="0" value="${valorInput}" ${sinStock ? "disabled" : ""} /></td>
                <td><button class="boton-secundario btn-agregar-venta" data-id="${p.producto_id}" ${sinStock ? "disabled" : ""}>Agregar</button></td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-agregar-venta").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                const producto = ventaProductosDisponibles.find((p) => p.producto_id === id);
                const input = tbody.querySelector(`.input-cantidad-asignar[data-id="${id}"]`);
                const cantidad = parseInt(input.value, 10) || 0;
                const restante = producto.disponible - cantidadEnVentaBorrador(id);
                ocultarErrorVenta();

                if (cantidad <= 0) {
                    mostrarErrorVenta("Ingresa una cantidad válida.");
                    return;
                }
                if (cantidad > restante) {
                    mostrarErrorVenta(`Solo quedan ${restante} unidades disponibles de ${producto.nombre}.`);
                    return;
                }

                const existente = ventaBorrador.find((i) => i.producto_id === id);
                if (existente) {
                    existente.cantidad += cantidad;
                } else {
                    ventaBorrador.push({
                        producto_id: id,
                        nombre: producto.nombre,
                        // El de la mercancia queda aparte para poder mostrar el "antes"
                        // y para volver a el si se borra el campo.
                        precio_original: producto.precio,
                        precio: producto.precio,
                        cantidad,
                    });
                }

                const pendientesActuales = leerCantidadesPendientesVenta(tbody);
                delete pendientesActuales[id];
                renderizarProductosDisponiblesVenta(pendientesActuales);
                renderizarVentaBorrador();
            });
        });
    }

    // Lee las cantidades escritas en los inputs de productos disponibles para venta que aún
    // no se han agregado a la venta (para no perderlas al re-renderizar).
    function leerCantidadesPendientesVenta(tbody) {
        const pendientes = {};
        tbody.querySelectorAll(".input-cantidad-asignar").forEach((input) => {
            const valor = parseInt(input.value, 10) || 0;
            if (valor > 0) pendientes[parseInt(input.dataset.id, 10)] = valor;
        });
        return pendientes;
    }

    function renderizarVentaBorrador() {
        const tbody = document.getElementById("tabla-venta-borrador-body");
        const vacio = document.getElementById("vacio-venta-borrador");
        tbody.innerHTML = "";

        let total = 0;
        ventaBorrador.forEach((item) => {
            total += item.cantidad * item.precio;
            const tr = document.createElement("tr");
            const cambiado = item.precio_original !== undefined && item.precio !== item.precio_original;
            tr.innerHTML = `
                <td>${item.nombre}</td>
                <td>${item.cantidad}</td>
                <td>
                    <div class="celda-precio-asignacion">
                        <input type="number" class="input-precio-venta" min="0" step="1"
                               value="${item.precio}" data-id="${item.producto_id}" />
                        ${cambiado ? `<span class="precio-cambiado" title="Precio de la mercancía">antes ${formatoMoneda(item.precio_original)}</span>` : ""}
                    </div>
                </td>
                <td>${formatoMoneda(item.cantidad * item.precio)}</td>
                <td>
                    <button class="btn-icono-eliminar icono-css icono-borrar" data-id="${item.producto_id}" title="Quitar"></button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        vacio.style.display = ventaBorrador.length === 0 ? "block" : "none";
        document.getElementById("venta-total-valor").textContent = formatoMoneda(total);
        ventaTotalActual = total;
        actualizarPendienteVenta();

        tbody.querySelectorAll(".input-precio-venta").forEach((input) => {
            input.addEventListener("change", () => {
                const id = parseInt(input.dataset.id, 10);
                const item = ventaBorrador.find((i) => i.producto_id === id);
                if (!item) return;
                const valor = parseFloat(input.value);
                item.precio =
                    Number.isFinite(valor) && valor >= 0 ? valor : item.precio_original;
                renderizarVentaBorrador();
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                ventaBorrador = ventaBorrador.filter((i) => i.producto_id !== id);
                renderizarProductosDisponiblesVenta();
                renderizarVentaBorrador();
            });
        });
    }

    let ventaTotalActual = 0;

    function actualizarPendienteVenta() {
        const efectivo = parseFloat(document.getElementById("venta-monto-efectivo").value) || 0;
        const electronico = parseFloat(document.getElementById("venta-monto-electronico").value) || 0;
        const pendiente = Math.max(0, ventaTotalActual - efectivo - electronico);
        const el = document.getElementById("venta-monto-pendiente");
        el.textContent = formatoMoneda(pendiente);
        el.classList.toggle("texto-pendiente-resaltado", pendiente > 0);
    }

    document.getElementById("venta-monto-efectivo").addEventListener("input", actualizarPendienteVenta);
    document.getElementById("venta-monto-electronico").addEventListener("input", actualizarPendienteVenta);

    // ---------- Sección Ventas: mercancía que está en la calle ----------

    function cargarMercanciasActivas() {
        bridge.obtenerMercanciasActivas((json) => renderizarMercanciasActivas(JSON.parse(json)));
    }

    function renderizarMercanciasActivas(mercancias) {
        const tbody = document.getElementById("tabla-mercancias-activas-body");
        const vacio = document.getElementById("vacio-mercancias-activas");
        tbody.innerHTML = "";
        vacio.style.display = mercancias.length === 0 ? "block" : "none";

        mercancias.forEach((m) => {
            const info = textoCuentaRegresiva(m.fecha_limite);
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${esc(m.vendedor)}</td>
                <td>${esc(m.telefono || "")}</td>
                <td>${m.recibo}</td>
                <td>${m.productos}</td>
                <td>${m.unidades}</td>
                <td>${formatoMoneda(m.valor)}</td>
                <td class="${info.clase === "vencido" ? "saldo-pendiente" : ""}">${
                    m.fecha_limite ? formatoFechaCorta(m.fecha_limite) : "—"
                }</td>
                <td>
                    <button class="boton-primario btn-vender-mercancia"
                            data-id="${m.empleado_id}" data-nombre="${esc(m.vendedor)}"
                            ${m.puede_vender ? "" : "disabled"}>
                        ${m.puede_vender ? "Registrar venta" : "Sin mercancía"}
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-vender-mercancia").forEach((btn) => {
            btn.addEventListener("click", () =>
                abrirModalVenta({
                    id: parseInt(btn.dataset.id, 10),
                    nombre: btn.dataset.nombre,
                })
            );
        });
    }

    function formatoFechaCorta(iso) {
        const [anio, mes, dia] = iso.split("-");
        return `${dia}/${mes}/${anio}`;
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

    const buscadorClienteVenta = crearBuscadorCliente("venta");
    const buscadorClienteDirecta = crearBuscadorCliente("directa");

    // Vendedor contra el que se está registrando la venta. Antes se leía siempre de
    // asignacionEmpleadoActual, lo que ataba el modal a haber entrado por Asignación.
    let ventaVendedor = null;

    function abrirModalVenta(vendedor) {
        ventaVendedor = vendedor || asignacionEmpleadoActual;
        if (!ventaVendedor) return;
        ventaBorrador = [];
        ocultarErrorVenta();
        document.getElementById("venta-monto-efectivo").value = "";
        document.getElementById("venta-monto-electronico").value = "";
        document.getElementById("titulo-modal-venta").textContent =
            `Registrar venta · ${ventaVendedor.nombre}`;

        const campoFecha = document.getElementById("venta-fecha");
        campoFecha.value = hoyISO();
        campoFecha.max = hoyISO();

        buscadorClienteVenta.resetear();
        bridge.listarClientes((json) => {
            buscadorClienteVenta.cargar(JSON.parse(json));
        });

        bridge.obtenerAsignacionesDelVendedor(ventaVendedor.id, (json) => {
            const ciclos = JSON.parse(json).filter((c) => !c.cerrada);
            const campo = document.getElementById("campo-venta-asignacion");
            const select = document.getElementById("venta-asignacion");
            select.innerHTML = ciclos
                .map((c) => `<option value="${c.id}">${esc(c.etiqueta)}${c.creada ? ` · ${c.creada}` : ""}</option>`)
                .join("");
            campo.style.display = ciclos.length > 1 ? "block" : "none";
            cargarDisponiblesVenta();
        });

        document.getElementById("overlay-venta").classList.add("abierto");
    }

    function hoyISO() {
        const d = new Date();
        // toISOString convierte a UTC y en Colombia adelanta el día toda la tarde.
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    }

    function asignacionVentaElegida() {
        const campo = document.getElementById("campo-venta-asignacion");
        if (campo.style.display === "none") return 0;
        return parseInt(document.getElementById("venta-asignacion").value, 10) || 0;
    }

    function cargarDisponiblesVenta() {
        bridge.obtenerProductosDisponiblesVenta(
            ventaVendedor.id,
            asignacionVentaElegida(),
            (json) => {
                ventaProductosDisponibles = JSON.parse(json);
                renderizarProductosDisponiblesVenta();
                renderizarVentaBorrador();
            }
        );
    }

    // Cambiar de mercancía cambia lo que hay para vender, así que el borrador que
    // venía armado con la otra ya no aplica.
    document.getElementById("venta-asignacion").addEventListener("change", () => {
        ventaBorrador = [];
        cargarDisponiblesVenta();
    });

    document.getElementById("btn-registrar-venta").addEventListener("click", () => abrirModalVenta());
    document.getElementById("btn-cancelar-venta").addEventListener("click", () => {
        document.getElementById("overlay-venta").classList.remove("abierto");
    });
    document.getElementById("overlay-venta").addEventListener("click", (e) => {
        if (e.target.id === "overlay-venta") document.getElementById("overlay-venta").classList.remove("abierto");
    });

    document.getElementById("btn-guardar-venta").addEventListener("click", () => {
        ocultarErrorVenta();
        const clienteId = buscadorClienteVenta.obtenerId();
        if (!clienteId) {
            mostrarErrorVenta("Selecciona un cliente.");
            return;
        }

        const tbodyProductosVenta = document.getElementById("tabla-venta-productos-body");
        if (Object.keys(leerCantidadesPendientesVenta(tbodyProductosVenta)).length > 0) {
            mostrarErrorVenta("Tienes un producto pendiente por agregar a la venta.");
            return;
        }

        if (ventaBorrador.length === 0) {
            mostrarErrorVenta("Agrega al menos un producto a la venta.");
            return;
        }
        const montoEfectivo = parseFloat(document.getElementById("venta-monto-efectivo").value) || 0;
        const montoElectronico = parseFloat(document.getElementById("venta-monto-electronico").value) || 0;
        const items = ventaBorrador.map((i) => ({
            producto_id: i.producto_id,
            cantidad: i.cantidad,
            precio_unitario: i.precio,
        }));

        const fecha = document.getElementById("venta-fecha").value;
        if (!fecha) {
            mostrarErrorVenta("Ponle fecha a la venta.");
            return;
        }
        if (fecha > hoyISO()) {
            mostrarErrorVenta("La venta no puede tener una fecha futura.");
            return;
        }

        bridge.crearVenta(
            ventaVendedor.id,
            clienteId,
            montoEfectivo,
            montoElectronico,
            JSON.stringify(items),
            asignacionVentaElegida(),
            fecha,
            (json) => {
                const resultado = JSON.parse(json);
                if (!resultado.ok) {
                    mostrarErrorVenta(resultado.error);
                    return;
                }
                document.getElementById("overlay-venta").classList.remove("abierto");
                // La mercancía del vendedor acaba de bajar: si la venta se registró
                // desde la sección Ventas, esa lista tiene que reflejarlo.
                cargarMercanciasActivas();
                mostrarModalFactura(resultado.venta_id, resultado.consecutivo);
            }
        );
    });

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
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(empresa.nombre)}</div>
                        <div class="factura-lema">${esc(empresa.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(empresa.ciudad)}<br />${esc(empresa.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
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
                        <label>${esc(datos.rotulo_vendedor)}</label>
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
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(empresa.nombre)}</div>
                        <div class="factura-lema">${esc(empresa.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(empresa.ciudad)}<br />${esc(empresa.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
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
                        <label>${esc(datos.rotulo_vendedor || "VENDEDOR / COROCITO:")}</label>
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

    // Hoja imprimible del ingreso de mercancia de un dia. Usa la misma cascara
    // visual de la factura (adornos, logo, membrete y tabla), pero sin numero de
    // recibo: el consecutivo pertenece al ciclo completo, no a un dia suelto.
    function hojaIngresoDia(datos, productos, indice, totalHojas) {
        const esUltima = indice === totalHojas - 1;
        const altoFila = (FACTURA_ALTO_TABLA_CM / LISTADO_FILAS_POR_HOJA).toFixed(3);
        const e = datos.empresa;

        let filas = "";
        for (let i = 0; i < LISTADO_FILAS_POR_HOJA; i += 1) {
            const p = productos[i];
            filas += p
                ? `<tr>
                       <td class="nombre">${esc(p.nombre)}</td>
                       <td>${p.cantidad}</td>
                       <td>${moneda(p.precio)}</td>
                       <td>${moneda(p.total)}</td>
                   </tr>`
                : `<tr><td class="nombre"></td><td></td><td></td><td></td></tr>`;
        }

        return `
        <div class="factura-hoja" style="--factura-alto-fila: ${altoFila}cm">
            <svg class="factura-adorno factura-adorno-sup" viewBox="0 0 470 200" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${e.telefonos.map(esc).join("<br />")}</div>
                        </div>
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(e.nit)}</span></div>
                    </div>

                    <div>
                        <div class="factura-caja-numero">
                            <div class="rotulo">INGRESO DE<br />MERCANCÍA</div>
                        </div>
                        <div class="factura-fecha">
                            <div class="rotulo">FECHA:</div>
                            <div class="factura-fecha-campos">
                                <span class="factura-campo">${esc(datos.fecha)}</span>
                            </div>
                        </div>
                    </div>
                </div>

                <hr class="factura-separador" />
                <hr class="factura-separador" />

                <div class="factura-cliente">
                    <div class="factura-fila">
                        <label>VENDEDOR:</label>
                        <span class="factura-campo ancho">${esc(datos.vendedor)}</span>
                        <label>DOCUMENTO:</label>
                        <span class="factura-campo corto">${esc(datos.documento)}</span>
                    </div>
                </div>

                <table class="factura-productos">
                    <colgroup>
                        <col style="width: 50%" /><col style="width: 14%" />
                        <col style="width: 18%" /><col style="width: 18%" />
                    </colgroup>
                    <thead>
                        <tr><th>PRODUCTO</th><th>CANTIDAD</th><th>PRECIO UNITARIO</th><th>SUBTOTAL</th></tr>
                    </thead>
                    <tbody>
                        ${filas}
                        <tr>
                            <td colspan="2" class="sin-borde"></td>
                            ${
                                esUltima
                                    ? `<td class="rotulo-total">TOTAL (${datos.total_unidades} unidades)</td>
                                       <td class="valor-total"><span class="simbolo">$</span>${moneda(datos.total_valor)}</td>`
                                    : `<td class="rotulo-total"></td><td class="valor-total"></td>`
                            }
                        </tr>
                    </tbody>
                </table>

                ${
                    esUltima && datos.devoluciones.length
                        ? `<div class="ingreso-devoluciones">
                               <div class="rotulo">DEVOLUCIONES DE ESTE MISMO DÍA</div>
                               ${datos.devoluciones
                                   .map(
                                       (d) =>
                                           `<div class="fila">${esc(d.nombre)} — ${d.cantidad} und. — $${moneda(d.total)}</div>`
                                   )
                                   .join("")}
                               <div class="fila total">Total devuelto: ${datos.devuelto_unidades} und. — $${moneda(datos.devuelto_valor)}</div>
                           </div>`
                        : ""
                }

                ${
                    esUltima
                        ? `<div class="factura-firma">
                               <div class="espacio"></div>
                               <div class="linea"></div>
                               <div class="rotulo">FIRMA DEL VENDEDOR</div>
                           </div>
                           <div class="factura-legal">
                               ${e.legal.map((t) => `<div>${esc(t)}</div>`).join("")}
                           </div>`
                        : `<div class="factura-paginacion">Continúa en la hoja siguiente</div>`
                }
                ${totalHojas > 1 ? `<div class="factura-paginacion">Página ${indice + 1} de ${totalHojas}</div>` : ""}
            </div>
        </div>`;
    }

    function prepararIngresoDia(datos) {
        const hojas = [];
        const total = Math.max(1, Math.ceil(datos.ingresos.length / LISTADO_FILAS_POR_HOJA));
        for (let i = 0; i < total; i += 1) {
            hojas.push(datos.ingresos.slice(i * LISTADO_FILAS_POR_HOJA, (i + 1) * LISTADO_FILAS_POR_HOJA));
        }
        document.getElementById("area-imprimible-ingreso").innerHTML = hojas
            .map((productos, i) => hojaIngresoDia(datos, productos, i, hojas.length))
            .join("");
        activarAreaImprimible("area-imprimible-ingreso");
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

            document.getElementById("config-varios-ciclos").checked = c.permitir_varios_ciclos_mes;
            document.getElementById("error-config-ciclos").style.display = "none";
            document.getElementById("ok-config-ciclos").style.display = "none";

            const anticipo = document.getElementById("config-dias-anticipo");
            anticipo.value = c.dias_anticipo_nuevo_ciclo;
            anticipo.min = c.anticipo_minimo;
            anticipo.max = c.anticipo_maximo;
            document.getElementById("error-config-anticipo").style.display = "none";
            document.getElementById("ok-config-anticipo").style.display = "none";

            // La confirmacion de borrado no se hereda entre visitas: si quedara
            // escrita, volver a Configuracion dejaria el boton ya armado.
            reiniciarConfirmacionBorrado();
        });
    }

    // Un interruptor no necesita boton de guardar: se aplica al momento. Si el
    // guardado fallara, se devuelve la palanca a donde estaba para que no quede
    // mostrando algo distinto de lo que hay en la base.
    document.getElementById("config-varios-ciclos").addEventListener("change", (e) => {
        const activo = e.target.checked;
        const error = document.getElementById("error-config-ciclos");
        const ok = document.getElementById("ok-config-ciclos");
        error.style.display = "none";
        ok.style.display = "none";

        bridge.guardarPermitirVariosCiclosMes(activo, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                e.target.checked = !activo;
                error.textContent = res.error || "No se pudo guardar el ajuste.";
                error.style.display = "block";
                return;
            }
            ok.textContent = res.permitir_varios_ciclos_mes
                ? "Listo: ahora puedes asignar mercancía otra vez en el mismo mes, aunque el vendedor ya haya cerrado ruta."
                : "Listo: cada vendedor vuelve a recibir mercancía una sola vez al mes.";
            ok.style.display = "block";
        });
    });

    document.getElementById("btn-guardar-anticipo").addEventListener("click", () => {
        const error = document.getElementById("error-config-anticipo");
        const ok = document.getElementById("ok-config-anticipo");
        error.style.display = "none";
        ok.style.display = "none";

        // parseInt a secas: aqui el 0 es un valor valido (desactiva la ventana),
        // asi que no sirve el truco de tratar el vacio y el cero por igual.
        const dias = parseInt(document.getElementById("config-dias-anticipo").value, 10);
        if (Number.isNaN(dias)) {
            error.textContent = "Escribe cuántos días de anticipo.";
            error.style.display = "block";
            return;
        }

        bridge.guardarDiasAnticipoCiclo(dias, (json) => {
            const res = JSON.parse(json);
            if (!res.ok) {
                error.textContent = res.error;
                error.style.display = "block";
                return;
            }
            ok.textContent = res.dias_anticipo_nuevo_ciclo
                ? `Listo: en los últimos ${res.dias_anticipo_nuevo_ciclo} días del mes, la mercancía que entregues a un vendedor que ya cerró contará para el mes siguiente.`
                : "Listo: la entrega anticipada queda desactivada. Habrá que esperar al día 1 del mes siguiente.";
            ok.style.display = "block";
        });
    });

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
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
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
                        <label>ZONA / UBICACIÓN:</label>
                        <span class="factura-campo">${esc(datos.zona)}</span>
                        <label>VENDEDOR ASIGNADO:</label>
                        <span class="factura-campo">${esc(datos.vendedor)}</span>
                    </div>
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
        const select = document.getElementById("listado-deudores-vendedor");
        const error = document.getElementById("error-listado-deudores");
        error.style.display = "none";

        bridge.obtenerListadoDeudores(parseInt(select.value, 10) || 0, (json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) {
                error.textContent = datos.error;
                error.style.display = "block";
                return;
            }
            if (!datos.filas.length) {
                error.textContent = `${datos.vendedor} no tiene clientes con deuda pendiente.`;
                error.style.display = "block";
                return;
            }
            prepararListado(datos);
            alListo(datos);
        });
    }

    function nombreArchivoListado(datos) {
        const quien = (datos.vendedor || "cartera").trim().replace(/\s+/g, "_");
        return `Listado_deudores_${datos.consecutivo}_${quien}`;
    }

    document.getElementById("btn-imprimir-listado-deudores").addEventListener("click", () => {
        conListado((datos) =>
            previsualizarAreaImprimible(
                "area-imprimible-deudores",
                "Listado de deudores",
                `N.º ${datos.consecutivo} · ${datos.vendedor}`,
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
    const porEntrega = (asignacionId) => (cb) => bridge.obtenerDatosEntrega(asignacionId, cb);
    const porEntregaLote = (entregaId) => (cb) => bridge.obtenerDatosEntregaLote(entregaId, cb);
    const porAbonoCliente = (abonoId) => (cb) => bridge.obtenerDatosAbonoCliente(abonoId, cb);
    const porAbonoVendedor = (abonoId) => (cb) => bridge.obtenerDatosAbonoVendedor(abonoId, cb);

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
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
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
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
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
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(e.nombre)}</div>
                        <div class="factura-lema">${esc(e.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(e.ciudad)}<br />${esc(e.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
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

    // ---------- Dashboard de un vendedor ----------
    // Se abre desde el ojo de la tabla y reemplaza la vista, en vez de asomarse
    // en un panel: lo que se viene a mirar aqui es como le fue en un ciclo, y eso
    // no cabe en una ventanita. La ficha corta va arriba porque nombre, zona y
    // telefono son lo que se consulta a diario; el resto queda a un boton.
    let dashVendedor = null;
    let dashCiclos = [];

    function mostrarVistaPersonas(vista) {
        document.getElementById("personas-vista-tabla").style.display =
            vista === "tabla" ? "block" : "none";
        document.getElementById("personas-vista-dashboard").style.display =
            vista === "dashboard" ? "block" : "none";
    }

    function abrirDashboardVendedor(vendedor) {
        dashVendedor = vendedor;
        document.getElementById("dash-vendedor-titulo").textContent = `Resumen · ${vendedor.nombre}`;
        document.getElementById("dash-vendedor-iniciales").textContent = inicialesDeNombre(vendedor.nombre);
        document.getElementById("dash-vendedor-nombre").textContent = vendedor.nombre;
        document.getElementById("dash-vendedor-documento").textContent = vendedor.identificacion || "—";
        document.getElementById("dash-vendedor-zona").textContent = vendedor.zona || "Sin zona";
        document.getElementById("dash-vendedor-telefono").textContent = vendedor.telefono || "—";
        mostrarVistaPersonas("dashboard");
        cargarCifrasDelMes(vendedor.id);

        bridge.obtenerEstadoCuentaVendedor(vendedor.id, (json) => {
            const datos = JSON.parse(json);
            dashCiclos = datos.ok ? datos.ciclos : [];

            const select = document.getElementById("dash-ciclo");
            const hay = dashCiclos.length > 0;
            document.getElementById("dash-contenido").style.display = hay ? "block" : "none";
            document.getElementById("dash-sin-ciclos").style.display = hay ? "none" : "block";
            select.disabled = !hay;
            if (!hay) {
                select.innerHTML = `<option value="">Sin ciclos</option>`;
                document.getElementById("dash-estado-ciclo").textContent = "";
                return;
            }

            // estado_cuenta ya los devuelve del mas reciente al mas viejo, que es
            // el orden en que se consultan.
            select.innerHTML = dashCiclos
                .map((c) => `<option value="${c.asignacion_id}">${esc(c.periodo)}</option>`)
                .join("");
            select.value = String(dashCiclos[0].asignacion_id);
            mostrarCicloVendedor(dashCiclos[0].asignacion_id);
        });
    }

    // Lo del mes no depende del ciclo elegido: son las mismas cifras del
    // dashboard del administrador, filtradas por este vendedor.
    function cargarCifrasDelMes(empleadoId) {
        bridge.obtenerResumenVendedor(empleadoId, (json) => {
            const r = JSON.parse(json);
            if (!r.ok) return;

            document.getElementById("dashv-ventas").textContent = formatoMoneda(r.ventas_mes.monto);
            document.getElementById("dashv-ventas-sub").textContent =
                `${r.ventas_mes.cantidad} venta${r.ventas_mes.cantidad === 1 ? "" : "s"}`;
            document.getElementById("dashv-recaudado").textContent = formatoMoneda(r.recaudado_mes);
            document.getElementById("dashv-abonado").textContent = formatoMoneda(r.abonado_mes);
            document.getElementById("dashv-deudas").textContent = formatoMoneda(r.deudas_pendientes.monto);
            document.getElementById("dashv-deudas-sub").textContent =
                `${r.deudas_pendientes.clientes} cliente${r.deudas_pendientes.clientes === 1 ? "" : "s"}`;

            pintarChispaBarras("chispa-dashv-ventas", r.chispa_mes);

            renderizarVentas7Dias(r.ventas_7d, { grafico: "dashv-grafico", vacio: "dashv-grafico-vacio" });
            renderizarMasVendidos(r.mas_vendidos, { lista: "dashv-mas-vendidos", vacio: "dashv-mas-vendidos-vacio" });

            const cuerpo = document.querySelector("#dashv-tabla-deudas tbody");
            const vacioDeudas = document.getElementById("dashv-deudas-vacio");
            document.getElementById("dashv-tabla-deudas").style.display =
                r.deudas_por_cobrar.length ? "table" : "none";
            vacioDeudas.style.display = r.deudas_por_cobrar.length ? "none" : "block";
            cuerpo.innerHTML = r.deudas_por_cobrar
                .map(
                    (d) => `<tr>
                        <td>${esc(d.cliente)}</td>
                        <td>${formatoMoneda(d.monto)}</td>
                        <td>${d.ultimo_abono}</td>
                        <td>${d.dias}</td>
                    </tr>`
                )
                .join("");
        });
    }

    function mostrarCicloVendedor(asignacionId) {
        const ciclo = dashCiclos.find((c) => c.asignacion_id === asignacionId);
        if (!ciclo) return;

        document.getElementById("dash-estado-ciclo").innerHTML =
            `<span class="etiqueta-estado ${ciclo.cerrada ? "cerrada" : "abierta"}">${
                ciclo.cerrada ? "cerrado" : "abierto"
            }</span> · salió el ${ciclo.creada || "—"}`;

        // Las cuentas del ciclo ya vienen con el estado de cuenta; el detalle fino
        // (productos, ventas, plata) se pide aparte para no traerlo todo siempre.
        const par = (id, valor) => {
            document.getElementById(id).textContent = formatoMoneda(valor);
        };
        par("dash-recibido", ciclo.recibido);
        par("dash-abonado", ciclo.abonado);
        par("dash-devuelto-valor", ciclo.devuelto);
        par("dash-saldo", ciclo.saldo);
        document.getElementById("dash-saldo").className = "stat-valor " + claseSaldo(ciclo.saldo);

        pintarFacturasDelCiclo(ciclo);

        bridge.obtenerDetalleMercancia(asignacionId, (json) => {
            const d = JSON.parse(json);
            if (!d.ok) return;
            const conSub = (id, valor, unidades) => {
                document.getElementById(id).textContent = formatoMoneda(valor);
                document.getElementById(`${id}-sub`).textContent = `${unidades} unidades`;
            };
            conSub("dash-entregada", d.valores.recibida, d.unidades.recibida);
            conSub("dash-vendida", d.valores.vendida, d.unidades.vendida);
            conSub("dash-devuelta", d.valores.volvio, d.unidades.volvio);
            conSub("dash-en-mano", d.valores.en_poder, d.unidades.en_poder);

            document.getElementById("dash-plata").textContent = d.ventas.length
                ? `Facturó ${formatoMoneda(d.plata.facturado)}, cobró de contado ${formatoMoneda(
                      d.plata.cobrado_de_contado
                  )}` +
                  (d.plata.abonado_despues > 0
                      ? `, le abonaron después ${formatoMoneda(d.plata.abonado_despues)}`
                      : "") +
                  `, y le quedan por cobrar ${formatoMoneda(d.plata.por_cobrar)}.`
                : "Todavía no se ha registrado ninguna venta de esta mercancía.";

            document.getElementById("dash-tabla-productos").innerHTML = d.productos.length
                ? d.productos
                      .map(
                          (x) => `<tr>
                            <td>${esc(x.nombre)}</td><td>${x.recibida}</td>
                            <td>${x.vendida || "—"}</td><td>${x.devuelta || "—"}</td>
                            <td>${x.sobrante ? `${x.sobrante}${x.sobrante_resuelto ? "" : " (sin resolver)"}` : "—"}</td>
                            <td>${x.en_poder}</td><td>${formatoMoneda(x.valor)}</td>
                          </tr>`
                      )
                      .join("")
                : `<tr><td colspan="7">Sin productos en este ciclo.</td></tr>`;

            document.getElementById("dash-tabla-ventas").innerHTML = d.ventas.length
                ? d.ventas
                      .map(
                          (v) => `<tr>
                            <td>${v.consecutivo}</td><td>${v.fecha}</td><td>${esc(v.cliente)}</td>
                            <td>${v.unidades}</td><td>${formatoMoneda(v.total)}</td>
                            <td>${formatoMoneda(v.cobrado)}</td>
                            <td class="${v.fiado > 0.5 ? "saldo-pendiente" : ""}">${
                              v.fiado ? formatoMoneda(v.fiado) : "—"
                          }</td>
                          </tr>`
                      )
                      .join("")
                : `<tr><td colspan="7">Sin ventas registradas.</td></tr>`;
        });
    }

    // Las facturas del ciclo se muestran igual que en el estado de cuenta, con su
    // ojo y su boton de abonar: es el mismo trabajo desde otra puerta.
    function pintarFacturasDelCiclo(ciclo) {
        const caja = document.getElementById("dash-facturas");
        const facturas = ciclo.facturas || [];
        caja.innerHTML = listaFacturasHTML(facturas, "Este ciclo no tiene facturas de entrega.");
        activarListaFacturas(caja, facturas, {
            ver: (f) =>
                abrirVisorDocumento(
                    f.numero_crudo ? porRecibo(f.numero_crudo) : porEntregaLote(f.entrega_id),
                    "Entrega a vendedor"
                ),
            abonar: (f) => abrirModalAbono(dashVendedor, ciclo.periodo, f),
        });
    }

    document.getElementById("dash-ciclo").addEventListener("change", (e) => {
        mostrarCicloVendedor(parseInt(e.target.value, 10));
    });

    document.getElementById("btn-volver-dashboard-vendedor").addEventListener("click", () => {
        mostrarVistaPersonas("tabla");
        dashVendedor = null;
    });

    // La ficha completa y el calendario siguen viviendo en el panel de siempre:
    // el dashboard es otra puerta, no un reemplazo de lo que ya funcionaba.
    document.getElementById("btn-dash-info").addEventListener("click", () => {
        if (dashVendedor) abrirPanelVendedor(dashVendedor);
    });

    document.getElementById("btn-dash-calendario").addEventListener("click", () => {
        if (!dashVendedor) return;
        abrirPanelVendedor(dashVendedor);
        abrirCalendarioPanelVendedor();
    });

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

    // El numero no se anuncia aqui porque todavia no existe: se asigna al emitir
    // el recibo, para no gastar consecutivos en entregas que nadie imprime.
    function mostrarModalEntrega(entregaId) {
        mostrarModalDocumento({
            pedir: porEntregaLote(entregaId),
            titulo: "Mercancía asignada",
            texto:
                "Puedes imprimir el recibo de esta entrega para que el vendedor lo firme. " +
                "Lleva solo lo que le entregaste ahora, no lo de las entregas anteriores.",
            rotuloImprimir: "Imprimir entrega",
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

    // ---------- Cierre de mercancía ----------
    let cierreEmpleados = [];
    let cierreResumenes = {};
    let cierreEmpleadoActual = null;
    let cierreDatosActuales = null;

    function mostrarVistaCierre(vista) {
        document.getElementById("cierre-vista-tarjetas").style.display = vista === "tarjetas" ? "block" : "none";
        document.getElementById("cierre-vista-formulario").style.display = vista === "formulario" ? "block" : "none";
    }

    function cargarTarjetasCierre() {
        mostrarVistaCierre("tarjetas");
        bridge.listarEmpleados((json) => {
            cierreEmpleados = JSON.parse(json).filter((e) => e.activo);
            cierreResumenes = {};

            if (cierreEmpleados.length === 0) {
                renderizarTarjetasCierre();
                return;
            }

            let pendientes = cierreEmpleados.length;
            cierreEmpleados.forEach((e) => {
                bridge.obtenerResumenCierre(e.id, (json2) => {
                    cierreResumenes[e.id] = JSON.parse(json2);
                    pendientes -= 1;
                    if (pendientes === 0) renderizarTarjetasCierre();
                });
            });
        });
    }

    function renderizarTarjetasCierre() {
        const filtro = document.getElementById("input-buscar-tarjeta-cierre").value.trim().toLowerCase();
        const empleados = filtro
            ? cierreEmpleados.filter((e) => e.nombre.toLowerCase().includes(filtro))
            : cierreEmpleados;

        const grid = document.getElementById("grid-tarjetas-cierre");
        const vacio = document.getElementById("vacio-tarjetas-cierre");
        grid.innerHTML = "";

        if (empleados.length === 0) {
            vacio.style.display = "block";
            return;
        }
        vacio.style.display = "none";

        empleados.forEach((e) => {
            const resumen = cierreResumenes[e.id] || { existe_asignacion: false };
            let etiquetaBoton = "Sin mercancía asignada";
            let deshabilitado = true;
            let infoExtra = `<div>Este vendedor no tiene mercancía asignada este periodo.</div>`;

            if (resumen.existe_asignacion) {
                deshabilitado = false;
                if (resumen.estado_asignacion === "cerrada") {
                    etiquetaBoton = "Ver cierre";
                    infoExtra = `<div class="valor-mercancia">Ruta cerrada · ${resumen.ventas.numero_ventas} venta(s)</div>`;
                } else {
                    etiquetaBoton = "Hacer cierre de mercancía";
                    infoExtra = `<div>${resumen.ventas.numero_ventas} venta(s) registradas</div>`;
                }
            }

            const tarjeta = document.createElement("div");
            tarjeta.className = "tarjeta-vendedor";
            tarjeta.innerHTML = `
                <div class="tarjeta-vendedor-header">
                    <div class="avatar-vendedor">${inicialesDeNombre(e.nombre)}</div>
                    <div>
                        <div class="nombre">${e.nombre}</div>
                        <div class="documento">${e.identificacion}</div>
                    </div>
                </div>
                <div class="tarjeta-vendedor-info">
                    <div>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>
                        ${e.municipio}, ${e.departamento}
                    </div>
                    ${infoExtra}
                </div>
                <button class="boton-primario boton-asignar-mercancia" data-id="${e.id}" ${deshabilitado ? "disabled" : ""}>${etiquetaBoton}</button>
            `;
            if (!deshabilitado) {
                tarjeta.querySelector("button").addEventListener("click", () => abrirCierreVendedor(e));
            }
            grid.appendChild(tarjeta);
        });
    }

    document.getElementById("input-buscar-tarjeta-cierre").addEventListener("input", alDejarDeEscribir(renderizarTarjetasCierre));
    document.getElementById("btn-volver-cierre").addEventListener("click", cargarTarjetasCierre);

    function mostrarErrorCierre(mensaje) {
        const el = document.getElementById("mensaje-error-cierre");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorCierre() {
        document.getElementById("mensaje-error-cierre").style.display = "none";
    }

    // El veredicto: una frase que dice si el vendedor queda a paz y salvo y, si no,
    // por que. Antes solo miraba el saldo de mercancia, asi que un vendedor que habia
    // pagado todo salia "no debe nada" aunque tuviera plata y mercancia sin responder.
    function actualizarVeredictoCierre() {
        if (!cierreDatosActuales) return;
        const c = cierreDatosActuales.cuenta;
        const caja = document.getElementById("cierre-veredicto");
        const titulo = document.getElementById("cierre-veredicto-titulo");
        const detalle = document.getElementById("cierre-veredicto-detalle");

        if (c.estado === "falta") {
            caja.className = "veredicto-cierre falta";
            titulo.textContent = `Faltan ${formatoMoneda(c.diferencia)}`;
            detalle.textContent =
                "Es plata que ya debería estar entregada: no está en mercancía que le " +
                "quede, ni en fiados sin cobrar. Explica en observaciones antes de cerrar.";
        } else if (c.estado === "sobra") {
            caja.className = "veredicto-cierre sobra";
            titulo.textContent = `Entregó ${formatoMoneda(Math.abs(c.diferencia))} de más`;
            detalle.textContent =
                "Entregó más plata de la que su mercancía justifica. Casi siempre son " +
                "ventas que no se alcanzaron a registrar.";
        } else {
            caja.className = "veredicto-cierre cuadra";
            titulo.textContent = "La cuenta cuadra";
            detalle.textContent =
                "Todo lo que se le cargó está explicado entre lo que entregó, lo que " +
                "todavía tiene y lo que le deben.";
        }
    }

    function renderizarCierre() {
        const datos = cierreDatosActuales;
        const cerrado = !!datos.cierre;
        const c = datos.cuenta;
        const p = datos.plata;
        const m = datos.mercancia;

        document.getElementById("cierre-hora").textContent = cerrado
            ? `Cerrado el ${datos.cierre.fecha_hora}`
            : "Sin cerrar";

        // ----- La cuenta -----
        document.getElementById("cierre-responde-por").textContent = formatoMoneda(c.responde_por);
        document.getElementById("cierre-entregado").textContent = formatoMoneda(c.entregado);
        document.getElementById("cierre-merc-poder").textContent = formatoMoneda(c.mercancia_en_poder);
        document.getElementById("cierre-fiado").textContent = formatoMoneda(c.fiado_pendiente);
        document.getElementById("cierre-respaldo").textContent = formatoMoneda(c.respaldo);

        const filaDif = document.getElementById("fila-diferencia-cierre");
        const rotuloDif = document.getElementById("cierre-diferencia-rotulo");
        // Se muestra en positivo con el rótulo diciendo de qué lado está: un
        // "-$289.500" al lado de la palabra "Diferencia" no dice nada por sí solo.
        document.getElementById("cierre-diferencia").textContent = formatoMoneda(Math.abs(c.diferencia));
        if (c.estado === "falta") {
            filaDif.className = "fila-total falta";
            rotuloDif.textContent = "Falta por explicar";
        } else if (c.estado === "sobra") {
            filaDif.className = "fila-total sobra";
            rotuloDif.textContent = "Entregó de más";
        } else {
            filaDif.className = "fila-total cuadra";
            rotuloDif.textContent = "Sin explicar";
        }

        // ----- Movimiento de plata -----
        document.getElementById("cierre-cobrado-ventas").textContent = formatoMoneda(p.cobrado_ventas);
        document.getElementById("cierre-cobrado-abonos").textContent = formatoMoneda(p.cobrado_abonos);
        document.getElementById("cierre-cobrado").textContent = formatoMoneda(p.cobrado);
        document.getElementById("cierre-plata-entregada").textContent = formatoMoneda(p.entregado);
        document.getElementById("cierre-plata-poder").textContent = formatoMoneda(Math.abs(p.en_poder));

        const filaPlata = document.getElementById("fila-plata-poder");
        const rotuloPlata = document.getElementById("cierre-plata-rotulo");
        const notaPlata = document.getElementById("cierre-plata-nota");
        if (p.en_poder > 1) {
            filaPlata.className = "fila-total falta";
            rotuloPlata.textContent = "Plata en su poder";
            notaPlata.textContent = "Cobró más de lo que ha entregado: esa plata la tiene él.";
        } else if (p.en_poder < -1) {
            filaPlata.className = "fila-total sobra";
            // Rótulo distinto al de "La cuenta" a propósito: las dos cifras suelen
            // coincidir, y con el mismo nombre parecerían el mismo dato repetido en
            // vez de dos revisiones independientes que llegan al mismo resultado.
            rotuloPlata.textContent = "Entregó más de lo que cobró";
            notaPlata.textContent =
                "Entregó plata que no sale de las ventas registradas. Faltan ventas por registrar.";
        } else {
            filaPlata.className = "fila-total cuadra";
            rotuloPlata.textContent = "Plata en su poder";
            notaPlata.textContent = "Entregó exactamente lo que cobró.";
        }

        // ----- Mercancía -----
        document.getElementById("cierre-merc-entregada").textContent = formatoMoneda(m.entregada_valor);
        document.getElementById("cierre-merc-vendida").textContent = formatoMoneda(m.vendida_valor);
        document.getElementById("cierre-merc-devuelta").textContent = formatoMoneda(m.devuelta_valor);
        document.getElementById("cierre-unidades-salio").textContent = `${m.entregada_unidades} unidades`;
        document.getElementById("cierre-unidades-vendio").textContent = `${m.vendida_unidades} unidades`;
        document.getElementById("cierre-unidades-quedo").textContent = `${m.devuelta_unidades} unidades`;

        // ----- Fiados -----
        const resumenDeuda = document.getElementById("cierre-deuda-resumen");
        resumenDeuda.textContent = datos.deudas.numero_clientes
            ? `${datos.deudas.numero_clientes} cliente(s) · ${formatoMoneda(datos.deudas.valor_total)}`
            : "";

        const tbodyDeudas = document.getElementById("tabla-cierre-deudas-body");
        const vacioDeudas = document.getElementById("vacio-cierre-deudas");
        tbodyDeudas.innerHTML = "";
        if (datos.deudas.clientes.length === 0) {
            vacioDeudas.style.display = "block";
        } else {
            vacioDeudas.style.display = "none";
            datos.deudas.clientes.forEach((cli) => {
                const tr = document.createElement("tr");
                tr.innerHTML = `<td>${esc(cli.cliente)}</td><td>${formatoMoneda(cli.valor)}</td>`;
                tbodyDeudas.appendChild(tr);
            });
        }

        const textareaObs = document.getElementById("cierre-observaciones");
        textareaObs.value = cerrado ? datos.cierre.observaciones : "";
        textareaObs.disabled = cerrado;

        document.getElementById("btn-guardar-cierre").style.display = cerrado ? "none" : "block";

        actualizarVeredictoCierre();
    }

    function abrirCierreVendedor(empleado) {
        cierreEmpleadoActual = empleado;
        ocultarErrorCierre();
        document.getElementById("cierre-nombre-vendedor").textContent = `Cierre de mercancía · ${empleado.nombre}`;
        mostrarVistaCierre("formulario");

        bridge.obtenerResumenCierre(empleado.id, (json) => {
            cierreDatosActuales = JSON.parse(json);
            renderizarCierre();
        });
    }

    document.getElementById("btn-guardar-cierre").addEventListener("click", () => {
        ocultarErrorCierre();
        const observaciones = document.getElementById("cierre-observaciones").value.trim();

        // Solo se exige explicación cuando falta plata. Entregar de más no se bloquea:
        // significa ventas sin registrar, y trancar el cierre no las registra.
        if (cierreDatosActuales.cuenta.estado === "falta" && !observaciones) {
            mostrarErrorCierre(
                `Faltan ${formatoMoneda(cierreDatosActuales.cuenta.diferencia)} sin explicar. ` +
                "Describe en observaciones por qué antes de cerrar el mes."
            );
            return;
        }

        const datos = { observaciones };

        bridge.guardarCierre(cierreEmpleadoActual.id, JSON.stringify(datos), (json) => {
            const resultado = JSON.parse(json);
            if (!resultado.ok) {
                mostrarErrorCierre(resultado.error);
                return;
            }
            bridge.obtenerResumenCierre(cierreEmpleadoActual.id, (json2) => {
                cierreDatosActuales = JSON.parse(json2);
                renderizarCierre();
            });
        });
    });

    function fechaLargaHoy() {
        return new Date().toLocaleDateString("es-CO", {
            day: "numeric",
            month: "long",
            year: "numeric",
        });
    }

    function nombreArchivoCierre() {
        const base = cierreEmpleadoActual ? cierreEmpleadoActual.nombre : "vendedor";
        return `Cierre_${base.trim().replace(/\s+/g, "_")}`;
    }

    // Iconos de cada seccion del cierre impreso, en su placa azul.
    const ICONOS_CIERRE = {
        mercancia: '<path d="M21 8 12 3 3 8l9 5 9-5Z"/><path d="M3 8v8l9 5 9-5V8"/>',
        ventas: '<path d="M3 3v18h18"/><rect x="7" y="12" width="3" height="6"/><rect x="12" y="8" width="3" height="10"/><rect x="17" y="4" width="3" height="14"/>',
        dinero: '<circle cx="12" cy="12" r="9"/><path d="M14.5 9.5a2.5 2.5 0 0 0-2.5-1.5c-1.4 0-2.5.7-2.5 2s1.1 2 2.5 2 2.5.7 2.5 2-1.1 2-2.5 2a2.5 2.5 0 0 1-2.5-1.5M12 6v12"/>',
        deudas: '<path d="M11 17 8.5 19.5a2.1 2.1 0 0 1-3-3L11 11l3 3 5-5"/><path d="M3 8l4-4 4 3 4-2 6 6"/>',
        observaciones: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="M18.5 2.5a2.1 2.1 0 0 1 3 3L13 14l-4 1 1-4Z"/>',
    };

    function seccionCierre(icono, titulo, filas) {
        return `
        <div class="cierre-seccion">
            <div class="cierre-seccion-titulo">
                <span class="cierre-placa">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONOS_CIERRE[icono]}</svg>
                </span>
                <h2>${esc(titulo)}</h2>
            </div>
            <table class="cierre-tabla">
                <thead><tr><th>DESCRIPCIÓN</th><th>VALOR / CANTIDAD</th></tr></thead>
                <tbody>${filas}</tbody>
            </table>
        </div>`;
    }

    const filaCierre = (rotulo, valor) =>
        `<tr><td>${esc(rotulo)}</td><td class="valor">${esc(String(valor))}</td></tr>`;

    function hojaCierre(datos, empresa) {
        const c = datos.cuenta;
        const m = datos.mercancia;
        const v = datos.ventas;
        const vendedor = cierreEmpleadoActual ? cierreEmpleadoActual.nombre : "";
        const observaciones = document.getElementById("cierre-observaciones").value.trim();
        // El veredicto completo, como en pantalla: el titulo dice cuanto y el
        // detalle por que. Solo con el detalle el papel no decia la cifra.
        const veredictoTitulo = document.getElementById("cierre-veredicto-titulo").textContent.trim();
        const veredictoDetalle = document.getElementById("cierre-veredicto-detalle").textContent.trim();
        const aviso = [veredictoTitulo && `${veredictoTitulo}.`, veredictoDetalle]
            .filter(Boolean)
            .join(" ");

        const mercancia =
            filaCierre("Mercancía entregada", formatoMoneda(m.entregada_valor)) +
            filaCierre("Cantidad entregada", m.entregada_unidades) +
            filaCierre("Mercancía vendida", formatoMoneda(m.vendida_valor)) +
            filaCierre("Mercancía devuelta", formatoMoneda(m.devuelta_valor)) +
            filaCierre("Cantidad devuelta", m.devuelta_unidades);

        const ventas =
            filaCierre("Ventas registradas", v.numero_ventas) +
            filaCierre("Total vendido", formatoMoneda(v.total_vendido)) +
            filaCierre("Total cobrado", formatoMoneda(v.total_cobrado)) +
            filaCierre("Total a crédito", formatoMoneda(v.total_credito)) +
            filaCierre("Clientes atendidos", v.clientes_atendidos);

        // Las mismas filas de "La cuenta" de la pantalla y en el mismo orden: el
        // papel que se archiva tiene que contar la historia igual que la pantalla.
        const dinero =
            filaCierre("Responde por", formatoMoneda(c.responde_por)) +
            filaCierre("Entregó en plata", formatoMoneda(c.entregado)) +
            filaCierre("Mercancía que todavía tiene", formatoMoneda(c.mercancia_en_poder)) +
            filaCierre("Fiado sin cobrar", formatoMoneda(c.fiado_pendiente)) +
            filaCierre("Respaldo", formatoMoneda(c.respaldo)) +
            filaCierre(
                c.estado === "sobra" ? "Entregó de más" : "Falta por explicar",
                formatoMoneda(Math.abs(c.diferencia))
            );

        const deudas =
            filaCierre("Clientes con deuda", datos.deudas.numero_clientes) +
            filaCierre("Valor total pendiente", formatoMoneda(datos.deudas.valor_total));

        return `
        <div class="factura-hoja cierre-hoja">
            <svg class="factura-adorno factura-adorno-sup" viewBox="0 0 470 200" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 0 H470 C296 16 138 58 68 136 C42 168 24 190 0 200 Z" fill="#1226a8" />
                <path d="M0 0 H286 C178 24 88 68 40 130 C24 154 12 172 0 182 Z" fill="#2f4fd0" opacity=".5" />
            </svg>
            <svg class="factura-adorno factura-adorno-inf" viewBox="0 0 1024 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M0 120 V54 C210 8 470 96 1024 30 V120 Z" fill="#2f4fd0" opacity=".5" />
                <path d="M0 120 V78 C240 34 500 116 1024 56 V120 Z" fill="#1226a8" />
            </svg>

            <div class="factura-contenido">
                <div class="factura-enc">
                    <div><img class="factura-logo" src="${window.FACTURA_LOGO_DATAURI}" alt="Stith" /></div>

                    <div class="factura-datos">
                        <div class="factura-nombre-empresa">${esc(empresa.nombre)}</div>
                        <div class="factura-lema">${esc(empresa.lema)}</div>
                        <div class="factura-contacto">
                            <svg width="9" height="12" viewBox="0 0 24 32" fill="#1226a8"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12zm0 16.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9z"/></svg>
                            <div>${esc(empresa.ciudad)}<br />${esc(empresa.direccion)}</div>
                        </div>
                        <div class="factura-contacto">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="#1226a8"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.5.6 3.8.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.6.6 3.8.1.3 0 .7-.2 1l-2.3 2z"/></svg>
                            <div>${empresa.telefonos.map(esc).join("<br />")}</div>
                        </div>
                        <div class="factura-nit">NIT: <span class="factura-campo">${esc(empresa.nit)}</span></div>
                    </div>

                    <div class="cierre-caja">
                        <div class="rotulo">CIERRE DE MERCANCÍA</div>
                        <div class="vendedor">${esc(vendedor)}</div>
                        <div class="dato">Fecha: ${esc(fechaLargaHoy())}</div>
                        <!-- El elemento ya trae la frase entera ("Cerrado el ..."
                             o "Sin cerrar"), asi que no se le antepone nada. -->
                        <div class="dato">${esc(document.getElementById("cierre-hora").textContent)}</div>
                    </div>
                </div>

                ${seccionCierre("mercancia", "RESUMEN DE MERCANCÍA", mercancia)}
                ${seccionCierre("ventas", "RESUMEN DE VENTAS", ventas)}
                ${seccionCierre("dinero", "DINERO ENTREGADO", dinero)}
                ${seccionCierre("deudas", "DEUDAS", deudas)}

                ${
                    aviso
                        ? `<div class="cierre-aviso">
                               <span class="cierre-aviso-icono">
                                   <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>
                               </span>
                               <div>${esc(aviso)}</div>
                           </div>`
                        : ""
                }

                <div class="cierre-seccion">
                    <div class="cierre-seccion-titulo">
                        <span class="cierre-placa">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONOS_CIERRE.observaciones}</svg>
                        </span>
                        <h2>OBSERVACIONES</h2>
                    </div>
                    <div class="cierre-observaciones">${esc(observaciones || "Sin observaciones.")}</div>
                </div>

                <div class="factura-firma">
                    <div class="espacio"></div>
                    <div class="linea"></div>
                    <div class="rotulo">FIRMA DEL CLIENTE</div>
                </div>

                <div class="factura-legal">
                    <div>Este cierre de mercancía se asimila en todos sus efectos legales a una declaración juramentada de las cifras aquí contenidas.</div>
                    <div>El vendedor declara haber entregado la mercancía en buen estado y recibido el dinero aquí consignado.</div>
                    <div>Conserve este documento, es la prueba de su gestión y puede ser requerido para cualquier reclamación o garantía.</div>
                    <div>${esc(empresa.legal[empresa.legal.length - 1])}</div>
                </div>
            </div>
        </div>`;
    }

    // El membrete se pide una vez y se guarda: son datos fijos de config.py.
    let empresaCache = null;

    function conEmpresa(alListo) {
        if (empresaCache) {
            alListo(empresaCache);
            return;
        }
        bridge.obtenerEmpresa((json) => {
            empresaCache = JSON.parse(json);
            alListo(empresaCache);
        });
    }

    function prepararAreaImprimibleCierre(alListo) {
        conEmpresa((empresa) => {
            document.getElementById("area-imprimible-cierre").innerHTML = hojaCierre(
                cierreDatosActuales,
                empresa
            );
            activarAreaImprimible("area-imprimible-cierre");
            alListo();
        });
    }

    document.getElementById("btn-imprimir-cierre").addEventListener("click", () => {
        prepararAreaImprimibleCierre(() =>
            previsualizarAreaImprimible(
                "area-imprimible-cierre",
                "Cierre de mercancía",
                cierreEmpleadoActual ? cierreEmpleadoActual.nombre : "",
                nombreArchivoCierre(),
                () => bridge.imprimirVista()
            )
        );
    });

    document.getElementById("btn-exportar-pdf-cierre").addEventListener("click", () => {
        prepararAreaImprimibleCierre(() => bridge.exportarVistaPdf(nombreArchivoCierre()));
    });

    // ---------- Calendario ----------
    let calendarioAnio = null;
    let calendarioMes = null; // 1-12
    let calendarioResumenMes = {};
    let calendarioDiaSeleccionado = null;

    const NOMBRES_MESES = [
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ];

    function cargarCalendario() {
        if (calendarioAnio === null) {
            const hoy = new Date();
            calendarioAnio = hoy.getFullYear();
            calendarioMes = hoy.getMonth() + 1;
        }
        cargarResumenMesCalendario();
    }

    function cargarResumenMesCalendario() {
        document.getElementById("calendario-mes-titulo").textContent = NOMBRES_MESES[calendarioMes - 1];
        document.getElementById("calendario-anio-titulo").textContent = calendarioAnio;
        bridge.obtenerResumenCalendario(calendarioAnio, calendarioMes, (json) => {
            calendarioResumenMes = JSON.parse(json);
            renderizarGridCalendario();
        });
    }

    function cerrarPanelCalendarioDia() {
        document.getElementById("overlay-panel-calendario-dia").classList.remove("abierto");
    }

    document.getElementById("btn-cerrar-panel-calendario-dia").addEventListener("click", cerrarPanelCalendarioDia);
    document.getElementById("overlay-panel-calendario-dia").addEventListener("click", (e) => {
        if (e.target.id === "overlay-panel-calendario-dia") cerrarPanelCalendarioDia();
    });

    let calendarioDiaVistaActual = "menu";
    const CALENDARIO_DIA_VISTA_ANTERIOR = { asignacion: "menu", cierre: "menu", abonos: "menu", lista: "asignacion" };

    function mostrarVistaCalendarioDia(vista) {
        calendarioDiaVistaActual = vista;
        document.getElementById("calendario-dia-vista-menu").style.display = vista === "menu" ? "block" : "none";
        document.getElementById("calendario-dia-vista-asignacion").style.display = vista === "asignacion" ? "block" : "none";
        document.getElementById("calendario-dia-vista-cierre").style.display = vista === "cierre" ? "block" : "none";
        document.getElementById("calendario-dia-vista-abonos").style.display = vista === "abonos" ? "block" : "none";
        document.getElementById("calendario-dia-vista-lista").style.display = vista === "lista" ? "block" : "none";

        const boton = document.getElementById("btn-accion-panel-calendario-dia");
        boton.style.display = vista === "menu" ? "none" : "flex";
    }

    document.getElementById("btn-accion-panel-calendario-dia").addEventListener("click", () => {
        mostrarVistaCalendarioDia(CALENDARIO_DIA_VISTA_ANTERIOR[calendarioDiaVistaActual] || "menu");
    });
    document.getElementById("btn-calendario-dia-asignacion").addEventListener("click", () => {
        mostrarVistaCalendarioDia("asignacion");
    });
    document.getElementById("btn-calendario-dia-cierre").addEventListener("click", () => {
        mostrarVistaCalendarioDia("cierre");
    });
    document.getElementById("btn-calendario-dia-abonos").addEventListener("click", () => {
        mostrarVistaCalendarioDia("abonos");
    });

    document.getElementById("btn-mes-anterior").addEventListener("click", () => {
        calendarioMes -= 1;
        if (calendarioMes < 1) {
            calendarioMes = 12;
            calendarioAnio -= 1;
        }
        calendarioDiaSeleccionado = null;
        cerrarPanelCalendarioDia();
        cargarResumenMesCalendario();
    });

    document.getElementById("btn-mes-siguiente").addEventListener("click", () => {
        calendarioMes += 1;
        if (calendarioMes > 12) {
            calendarioMes = 1;
            calendarioAnio += 1;
        }
        calendarioDiaSeleccionado = null;
        cerrarPanelCalendarioDia();
        cargarResumenMesCalendario();
    });

    function pintarGridCalendario(gridId, anio, mes, resumen, fechaSeleccionada, onClickDia) {
        const grid = document.getElementById(gridId);
        grid.innerHTML = "";

        const primerDiaMes = new Date(anio, mes - 1, 1);
        const inicioSemana = (primerDiaMes.getDay() + 6) % 7; // 0 = lunes
        const totalDias = new Date(anio, mes, 0).getDate();
        const hoyIso = new Date().toISOString().slice(0, 10);

        for (let i = 0; i < inicioSemana; i++) {
            const vacio = document.createElement("div");
            vacio.className = "calendario-dia fuera-de-mes";
            grid.appendChild(vacio);
        }

        for (let dia = 1; dia <= totalDias; dia++) {
            const fechaIso = `${anio}-${String(mes).padStart(2, "0")}-${String(dia).padStart(2, "0")}`;
            const actividad = resumen[fechaIso];

            const boton = document.createElement("button");
            boton.className = "calendario-dia";
            if (fechaIso === hoyIso) boton.classList.add("hoy");
            if (fechaIso === fechaSeleccionada) boton.classList.add("seleccionado");

            let puntosHtml = "";
            if (actividad) {
                puntosHtml = `<div class="calendario-dia-puntos">`;
                if (actividad.asignaciones > 0) puntosHtml += `<span class="punto punto-asignacion"></span>`;
                if (actividad.cierres > 0) puntosHtml += `<span class="punto punto-cierre"></span>`;
                if (actividad.abonos > 0) puntosHtml += `<span class="punto punto-abono"></span>`;
                puntosHtml += `</div>`;
            } else {
                boton.classList.add("sin-actividad");
            }

            boton.innerHTML = `<span>${dia}</span>${puntosHtml}`;
            if (actividad) {
                boton.addEventListener("click", () => onClickDia(fechaIso));
            }
            grid.appendChild(boton);
        }
    }

    function renderizarGridCalendario() {
        pintarGridCalendario(
            "calendario-grid",
            calendarioAnio,
            calendarioMes,
            calendarioResumenMes,
            calendarioDiaSeleccionado,
            seleccionarDiaCalendario
        );
    }

    function seleccionarDiaCalendario(fechaIso) {
        calendarioDiaSeleccionado = fechaIso;
        renderizarGridCalendario();

        const fecha = new Date(fechaIso + "T00:00:00");
        document.getElementById("calendario-dia-titulo").textContent = fecha.toLocaleDateString("es-CO", {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
        });

        bridge.obtenerDetalleDia(fechaIso, (json) => {
            renderizarDetalleDiaCalendario(JSON.parse(json));
        });
    }

    function renderizarDetalleDiaCalendario(datos) {
        document.getElementById("overlay-panel-calendario-dia").classList.add("abierto");
        mostrarVistaCalendarioDia("menu");

        document.getElementById("calendario-dinero-entregado").textContent = formatoMoneda(datos.dinero_entregado);
        document.getElementById("calendario-dinero-recibido").textContent = formatoMoneda(datos.dinero_recibido);
        document.getElementById("calendario-deuda-valor").textContent = formatoMoneda(datos.deuda.valor_total);
        document.getElementById("calendario-dinero-abonado").textContent = formatoMoneda(datos.dinero_abonado);

        llenarTabla(
            "tabla-calendario-asignaciones",
            "vacio-calendario-asignaciones",
            datos.asignaciones,
            (a) => `
                <td>${a.hora}</td><td>${a.empleado}</td><td>${a.productos}</td><td>${a.unidades}</td><td>${formatoMoneda(a.valor)}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver" data-empleado-id="${a.empleado_id}" data-empleado-nombre="${a.empleado}" title="Ver los productos de este ingreso">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>
                        </button>
                    </div>
                </td>
            `
        );
        document.querySelectorAll("#tabla-calendario-asignaciones .btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => {
                abrirListaAsignacionDia(
                    parseInt(btn.dataset.empleadoId, 10),
                    btn.dataset.empleadoNombre,
                    calendarioDiaSeleccionado
                );
            });
        });

        llenarTabla(
            "tabla-calendario-cierres",
            "vacio-calendario-cierres",
            datos.cierres,
            (c) => `<td>${c.hora}</td><td>${c.empleado}</td><td>${formatoMoneda(c.efectivo_entregado)}</td><td>${formatoMoneda(c.transferencias)}</td><td>${formatoMoneda(c.total_recibido)}</td>`
        );

        llenarTabla(
            "tabla-calendario-flotante",
            "vacio-calendario-flotante",
            datos.mercancia_flotante,
            (f) => `<td>${f.empleado}</td><td>${f.unidades}</td><td>${formatoMoneda(f.valor)}</td>`
        );

        // Los abonos del dia con la factura a la que fueron: el monto solo no
        // dice nada si no se sabe que papel esta pagando.
        llenarTabla(
            "tabla-calendario-abonos",
            "vacio-calendario-abonos",
            datos.abonos,
            (a) => `<td>${a.hora}</td><td>${esc(a.empleado)}</td><td>${esc(a.factura)}</td><td>${formatoMoneda(a.monto)}</td>`
        );
    }

    // Lo que entro y lo que volvio ese dia exactamente, cada movimiento por su
    // lado: el backend los devuelve sin sumar (ver ingreso_dia), asi que una
    // entrega y una devolucion del mismo producto el mismo dia no se cancelan.
    let ingresoDiaActual = null;

    function abrirListaAsignacionDia(empleadoId, empleadoNombre, fechaIso) {
        bridge.obtenerIngresoDia(empleadoId, fechaIso, (json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;
            pintarIngresoDia(datos);
        });
    }

    function filaIngresoDia(p) {
        return `<td>${p.nombre}</td><td>${p.cantidad}</td><td>${formatoMoneda(p.precio)}</td><td>${formatoMoneda(p.total)}</td>`;
    }

    function pintarIngresoDia(datos) {
        ingresoDiaActual = datos;

        document.getElementById("lista-asignacion-dia-vendedor").textContent = datos.vendedor;
        document.getElementById("lista-asignacion-dia-fecha").textContent = datos.fecha;
        document.getElementById("lista-asignacion-dia-total-unidades").textContent = datos.total_unidades;
        document.getElementById("lista-asignacion-dia-total-valor").textContent = formatoMoneda(datos.total_valor);

        const tbody = document.getElementById("tabla-lista-asignacion-dia-body");
        tbody.innerHTML = "";
        datos.ingresos.forEach((p) => {
            const tr = document.createElement("tr");
            tr.innerHTML = filaIngresoDia(p);
            tbody.appendChild(tr);
        });
        document.getElementById("vacio-lista-asignacion-dia").style.display = datos.ingresos.length ? "none" : "block";

        // El bloque de devoluciones solo aparece los dias en que hubo alguna.
        const hayDevoluciones = datos.devoluciones.length > 0;
        document.getElementById("bloque-devoluciones-dia").style.display = hayDevoluciones ? "block" : "none";
        if (hayDevoluciones) {
            const tbodyDev = document.getElementById("tabla-devoluciones-dia-body");
            tbodyDev.innerHTML = "";
            datos.devoluciones.forEach((p) => {
                const tr = document.createElement("tr");
                tr.innerHTML = filaIngresoDia(p);
                tbodyDev.appendChild(tr);
            });
            document.getElementById("devoluciones-dia-total-unidades").textContent = datos.devuelto_unidades;
            document.getElementById("devoluciones-dia-total-valor").textContent = formatoMoneda(datos.devuelto_valor);
        }

        mostrarVistaCalendarioDia("lista");
    }

    document.getElementById("btn-imprimir-ingreso-dia").addEventListener("click", () => {
        if (!ingresoDiaActual) return;
        prepararIngresoDia(ingresoDiaActual);
        previsualizarAreaImprimible(
            "area-imprimible-ingreso",
            "Ingreso del día",
            `${ingresoDiaActual.ingresos.length} entregas`,
            "Ingreso_del_dia"
        );
    });

    // ---------- Cartera ----------
    let carteraVendedores = [];
    let registroVentas = [];
    let abonoContexto = null;

    function cargarCartera() {
        cargarCarteraVendedores();
        cargarDeudores();
        cargarMercancias();
    }

    // El registro de recibos salió de Cartera a su propia sección: Cartera es lo que
    // deben, Facturas es el libro de los papeles que se emitieron.
    function cargarFacturas() {
        llenarFiltroVendedoresVentas();
        cargarRegistroVentas();
    }

    document.querySelectorAll("#pestanas-cartera .pestana").forEach((boton) => {
        boton.addEventListener("click", () => {
            const destino = boton.dataset.pestana;
            document
                .querySelectorAll("#pestanas-cartera .pestana")
                .forEach((b) => b.classList.toggle("activa", b === boton));
            document
                .querySelectorAll("#seccion-cartera .panel-pestana")
                .forEach((p) => p.classList.toggle("activo", p.id === `pestana-cartera-${destino}`));
        });
    });

    function claseSaldo(saldo) {
        return saldo > 0.5 ? "saldo-pendiente" : "saldo-cero";
    }

    // ----- Pestaña Mercancías: cómo le fue a cada remesa -----

    function cargarMercancias() {
        bridge.listarMercancias((json) => renderizarMercancias(JSON.parse(json)));
    }

    function renderizarMercancias(remesas) {
        const tbody = document.getElementById("tabla-mercancias-body");
        const vacio = document.getElementById("vacio-mercancias");
        tbody.innerHTML = "";
        vacio.style.display = remesas.length === 0 ? "block" : "none";

        remesas.forEach((m) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${m.recibo}</td>
                <td>${esc(m.vendedor)}</td>
                <td>${esc(m.periodo)}</td>
                <td>${m.creada}</td>
                <td>${m.unidades}</td>
                <td>${formatoMoneda(m.recibido)}</td>
                <td>${formatoMoneda(m.abonado)}</td>
                <td class="${claseSaldo(m.saldo)}">${formatoMoneda(m.saldo)}</td>
                <td>${m.cerrada ? "Cerrada" : "Abierta"}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver" data-id="${m.asignacion_id}" title="Ver cómo le fue">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => abrirDetalleMercancia(parseInt(btn.dataset.id, 10)));
        });
    }

    function abrirDetalleMercancia(asignacionId) {
        bridge.obtenerDetalleMercancia(asignacionId, (json) => {
            const d = JSON.parse(json);
            if (!d.ok) return;

            // Sin consecutivo la remesa nunca se imprimió: mostrar "N.º —" se lee
            // como si le faltara el dato, cuando simplemente no tiene número.
            document.getElementById("merc-titulo").textContent =
                d.recibo === "—"
                    ? `Mercancía de ${d.vendedor.nombre}`
                    : `Mercancía N.º ${d.recibo} · ${d.vendedor.nombre}`;
            document.getElementById("merc-subtitulo").textContent =
                `${d.periodo} · salió el ${d.creada}` +
                (d.fecha_limite ? ` · vence el ${d.fecha_limite}` : "") +
                ` · ${d.cerrada ? "cerrada" : "abierta"}`;

            const par = (id, valor, sub) => {
                document.getElementById(id).textContent = formatoMoneda(valor);
                if (sub !== undefined) {
                    document.getElementById(`${id}-sub`).textContent = `${sub} unidades`;
                }
            };
            par("merc-salio", d.valores.recibida, d.unidades.recibida);
            par("merc-vendida", d.valores.vendida, d.unidades.vendida);
            par("merc-devuelta", d.valores.volvio, d.unidades.volvio);
            par("merc-en-mano", d.valores.en_poder, d.unidades.en_poder);

            par("merc-recibido", d.cuentas.recibido);
            par("merc-abonado", d.cuentas.abonado);
            par("merc-devuelto-valor", d.cuentas.devuelto);
            par("merc-saldo", d.cuentas.saldo);

            document.getElementById("tabla-merc-productos-body").innerHTML = d.productos
                .map(
                    (p) => `<tr>
                        <td>${esc(p.nombre)}</td>
                        <td>${p.recibida}</td>
                        <td>${p.vendida || "—"}</td>
                        <td>${p.devuelta || "—"}</td>
                        <td>${p.sobrante ? `${p.sobrante}${p.sobrante_resuelto ? "" : " (sin resolver)"}` : "—"}</td>
                        <td>${p.en_poder}</td>
                        <td>${formatoMoneda(p.valor)}</td>
                    </tr>`
                )
                .join("");

            // El facturado es a precio de venta y lo de arriba va al precio al que
            // el vendedor recibió la mercancía: son dos varas distintas y por eso
            // no tienen que coincidir.
            document.getElementById("merc-plata").textContent = d.ventas.length
                ? `Facturó ${formatoMoneda(d.plata.facturado)}, cobró de contado ` +
                  `${formatoMoneda(d.plata.cobrado_de_contado)}` +
                  (d.plata.abonado_despues > 0
                      ? `, le abonaron después ${formatoMoneda(d.plata.abonado_despues)}`
                      : "") +
                  `, y le quedan por cobrar ${formatoMoneda(d.plata.por_cobrar)}.`
                : "Todavía no se ha registrado ninguna venta de esta mercancía.";

            document.getElementById("tabla-merc-ventas-body").innerHTML = d.ventas.length
                ? d.ventas
                      .map(
                          (v) => `<tr>
                            <td>${v.consecutivo}</td>
                            <td>${v.fecha}</td>
                            <td>${esc(v.cliente)}</td>
                            <td>${v.unidades}</td>
                            <td>${formatoMoneda(v.total)}</td>
                            <td>${formatoMoneda(v.cobrado)}</td>
                            <td class="${v.fiado > 0.5 ? "saldo-pendiente" : ""}">${
                              v.fiado ? formatoMoneda(v.fiado) : "—"
                          }</td>
                          </tr>`
                      )
                      .join("")
                : `<tr><td colspan="7">Sin ventas registradas.</td></tr>`;

            document.getElementById("overlay-detalle-mercancia").classList.add("abierto");
        });
    }

    document.getElementById("btn-cerrar-detalle-mercancia").addEventListener("click", () => {
        document.getElementById("overlay-detalle-mercancia").classList.remove("abierto");
    });

    // ----- Pestaña Vendedores -----

    function cargarCarteraVendedores() {
        bridge.obtenerCarteraVendedores((json) => {
            carteraVendedores = JSON.parse(json);
            renderizarCarteraVendedores();
        });
    }

    function renderizarCarteraVendedores() {
        // Un vendedor que nunca ha recibido mercancia no es cartera: solo ensucia la tabla.
        const conMovimiento = carteraVendedores.filter((v) => v.ciclos > 0);

        const totales = conMovimiento.reduce(
            (acc, v) => ({
                recibido: acc.recibido + v.recibido,
                abonado: acc.abonado + v.abonado,
                devuelto: acc.devuelto + v.devuelto,
                saldo: acc.saldo + v.saldo,
                fiado: acc.fiado + v.fiado_a_clientes,
            }),
            { recibido: 0, abonado: 0, devuelto: 0, saldo: 0, fiado: 0 }
        );

        document.getElementById("cartera-total-recibido").textContent = formatoMoneda(totales.recibido);
        document.getElementById("cartera-total-abonado").textContent = formatoMoneda(totales.abonado);
        document.getElementById("cartera-total-devuelto").textContent = formatoMoneda(totales.devuelto);
        document.getElementById("cartera-total-saldo").textContent = formatoMoneda(totales.saldo);
        document.getElementById("cartera-total-fiado").textContent = totales.fiado
            ? `${formatoMoneda(totales.fiado)} está fiado a clientes`
            : "";

        const tbody = document.getElementById("tabla-cartera-vendedores-body");
        const vacio = document.getElementById("vacio-cartera-vendedores");
        tbody.innerHTML = "";
        vacio.style.display = conMovimiento.length === 0 ? "block" : "none";

        conMovimiento.forEach((v) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${esc(v.nombre)}</td>
                <td>${esc(v.telefono || "")}</td>
                <td>${formatoMoneda(v.recibido)}</td>
                <td>${formatoMoneda(v.abonado)}</td>
                <td>${formatoMoneda(v.devuelto)}</td>
                <td class="${claseSaldo(v.saldo)}">${formatoMoneda(v.saldo)}</td>
                <td>${v.fiado_a_clientes ? formatoMoneda(v.fiado_a_clientes) : "—"}</td>
                <td class="${v.en_poder > 1 ? "saldo-pendiente" : ""}">${
                    v.en_poder ? formatoMoneda(v.en_poder) : "—"
                }</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver" data-id="${v.id}" title="Ver estado de cuenta">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>
                        </button>
                        <button class="btn-icono-dinero" data-id="${v.id}" title="Ver plata cobrada y entregada">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => abrirEstadoCuenta(parseInt(btn.dataset.id, 10)));
        });
        tbody.querySelectorAll(".btn-icono-dinero").forEach((btn) => {
            btn.addEventListener("click", () => abrirCuentaDinero(parseInt(btn.dataset.id, 10)));
        });
    }

    // ----- Plata cobrada que el vendedor todavía no ha entregado -----

    function abrirCuentaDinero(empleadoId) {
        bridge.obtenerCuentaDinero(empleadoId, (json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;

            document.getElementById("dinero-titulo").textContent =
                `Plata cobrada · ${datos.vendedor.nombre}`;
            document.getElementById("dinero-cobrado").textContent = formatoMoneda(datos.cobrado);
            document.getElementById("dinero-entregado").textContent = formatoMoneda(datos.entregado);
            document.getElementById("dinero-en-poder").textContent = formatoMoneda(datos.en_poder);
            document.getElementById("dinero-desglose").textContent =
                `${formatoMoneda(datos.cobrado_ventas)} en ventas · ` +
                `${formatoMoneda(datos.cobrado_abonos)} en abonos de fiados`;

            // Entregar más de lo cobrado no es un error del vendedor: normalmente
            // significa que hay ventas que no alcanzaron a registrarse.
            const aviso = document.getElementById("dinero-aviso");
            if (datos.en_poder < -1) {
                aviso.className = "aviso-vencimiento";
                aviso.textContent =
                    `Entregó ${formatoMoneda(-datos.en_poder)} más de lo que aparece cobrado. ` +
                    `Casi siempre son ventas que no se registraron.`;
                aviso.style.display = "block";
            } else if (datos.en_poder > 1) {
                aviso.className = "aviso-vencimiento vencido";
                aviso.textContent =
                    `Tiene ${formatoMoneda(datos.en_poder)} de la empresa sin entregar.`;
                aviso.style.display = "block";
            } else {
                aviso.style.display = "none";
            }

            const cobros = document.getElementById("tabla-dinero-cobros-body");
            cobros.innerHTML = datos.cobros.length
                ? datos.cobros
                      .map(
                          (c) => `<tr>
                            <td>${c.fecha}</td>
                            <td>${c.tipo === "venta" ? "Venta" : "Abono"}</td>
                            <td>${esc(c.detalle)}</td>
                            <td>${formatoMoneda(c.monto)}</td>
                          </tr>`
                      )
                      .join("")
                : `<tr><td colspan="4">Todavía no ha cobrado nada.</td></tr>`;

            const entregas = document.getElementById("tabla-dinero-entregas-body");
            entregas.innerHTML = datos.entregas.length
                ? datos.entregas
                      .map(
                          (e) => `<tr>
                            <td>${e.fecha}</td>
                            <td>${formatoMoneda(e.monto)}</td>
                            <td>${esc(e.observaciones || "—")}</td>
                          </tr>`
                      )
                      .join("")
                : `<tr><td colspan="3">Todavía no ha entregado nada.</td></tr>`;

            document.getElementById("overlay-cuenta-dinero").classList.add("abierto");
        });
    }

    document.getElementById("btn-cerrar-cuenta-dinero").addEventListener("click", () => {
        document.getElementById("overlay-cuenta-dinero").classList.remove("abierto");
    });

    // ----- Estado de cuenta -----

    function abrirEstadoCuenta(empleadoId) {
        bridge.obtenerEstadoCuentaVendedor(empleadoId, (json) => {
            const datos = JSON.parse(json);
            if (!datos.ok) return;

            document.getElementById("estado-cuenta-titulo").textContent =
                `Estado de cuenta · ${datos.vendedor.nombre}`;
            document.getElementById("estado-cuenta-recibido").textContent = formatoMoneda(datos.totales.recibido);
            document.getElementById("estado-cuenta-abonado").textContent = formatoMoneda(datos.totales.abonado);
            document.getElementById("estado-cuenta-devuelto").textContent = formatoMoneda(datos.totales.devuelto);
            document.getElementById("estado-cuenta-saldo").textContent = formatoMoneda(datos.totales.saldo);

            const contenedor = document.getElementById("estado-cuenta-ciclos");
            contenedor.innerHTML = datos.ciclos.length
                ? datos.ciclos.map((c) => bloqueCiclo(datos.vendedor, c)).join("")
                : `<div class="estado-vacio" style="padding:30px"><p>Este vendedor no tiene ciclos de mercancía.</p></div>`;

            contenedor.querySelectorAll(".btn-recibo-ciclo").forEach((btn) => {
                btn.addEventListener("click", () =>
                    imprimirDocumento(porEntrega(parseInt(btn.dataset.ciclo, 10)))
                );
            });

            // Cada ciclo trae su propia lista, asi que se recorren en paralelo
            // para saber a que factura pertenece cada boton.
            contenedor.querySelectorAll(".ciclo-cartera").forEach((bloque, i) => {
                const ciclo = datos.ciclos[i];
                if (!ciclo) return;
                activarListaFacturas(bloque, ciclo.facturas || [], {
                    ver: (f) =>
                        abrirVisorDocumento(
                            f.numero_crudo ? porRecibo(f.numero_crudo) : porEntregaLote(f.entrega_id),
                            "Entrega a vendedor"
                        ),
                    abonar: (f) => abrirModalAbono(datos.vendedor, ciclo.periodo, f),
                });
            });

            document.getElementById("overlay-estado-cuenta").classList.add("abierto");
        });
    }

    function bloqueCiclo(vendedor, c) {
        const productos = c.productos
            .map(
                (p) =>
                    `<div>· ${esc(p.nombre)} — ${p.cantidad} u × ${formatoMoneda(p.precio_unitario)}
                     = ${formatoMoneda(p.valor)}${p.sobrante ? ` <em>(sobraron ${p.sobrante})</em>` : ""}</div>`
            )
            .join("");

        const abonos = c.abonos
            .map(
                (a) =>
                    `<div class="abono">$ ${a.fecha} — ${formatoMoneda(a.monto)}
                     ${a.observaciones ? esc(a.observaciones) : ""}</div>`
            )
            .join("");

        // Se puede abonar a un ciclo cerrado: el vendedor puede seguir debiendo de meses viejos.
        // Ya no se abona "al ciclo": se abona a una de sus facturas, mas abajo.
        const botonAbonar = "";

        // El recibo acumulado del ciclo sigue disponible, pero ya no es la via
        // normal: cada entrega tiene su propia factura mas abajo.
        const botonRecibo = `<button class="boton-secundario btn-recibo-ciclo"
                data-ciclo="${c.asignacion_id}">Recibo del mes</button>`;

        return `
        <div class="ciclo-cartera">
            <div class="ciclo-cartera-encabezado">
                <div>
                    <span class="ciclo-cartera-titulo">${esc(c.periodo)}</span>
                    <span class="etiqueta-estado ${c.cerrada ? "cerrada" : "abierta"}">
                        ${c.cerrada ? "cerrado" : "abierto"}
                    </span>
                </div>
                <div class="acciones-ciclo">${botonRecibo}${botonAbonar}</div>
            </div>
            <div class="ciclo-cartera-cifras">
                <span>Mercancía entregada <strong>${formatoMoneda(c.recibido)}</strong></span>
                <span>Abonado <strong>${formatoMoneda(c.abonado)}</strong></span>
                <span>Mercancía devuelta <strong>${formatoMoneda(c.devuelto)}</strong></span>
                <span>Saldo <strong class="${claseSaldo(c.saldo)}">${formatoMoneda(c.saldo)}</strong></span>
            </div>
            <div class="titulo-facturas-ciclo">Facturas de este mes</div>
            ${listaFacturasHTML(c.facturas || [], "Este mes no tiene facturas de entrega.")}
            <div class="ciclo-cartera-lista">${productos}${abonos}</div>
        </div>`;
    }

    document.getElementById("btn-cerrar-estado-cuenta").addEventListener("click", () => {
        document.getElementById("overlay-estado-cuenta").classList.remove("abierto");
    });
    document.getElementById("overlay-estado-cuenta").addEventListener("click", (e) => {
        if (e.target.id === "overlay-estado-cuenta") e.target.classList.remove("abierto");
    });

    // ----- Abonos -----

    // La factura llega elegida desde la ficha: aqui solo se pone el monto. Antes
    // este modal era tambien el selector, y obligaba a elegir dos veces.
    function abrirModalAbono(vendedor, periodo, factura) {
        abonoContexto = { empleadoId: vendedor.id, factura };
        document.getElementById("abono-vendedor").textContent = vendedor.nombre;
        document.getElementById("abono-ciclo").textContent = periodo;
        document.getElementById("abono-factura-rotulo").textContent = factura.numero
            ? `factura N.º ${factura.numero}`
            : `entrega del ${factura.fecha}`;
        document.getElementById("abono-saldo").textContent = formatoMoneda(factura.pendiente);
        document.getElementById("abono-monto").value = "";
        document.getElementById("abono-observaciones").value = "";
        document.getElementById("error-abono").style.display = "none";
        document.getElementById("overlay-abono").classList.add("abierto");
    }

    function facturaAbonoElegida() {
        return abonoContexto ? abonoContexto.factura : null;
    }

    function cerrarModalAbono() {
        document.getElementById("overlay-abono").classList.remove("abierto");
        abonoContexto = null;
    }

    document.getElementById("btn-cancelar-abono").addEventListener("click", cerrarModalAbono);
    document.getElementById("overlay-abono").addEventListener("click", (e) => {
        if (e.target.id === "overlay-abono") cerrarModalAbono();
    });

    document.getElementById("btn-guardar-abono").addEventListener("click", () => {
        if (!abonoContexto) return;
        const monto = parseFloat(document.getElementById("abono-monto").value) || 0;
        const error = document.getElementById("error-abono");

        if (monto <= 0) {
            error.textContent = "El monto debe ser mayor a cero.";
            error.style.display = "block";
            return;
        }

        const factura = facturaAbonoElegida();
        if (!factura) {
            error.textContent = "Elige la factura a la que se abona.";
            error.style.display = "block";
            return;
        }

        bridge.registrarAbonoCartera(
            abonoContexto.empleadoId,
            factura.entrega_id,
            monto,
            document.getElementById("abono-observaciones").value,
            (json) => {
                const res = JSON.parse(json);
                if (!res.ok) {
                    error.textContent = res.error;
                    error.style.display = "block";
                    return;
                }
                const empleadoId = abonoContexto.empleadoId;
                cerrarModalAbono();
                cargarCarteraVendedores();
                abrirEstadoCuenta(empleadoId);
                if (res.abono_id) mostrarModalAbono(porAbonoVendedor(res.abono_id));
            }
        );
    });

    // ----- Pestaña Registro de ventas -----

    function llenarFiltroVendedoresVentas() {
        bridge.listarEmpleados((json) => {
            const select = document.getElementById("filtro-ventas-vendedor");
            const seleccionado = select.value;
            select.innerHTML = `<option value="">Todos</option>`;
            JSON.parse(json).forEach((e) => {
                const opcion = document.createElement("option");
                opcion.value = e.id;
                opcion.textContent = e.nombre;
                select.appendChild(opcion);
            });
            select.value = seleccionado;
        });
    }

    function filtrosVentas() {
        const filtros = {};
        const numero = document.getElementById("filtro-ventas-numero").value;
        const tipo = document.getElementById("filtro-ventas-tipo").value;
        const vendedor = document.getElementById("filtro-ventas-vendedor").value;
        const desde = document.getElementById("filtro-ventas-desde").value;
        const hasta = document.getElementById("filtro-ventas-hasta").value;

        const pago = document.getElementById("filtro-ventas-pago").value;

        if (numero) filtros.numero = parseInt(numero, 10);
        if (tipo) filtros.tipo = tipo;
        if (pago) filtros.tipo_pago = pago;
        if (vendedor) filtros.empleado_id = parseInt(vendedor, 10);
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
            const esEntrega = r.tipo === "entrega_vendedor";
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${r.numero}</td>
                <td><span class="etiqueta-estado ${esEntrega ? "abierta" : "cerrada"}">${r.tipo_etiqueta}</span></td>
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
        "filtro-ventas-vendedor",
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
        llenarVendedoresListado();
    }

    // El listado se imprime por vendedor: es el papel que se le entrega para salir a
    // cobrar. La empresa va aparte porque sus fiados no los responde ningún vendedor.
    function llenarVendedoresListado() {
        bridge.listarEmpleados((json) => {
            const activos = JSON.parse(json).filter((e) => e.activo);
            document.getElementById("listado-deudores-vendedor").innerHTML =
                activos.map((e) => `<option value="${e.id}">${esc(e.nombre)}</option>`).join("") +
                `<option value="0">Ventas directas de la empresa</option>`;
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
        asignacion: "Asignación",
        cierre: "Cierre de mercancía",
        venta: "Venta",
        devolucion_inventario: "Devolución a inventario",
        traslado_asignacion: "Traslado a nueva asignación",
        entrega_dinero: "Entrega de dinero",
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

    // ---------- Panel flotante de vendedor (info / calendario / dia) ----------
    let panelVendedorActual = null;
    let panelVendedorVista = "info";
    let panelVendedorAnio = null;
    let panelVendedorMes = null;
    let panelVendedorResumenMes = {};
    let panelVendedorDiaSeleccionado = null;

    const ICONO_CALENDARIO_PANEL = `<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>`;
    const ICONO_VOLVER_PANEL = `<polyline points="15 18 9 12 15 6"/>`;

    function abrirPanelVendedor(vendedor) {
        panelVendedorActual = vendedor;

        document.getElementById("panel-vendedor-iniciales").textContent = inicialesDeNombre(vendedor.nombre);
        document.getElementById("panel-vendedor-nombre").textContent = vendedor.nombre;
        document.getElementById("panel-vendedor-documento").textContent = vendedor.identificacion;
        document.getElementById("panel-vendedor-telefono").textContent = vendedor.telefono || "-";
        document.getElementById("panel-vendedor-correo").textContent = vendedor.correo;
        document.getElementById("panel-vendedor-sangre").textContent = vendedor.tipo_sangre || "-";
        document.getElementById("panel-vendedor-zona").textContent = vendedor.zona;
        document.getElementById("panel-vendedor-departamento").textContent = vendedor.departamento;
        document.getElementById("panel-vendedor-municipio").textContent = vendedor.municipio;
        document.getElementById("panel-vendedor-centro-poblado").textContent = vendedor.centro_poblado || "-";
        document.getElementById("panel-vendedor-corregimiento").textContent = vendedor.corregimiento || "-";
        document.getElementById("panel-vendedor-barrio").textContent = vendedor.barrio || "-";
        document.getElementById("panel-vendedor-direccion").textContent = vendedor.direccion;
        document.getElementById("panel-vendedor-referencia").textContent = vendedor.referencia || "-";

        mostrarVistaPanelVendedor("info");
        document.getElementById("overlay-panel-vendedor").classList.add("abierto");
    }

    function cerrarPanelVendedor() {
        document.getElementById("overlay-panel-vendedor").classList.remove("abierto");
    }

    document.getElementById("btn-cerrar-panel-vendedor").addEventListener("click", cerrarPanelVendedor);
    document.getElementById("overlay-panel-vendedor").addEventListener("click", (e) => {
        if (e.target.id === "overlay-panel-vendedor") cerrarPanelVendedor();
    });

    function mostrarVistaPanelVendedor(vista) {
        panelVendedorVista = vista;
        document.getElementById("panel-vendedor-vista-info").style.display = vista === "info" ? "block" : "none";
        document.getElementById("panel-vendedor-vista-calendario").style.display = vista === "calendario" ? "block" : "none";
        document.getElementById("panel-vendedor-vista-dia").style.display = vista === "dia" ? "block" : "none";

        const icono = document.getElementById("icono-accion-panel-vendedor");
        const botonAccion = document.getElementById("btn-accion-panel-vendedor");
        const textoAccion = document.getElementById("texto-accion-panel-vendedor");
        const titulo = document.getElementById("panel-vendedor-titulo");

        // A la informacion y al calendario se entra desde el dashboard del
        // vendedor, cada uno por su boton. Que el panel ademas alternara entre
        // los dos dejaba dos caminos al mismo sitio y confundia: se entraba por
        // «Calendario» y aparecia un boton para irse a la informacion.
        if (vista === "info") {
            botonAccion.style.display = "none";
            titulo.textContent = "Información del vendedor";
        } else if (vista === "calendario") {
            botonAccion.style.display = "none";
            titulo.textContent = "Movimientos de mercancía";
        } else {
            // El dia si vuelve al calendario: eso es navegar dentro del calendario,
            // no saltar a otra cosa.
            botonAccion.style.display = "";
            icono.innerHTML = ICONO_VOLVER_PANEL;
            botonAccion.title = "Volver al calendario";
            textoAccion.textContent = "Volver";
            titulo.textContent = "Detalle del día";
        }
    }

    document.getElementById("btn-accion-panel-vendedor").addEventListener("click", () => {
        if (panelVendedorVista !== "dia") return;
        // Dentro del dia se retrocede de a un paso: de la vista al menu del dia,
        // y del menu al calendario.
        if (panelDiaVista !== "menu") mostrarVistaDiaPanelVendedor("menu");
        else mostrarVistaPanelVendedor("calendario");
    });

    function abrirCalendarioPanelVendedor() {
        const hoy = new Date();
        panelVendedorAnio = hoy.getFullYear();
        panelVendedorMes = hoy.getMonth() + 1;
        panelVendedorDiaSeleccionado = null;
        mostrarVistaPanelVendedor("calendario");
        cargarResumenMesPanelVendedor();
    }

    function cargarResumenMesPanelVendedor() {
        document.getElementById("panel-calendario-mes-titulo").textContent = NOMBRES_MESES[panelVendedorMes - 1];
        document.getElementById("panel-calendario-anio-titulo").textContent = panelVendedorAnio;
        bridge.obtenerResumenCalendarioVendedor(panelVendedorActual.id, panelVendedorAnio, panelVendedorMes, (json) => {
            panelVendedorResumenMes = JSON.parse(json);
            renderizarGridPanelVendedor();
        });
    }

    function renderizarGridPanelVendedor() {
        pintarGridCalendario(
            "panel-calendario-grid",
            panelVendedorAnio,
            panelVendedorMes,
            panelVendedorResumenMes,
            panelVendedorDiaSeleccionado,
            seleccionarDiaPanelVendedor
        );
    }

    document.getElementById("btn-panel-mes-anterior").addEventListener("click", () => {
        panelVendedorMes -= 1;
        if (panelVendedorMes < 1) {
            panelVendedorMes = 12;
            panelVendedorAnio -= 1;
        }
        panelVendedorDiaSeleccionado = null;
        cargarResumenMesPanelVendedor();
    });

    document.getElementById("btn-panel-mes-siguiente").addEventListener("click", () => {
        panelVendedorMes += 1;
        if (panelVendedorMes > 12) {
            panelVendedorMes = 1;
            panelVendedorAnio += 1;
        }
        panelVendedorDiaSeleccionado = null;
        cargarResumenMesPanelVendedor();
    });

    // Igual que en el calendario general: una sola flecha arriba que retrocede
    // un paso. Antes habia ademas un «Volver» dentro de cada vista, y con dos
    // botones iguales en pantalla no se sabia cual llevaba a donde.
    let panelDiaVista = "menu";

    function mostrarVistaDiaPanelVendedor(vista) {
        panelDiaVista = vista;
        document.getElementById("panel-dia-vista-menu").style.display = vista === "menu" ? "block" : "none";
        document.getElementById("panel-dia-vista-asignacion").style.display = vista === "asignacion" ? "block" : "none";
        document.getElementById("panel-dia-vista-cierre").style.display = vista === "cierre" ? "block" : "none";
        document.getElementById("panel-dia-vista-abonos").style.display = vista === "abonos" ? "block" : "none";
    }

    document.getElementById("btn-panel-dia-asignacion").addEventListener("click", () => mostrarVistaDiaPanelVendedor("asignacion"));
    document.getElementById("btn-panel-dia-cierre").addEventListener("click", () => mostrarVistaDiaPanelVendedor("cierre"));
    document.getElementById("btn-panel-dia-abonos").addEventListener("click", () => mostrarVistaDiaPanelVendedor("abonos"));

    function seleccionarDiaPanelVendedor(fechaIso) {
        panelVendedorDiaSeleccionado = fechaIso;
        renderizarGridPanelVendedor();

        bridge.obtenerDetalleDiaVendedor(panelVendedorActual.id, fechaIso, (json) => {
            mostrarVistaPanelVendedor("dia");
            renderizarDetalleDiaPanelVendedor(fechaIso, JSON.parse(json));
        });
    }

    function renderizarDetalleDiaPanelVendedor(fechaIso, datos) {
        const fecha = new Date(fechaIso + "T00:00:00");
        document.getElementById("panel-dia-titulo").textContent = fecha.toLocaleDateString("es-CO", {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
        });

        mostrarVistaDiaPanelVendedor("menu");

        document.getElementById("panel-dia-dinero-entregado").textContent = formatoMoneda(datos.dinero_entregado);
        document.getElementById("panel-dia-dinero-recibido").textContent = formatoMoneda(datos.dinero_recibido);
        document.getElementById("panel-dia-deuda-valor").textContent = formatoMoneda(datos.deuda.valor_total);
        document.getElementById("panel-dia-dinero-abonado").textContent = formatoMoneda(datos.dinero_abonado);

        llenarTabla(
            "panel-dia-tabla-asignaciones",
            "vacio-panel-dia-asignaciones",
            datos.asignaciones,
            (a) => `<td>${a.hora}</td><td>${a.productos}</td><td>${a.unidades}</td><td>${formatoMoneda(a.valor)}</td>`
        );

        llenarTabla(
            "panel-dia-tabla-cierres",
            "vacio-panel-dia-cierres",
            datos.cierres,
            (c) => `<td>${c.hora}</td><td>${formatoMoneda(c.efectivo_entregado)}</td><td>${formatoMoneda(c.transferencias)}</td><td>${formatoMoneda(c.total_recibido)}</td>`
        );

        llenarTabla(
            "panel-dia-tabla-flotante",
            "vacio-panel-dia-flotante",
            datos.mercancia_flotante,
            (f) => `<td>${f.unidades}</td><td>${formatoMoneda(f.valor)}</td>`
        );

        // Aqui el vendedor ya se sabe, asi que la fila es la factura y el monto.
        llenarTabla(
            "panel-dia-tabla-abonos",
            "vacio-panel-dia-abonos",
            datos.abonos,
            (a) => `<td>${a.hora}</td><td>${esc(a.factura)}</td><td>${formatoMoneda(a.monto)}</td>`
        );
    }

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
