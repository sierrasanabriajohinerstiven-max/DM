(function () {
    "use strict";

    let bridge = null;

    const STOCK_MINIMO_ALERTA = 15;
    const ETIQUETAS_UNIDAD = { g: "g", kg: "kg", l: "L", gal: "gal" };

    const ETIQUETAS_TIPO_DOCUMENTO = { CC: "CC", CE: "CE", TI: "TI", PA: "Pasaporte", NIT: "NIT" };

    function formatoMoneda(valor) {
        const n = Math.round(Number(valor) || 0);
        return "$" + n.toLocaleString("es-CO");
    }

    function formatoFecha(fecha) {
        return fecha.toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });
    }

    // ---------- Fecha actual ----------
    document.getElementById("fecha-actual").textContent = formatoFecha(new Date());

    // ---------- Navegacion del sidebar ----------
    const SECCIONES_ACTIVAS = new Set(["dashboard", "inventario", "clientes", "ubicaciones", "vendedores", "asignacion", "cierre", "calendario"]);
    const TITULOS = {
        dashboard: { titulo: "¡Bienvenido!", subtitulo: "Resumen general de tu negocio" },
        inventario: { titulo: "Inventario", subtitulo: "Administra los productos de la distribuidora" },
        clientes: { titulo: "Clientes", subtitulo: "Administra tus clientes naturales y empresas" },
        ubicaciones: { titulo: "Ubicaciones", subtitulo: "Catálogo de ubicaciones para tus clientes" },
        vendedores: { titulo: "Vendedores", subtitulo: "Administra tu equipo de distribuidores" },
        asignacion: { titulo: "Asignación de mercancía", subtitulo: "Entrega productos del inventario a tus vendedores" },
        deudas: { titulo: "Deudas y pagos", subtitulo: "" },
        cierre: { titulo: "Cierre de Ruta", subtitulo: "Verifica el dinero y la mercancía que entrega cada vendedor" },
        calendario: { titulo: "Calendario", subtitulo: "Movimientos de mercancía, ventas y cierres" },
        backups: { titulo: "Copias de seguridad", subtitulo: "" },
    };

    const navItems = document.querySelectorAll(".nav-item");
    const tituloBienvenida = document.getElementById("titulo-bienvenida");
    const placeholderTitulo = document.getElementById("placeholder-titulo");

    function mostrarSeccion(nombre) {
        navItems.forEach((item) => item.classList.toggle("activo", item.dataset.seccion === nombre));

        const info = TITULOS[nombre] || { titulo: "Bluss", subtitulo: "" };

        document.querySelectorAll(".seccion").forEach((s) => s.classList.remove("activa"));

        if (SECCIONES_ACTIVAS.has(nombre)) {
            document.getElementById(`seccion-${nombre}`).classList.add("activa");
            if (nombre === "inventario") cargarInventario();
            if (nombre === "clientes") cargarClientes();
            if (nombre === "ubicaciones") cargarUbicaciones();
            if (nombre === "vendedores") cargarVendedores();
            if (nombre === "asignacion") cargarTarjetasVendedores();
            if (nombre === "cierre") cargarTarjetasCierre();
            if (nombre === "calendario") cargarCalendario();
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

    const contenedorNuevoCliente = document.getElementById("nuevo-cliente-contenedor");
    registrarMenuDesplegable(contenedorNuevoCliente, document.getElementById("btn-nuevo-cliente"));

    const contenedorFiltrosCliente = document.getElementById("filtros-cliente-contenedor");
    registrarMenuDesplegable(contenedorFiltrosCliente, document.getElementById("btn-filtros-cliente"));

    const contenedorFiltrosVendedor = document.getElementById("filtros-vendedor-contenedor");
    registrarMenuDesplegable(contenedorFiltrosVendedor, document.getElementById("btn-filtros-vendedor"));

    function cargarNotificaciones() {
        bridge.obtenerProductosBajoStock((json) => {
            const items = JSON.parse(json);
            const lista = document.getElementById("lista-notificaciones");
            const vacio = document.getElementById("notificaciones-vacio");
            const badge = document.getElementById("badge-notificaciones");

            lista.innerHTML = "";

            if (items.length === 0) {
                vacio.style.display = "block";
                badge.style.display = "none";
            } else {
                vacio.style.display = "none";
                badge.textContent = items.length;
                badge.style.display = "flex";
                items.forEach((p) => {
                    const li = document.createElement("li");
                    li.className = "item-notificacion";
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

    function cerrarSesion() {
        bridge.solicitarCerrarSesion();
    }
    document.getElementById("btn-logout-sidebar").addEventListener("click", cerrarSesion);

    // ---------- Carga del dashboard ----------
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
            ? productosInventario.filter((p) => p.nombre.toLowerCase().includes(filtro))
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
            const bajo = p.stock < STOCK_MINIMO_ALERTA;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${p.nombre}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td class="${bajo ? "badge-stock-bajo" : ""}">${p.stock}</td>
                <td>${p.cantidad_medida} ${ETIQUETAS_UNIDAD[p.unidad_medida] || p.unidad_medida}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-editar" data-id="${p.id}" title="Editar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>
                        </button>
                        <button class="btn-icono-eliminar" data-id="${p.id}" title="Eliminar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const producto = productosInventario.find((p) => p.id === parseInt(btn.dataset.id, 10));
                if (producto) abrirModal(producto);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarProducto(parseInt(btn.dataset.id, 10), () => {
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

    document.getElementById("input-buscar-producto").addEventListener("input", renderizarInventario);

    // ---------- Modal nuevo / editar producto ----------
    const overlay = document.getElementById("overlay-producto");
    let productoEditandoId = null;

    const abrirModal = (producto) => {
        productoEditandoId = producto ? producto.id : null;
        document.getElementById("titulo-modal-producto").textContent = producto ? "Editar producto" : "Nuevo producto";
        document.getElementById("label-stock-producto").textContent = producto ? "Stock" : "Stock inicial";
        document.getElementById("btn-guardar-producto").textContent = producto ? "Guardar cambios" : "Guardar";

        document.getElementById("input-nombre-producto").value = producto ? producto.nombre : "";
        document.getElementById("input-precio-producto").value = producto ? producto.precio : "";
        document.getElementById("input-stock-producto").value = producto ? producto.stock : "";
        document.getElementById("input-cantidad-producto").value = producto ? producto.cantidad_medida : "";
        document.getElementById("input-unidad-producto").value = producto ? producto.unidad_medida : "g";

        overlay.classList.add("abierto");
    };
    const cerrarModal = () => overlay.classList.remove("abierto");

    document.getElementById("btn-nuevo-producto").addEventListener("click", () => abrirModal(null));
    document.getElementById("btn-cancelar-producto").addEventListener("click", cerrarModal);
    overlay.addEventListener("click", (e) => { if (e.target === overlay) cerrarModal(); });

    document.getElementById("btn-guardar-producto").addEventListener("click", () => {
        const nombre = document.getElementById("input-nombre-producto").value.trim();
        const precio = parseFloat(document.getElementById("input-precio-producto").value) || 0;
        const stock = parseInt(document.getElementById("input-stock-producto").value, 10) || 0;
        const cantidad = parseFloat(document.getElementById("input-cantidad-producto").value) || 0;
        const unidad = document.getElementById("input-unidad-producto").value;

        if (!nombre) return;

        const alTerminar = () => {
            cerrarModal();
            cargarInventario();
            cargarNotificaciones();
        };

        if (productoEditandoId !== null) {
            bridge.editarProducto(productoEditandoId, nombre, precio, stock, cantidad, unidad, alTerminar);
        } else {
            bridge.crearProducto(nombre, precio, stock, cantidad, unidad, alTerminar);
        }
    });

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

    function refrescarSelectoresUbicacionCliente(prefix, departamentoActual, municipioActual) {
        const selectDepto = document.getElementById(`${prefix}-departamento`);
        const selectMuni = document.getElementById(`${prefix}-municipio`);
        const departamentos = departamentosUnicos();

        llenarSelect(selectDepto, departamentos, departamentoActual || departamentos[0] || "");
        llenarSelect(selectMuni, municipiosDe(selectDepto.value), municipioActual);

        document
            .getElementById(`${prefix}-sin-ubicaciones`)
            .classList.toggle("visible", ubicacionesData.length === 0);
    }

    ["natural", "empresa", "vendedor"].forEach((prefix) => {
        document.getElementById(`${prefix}-departamento`).addEventListener("change", (e) => {
            llenarSelect(document.getElementById(`${prefix}-municipio`), municipiosDe(e.target.value), null);
        });
    });

    function renderizarUbicaciones() {
        const filtro = document.getElementById("input-buscar-ubicacion").value.trim().toLowerCase();
        const ubicaciones = filtro
            ? ubicacionesData.filter((u) =>
                  [u.departamento, u.municipio, u.centro_poblado, u.corregimiento, u.barrio]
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
                <td>${u.departamento}</td>
                <td>${u.municipio}</td>
                <td>${u.centro_poblado || "-"}</td>
                <td>${u.corregimiento || "-"}</td>
                <td>${u.barrio || "-"}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-editar" data-id="${u.id}" title="Editar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>
                        </button>
                        <button class="btn-icono-eliminar" data-id="${u.id}" title="Eliminar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const ubicacion = ubicacionesData.find((u) => u.id === parseInt(btn.dataset.id, 10));
                if (ubicacion) abrirModalUbicacion(ubicacion);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarUbicacion(parseInt(btn.dataset.id, 10), () => cargarUbicaciones());
            });
        });
    }

    function cargarUbicaciones() {
        bridge.listarUbicaciones((json) => {
            ubicacionesData = JSON.parse(json);
            renderizarUbicaciones();
            poblarFiltroUbicacion("cliente");
            poblarFiltroUbicacion("vendedor");
        });
    }

    document.getElementById("input-buscar-ubicacion").addEventListener("input", renderizarUbicaciones);

    const overlayUbicacion = document.getElementById("overlay-ubicacion");

    function abrirModalUbicacion(ubicacion) {
        ubicacionEditandoId = ubicacion ? ubicacion.id : null;
        document.getElementById("titulo-modal-ubicacion").textContent = ubicacion ? "Editar ubicación" : "Nueva ubicación";
        document.getElementById("btn-guardar-ubicacion").textContent = ubicacion ? "Guardar cambios" : "Guardar";

        document.getElementById("ubicacion-departamento").value = ubicacion ? ubicacion.departamento : "";
        document.getElementById("ubicacion-municipio").value = ubicacion ? ubicacion.municipio : "";
        document.getElementById("ubicacion-centro-poblado").value = ubicacion ? ubicacion.centro_poblado || "" : "";
        document.getElementById("ubicacion-corregimiento").value = ubicacion ? ubicacion.corregimiento || "" : "";
        document.getElementById("ubicacion-barrio").value = ubicacion ? ubicacion.barrio || "" : "";

        overlayUbicacion.classList.add("abierto");
    }
    const cerrarModalUbicacion = () => overlayUbicacion.classList.remove("abierto");

    document.getElementById("btn-nueva-ubicacion").addEventListener("click", () => abrirModalUbicacion(null));
    document.getElementById("btn-cancelar-ubicacion").addEventListener("click", cerrarModalUbicacion);
    overlayUbicacion.addEventListener("click", (e) => { if (e.target === overlayUbicacion) cerrarModalUbicacion(); });

    document.getElementById("btn-guardar-ubicacion").addEventListener("click", () => {
        const departamento = document.getElementById("ubicacion-departamento").value.trim();
        const municipio = document.getElementById("ubicacion-municipio").value.trim();

        if (!departamento || !municipio) return;

        const datos = {
            departamento,
            municipio,
            centro_poblado: document.getElementById("ubicacion-centro-poblado").value.trim(),
            corregimiento: document.getElementById("ubicacion-corregimiento").value.trim(),
            barrio: document.getElementById("ubicacion-barrio").value.trim(),
        };

        const alTerminar = () => {
            cerrarModalUbicacion();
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

    function renderizarClientes() {
        const filtro = document.getElementById("input-buscar-cliente").value.trim().toLowerCase();
        const filtroUbicacion = leerFiltroUbicacion("cliente");
        const clientes = clientesData
            .filter((c) => !filtro || c.nombre.toLowerCase().includes(filtro) || c.identificacion.toLowerCase().includes(filtro))
            .filter((c) => coincideFiltroUbicacion(c, filtroUbicacion));

        const tbody = document.getElementById("tabla-clientes-body");
        const vacio = document.getElementById("vacio-clientes");
        const vacioBusqueda = document.getElementById("vacio-busqueda-clientes");
        tbody.innerHTML = "";

        if (clientesData.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (clientes.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        clientes.forEach((c) => {
            const etiquetaTipo = c.tipo === "empresa" ? "Empresa" : "Natural";
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${c.nombre}</td>
                <td><span class="badge-tipo-cliente ${c.tipo}">${etiquetaTipo}</span></td>
                <td>${ETIQUETAS_TIPO_DOCUMENTO[c.tipo_documento] || c.tipo_documento} ${c.identificacion}</td>
                <td>${c.telefono}</td>
                <td>${c.municipio}, ${c.departamento}</td>
                <td>${c.zona}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-editar" data-id="${c.id}" title="Editar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>
                        </button>
                        <button class="btn-icono-eliminar" data-id="${c.id}" title="Eliminar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const cliente = clientesData.find((c) => c.id === parseInt(btn.dataset.id, 10));
                if (!cliente) return;
                if (cliente.tipo === "empresa") abrirModalEmpresa(cliente);
                else abrirModalNatural(cliente);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarCliente(parseInt(btn.dataset.id, 10), () => cargarClientes());
            });
        });
    }

    function cargarClientes() {
        bridge.listarClientes((json) => {
            clientesData = JSON.parse(json);
            renderizarClientes();
        });
    }

    document.getElementById("input-buscar-cliente").addEventListener("input", renderizarClientes);

    document.getElementById("btn-nuevo-cliente-natural").addEventListener("click", () => {
        contenedorNuevoCliente.classList.remove("abierto");
        abrirModalNatural(null);
    });
    document.getElementById("btn-nuevo-cliente-empresa").addEventListener("click", () => {
        contenedorNuevoCliente.classList.remove("abierto");
        abrirModalEmpresa(null);
    });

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
        refrescarSelectoresUbicacionCliente("natural", cliente ? cliente.departamento : "", cliente ? cliente.municipio : "");
        document.getElementById("natural-centro-poblado").value = cliente ? cliente.centro_poblado || "" : "";
        document.getElementById("natural-corregimiento").value = cliente ? cliente.corregimiento || "" : "";
        document.getElementById("natural-barrio").value = cliente ? cliente.barrio || "" : "";
        document.getElementById("natural-zona").value = cliente ? cliente.zona : "";
        document.getElementById("natural-direccion").value = cliente ? cliente.direccion : "";
        document.getElementById("natural-referencia").value = cliente ? cliente.referencia || "" : "";

        overlayNatural.classList.add("abierto");
    }
    const cerrarModalNatural = () => overlayNatural.classList.remove("abierto");
    overlayNatural.addEventListener("click", (e) => { if (e.target === overlayNatural) cerrarModalNatural(); });

    document.getElementById("btn-guardar-cliente-natural").addEventListener("click", () => {
        const nombre = document.getElementById("natural-nombre").value.trim();
        const identificacion = document.getElementById("natural-identificacion").value.trim();
        if (!nombre || !identificacion) return;

        const datos = {
            tipo: "natural",
            nombre,
            tipo_documento: document.getElementById("natural-tipo-documento").value,
            identificacion,
            telefono: document.getElementById("natural-telefono").value.trim(),
            telefono_alterno: document.getElementById("natural-telefono-alterno").value.trim(),
            departamento: document.getElementById("natural-departamento").value,
            municipio: document.getElementById("natural-municipio").value,
            centro_poblado: document.getElementById("natural-centro-poblado").value.trim(),
            corregimiento: document.getElementById("natural-corregimiento").value.trim(),
            barrio: document.getElementById("natural-barrio").value.trim(),
            zona: document.getElementById("natural-zona").value.trim(),
            direccion: document.getElementById("natural-direccion").value.trim(),
            referencia: document.getElementById("natural-referencia").value.trim(),
        };

        const alTerminar = () => {
            cerrarModalNatural();
            cargarClientes();
        };

        if (clienteEditandoId !== null) {
            bridge.editarCliente(clienteEditandoId, JSON.stringify(datos), alTerminar);
        } else {
            bridge.crearCliente(JSON.stringify(datos), alTerminar);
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
        refrescarSelectoresUbicacionCliente("empresa", cliente ? cliente.departamento : "", cliente ? cliente.municipio : "");
        document.getElementById("empresa-centro-poblado").value = cliente ? cliente.centro_poblado || "" : "";
        document.getElementById("empresa-corregimiento").value = cliente ? cliente.corregimiento || "" : "";
        document.getElementById("empresa-barrio").value = cliente ? cliente.barrio || "" : "";
        document.getElementById("empresa-zona").value = cliente ? cliente.zona : "";
        document.getElementById("empresa-direccion").value = cliente ? cliente.direccion : "";
        document.getElementById("empresa-referencia").value = cliente ? cliente.referencia || "" : "";

        overlayEmpresa.classList.add("abierto");
    }
    const cerrarModalEmpresa = () => overlayEmpresa.classList.remove("abierto");
    overlayEmpresa.addEventListener("click", (e) => { if (e.target === overlayEmpresa) cerrarModalEmpresa(); });

    document.getElementById("btn-guardar-cliente-empresa").addEventListener("click", () => {
        const nombre = document.getElementById("empresa-nombre").value.trim();
        const nit = document.getElementById("empresa-nit").value.trim();
        if (!nombre || !nit) return;

        const datos = {
            tipo: "empresa",
            nombre,
            tipo_documento: "NIT",
            identificacion: nit,
            telefono: document.getElementById("empresa-telefono").value.trim(),
            telefono_alterno: "",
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

        if (clienteEditandoId !== null) {
            bridge.editarCliente(clienteEditandoId, JSON.stringify(datos), alTerminar);
        } else {
            bridge.crearCliente(JSON.stringify(datos), alTerminar);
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

    function renderizarVendedores() {
        const filtro = document.getElementById("input-buscar-vendedor").value.trim().toLowerCase();
        const filtroUbicacion = leerFiltroUbicacion("vendedor");
        const vendedores = vendedoresData
            .filter((v) => !filtro || v.nombre.toLowerCase().includes(filtro) || v.identificacion.toLowerCase().includes(filtro))
            .filter((v) => coincideFiltroUbicacion(v, filtroUbicacion));

        const tbody = document.getElementById("tabla-vendedores-body");
        const vacio = document.getElementById("vacio-vendedores-tabla");
        const vacioBusqueda = document.getElementById("vacio-busqueda-vendedores");
        tbody.innerHTML = "";

        if (vendedoresData.length === 0) {
            vacio.style.display = "block";
            vacioBusqueda.style.display = "none";
            return;
        }
        vacio.style.display = "none";

        if (vendedores.length === 0) {
            vacioBusqueda.style.display = "block";
            return;
        }
        vacioBusqueda.style.display = "none";

        vendedores.forEach((v) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${v.nombre}</td>
                <td>${v.identificacion}</td>
                <td>${v.telefono || "-"}</td>
                <td>${v.correo}</td>
                <td>${v.tipo_sangre || "-"}</td>
                <td>${v.municipio}, ${v.departamento}</td>
                <td>${v.zona}</td>
                <td>
                    <div class="acciones-fila-tabla">
                        <button class="btn-icono-ver" data-id="${v.id}" title="Ver información">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>
                        </button>
                        <button class="btn-icono-editar" data-id="${v.id}" title="Editar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>
                        </button>
                        <button class="btn-icono-eliminar" data-id="${v.id}" title="Eliminar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-icono-ver").forEach((btn) => {
            btn.addEventListener("click", () => {
                const vendedor = vendedoresData.find((v) => v.id === parseInt(btn.dataset.id, 10));
                if (vendedor) abrirPanelVendedor(vendedor);
            });
        });

        tbody.querySelectorAll(".btn-icono-editar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const vendedor = vendedoresData.find((v) => v.id === parseInt(btn.dataset.id, 10));
                if (vendedor) abrirModalVendedor(vendedor);
            });
        });

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                bridge.eliminarEmpleado(parseInt(btn.dataset.id, 10), () => cargarVendedores());
            });
        });
    }

    function cargarVendedores() {
        bridge.listarEmpleados((json) => {
            vendedoresData = JSON.parse(json);
            renderizarVendedores();
        });
    }

    document.getElementById("input-buscar-vendedor").addEventListener("input", renderizarVendedores);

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
        refrescarSelectoresUbicacionCliente("vendedor", vendedor ? vendedor.departamento : "", vendedor ? vendedor.municipio : "");
        document.getElementById("vendedor-centro-poblado").value = vendedor ? vendedor.centro_poblado || "" : "";
        document.getElementById("vendedor-corregimiento").value = vendedor ? vendedor.corregimiento || "" : "";
        document.getElementById("vendedor-barrio").value = vendedor ? vendedor.barrio || "" : "";
        document.getElementById("vendedor-zona").value = vendedor ? vendedor.zona : "";
        document.getElementById("vendedor-direccion").value = vendedor ? vendedor.direccion : "";
        document.getElementById("vendedor-referencia").value = vendedor ? vendedor.referencia || "" : "";

        overlayVendedor.classList.add("abierto");
    }
    const cerrarModalVendedor = () => overlayVendedor.classList.remove("abierto");

    document.getElementById("btn-nuevo-vendedor").addEventListener("click", () => abrirModalVendedor(null));
    document.getElementById("btn-cancelar-vendedor").addEventListener("click", cerrarModalVendedor);
    overlayVendedor.addEventListener("click", (e) => { if (e.target === overlayVendedor) cerrarModalVendedor(); });

    document.getElementById("btn-guardar-vendedor").addEventListener("click", () => {
        const nombre = document.getElementById("vendedor-nombre").value.trim();
        const identificacion = document.getElementById("vendedor-identificacion").value.trim();
        const correo = document.getElementById("vendedor-correo").value.trim();

        if (!nombre || !identificacion || !correo) return;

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

        const alTerminar = () => {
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
        const corSelect = document.getElementById(`filtro-${prefix}-corregimiento`);

        const deptoActual = deptoSelect.value;
        const muniActual = muniSelect.value;
        const corActual = corSelect.value;

        const departamentos = departamentosUnicos();
        const baseMunicipios = deptoActual ? ubicacionesData.filter((u) => u.departamento === deptoActual) : ubicacionesData;
        const municipios = opcionesOrdenadas(baseMunicipios.map((u) => u.municipio));
        const baseCorregimientos = muniActual ? baseMunicipios.filter((u) => u.municipio === muniActual) : baseMunicipios;
        const corregimientos = opcionesOrdenadas(baseCorregimientos.map((u) => u.corregimiento).filter(Boolean));

        const construirOpciones = (lista) =>
            `<option value="">Todos</option>` + lista.map((v) => `<option value="${v}">${v}</option>`).join("");

        deptoSelect.innerHTML = construirOpciones(departamentos);
        muniSelect.innerHTML = construirOpciones(municipios);
        corSelect.innerHTML = construirOpciones(corregimientos);

        deptoSelect.value = departamentos.includes(deptoActual) ? deptoActual : "";
        muniSelect.value = municipios.includes(muniActual) ? muniActual : "";
        corSelect.value = corregimientos.includes(corActual) ? corActual : "";
    }

    function leerFiltroUbicacion(prefix) {
        return {
            departamento: document.getElementById(`filtro-${prefix}-departamento`).value,
            municipio: document.getElementById(`filtro-${prefix}-municipio`).value,
            corregimiento: document.getElementById(`filtro-${prefix}-corregimiento`).value,
        };
    }

    function coincideFiltroUbicacion(item, filtro) {
        if (filtro.departamento && item.departamento !== filtro.departamento) return false;
        if (filtro.municipio && item.municipio !== filtro.municipio) return false;
        if (filtro.corregimiento && item.corregimiento !== filtro.corregimiento) return false;
        return true;
    }

    [
        { prefix: "cliente", renderizar: () => renderizarClientes() },
        { prefix: "vendedor", renderizar: () => renderizarVendedores() },
    ].forEach(({ prefix, renderizar }) => {
        ["departamento", "municipio", "corregimiento"].forEach((campo) => {
            document.getElementById(`filtro-${prefix}-${campo}`).addEventListener("change", () => {
                poblarFiltroUbicacion(prefix);
                renderizar();
            });
        });

        document.getElementById(`btn-limpiar-filtros-${prefix}`).addEventListener("click", () => {
            document.getElementById(`filtro-${prefix}-departamento`).value = "";
            document.getElementById(`filtro-${prefix}-municipio`).value = "";
            document.getElementById(`filtro-${prefix}-corregimiento`).value = "";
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
                <button class="boton-primario boton-asignar-mercancia" data-id="${e.id}">
                    ${tieneAsignacion ? "Detalles de mercancía" : "Asignar mercancía"}
                </button>
            `;
            tarjeta.querySelector(".boton-asignar-mercancia").addEventListener("click", () => {
                if (tieneAsignacion) abrirDetalleAsignacion(e);
                else abrirTrabajoAsignacion(e);
            });
            grid.appendChild(tarjeta);
        });
    }

    document.getElementById("input-buscar-tarjeta-vendedor").addEventListener("input", renderizarTarjetasVendedores);
    document.getElementById("btn-volver-asignacion").addEventListener("click", cargarTarjetasVendedores);
    document.getElementById("btn-volver-detalle-asignacion").addEventListener("click", cargarTarjetasVendedores);

    // ----- Vista de trabajo: construir la lista -----
    function abrirTrabajoAsignacion(empleado) {
        asignacionEmpleadoActual = empleado;
        asignacionBorrador = [];
        document.getElementById("asignacion-nombre-vendedor").textContent = `Asignar mercancía · ${empleado.nombre}`;
        document.getElementById("input-buscar-asignacion-inventario").value = "";
        document.getElementById("input-fecha-limite-asignacion").value = "";
        ocultarErrorAsignacion();
        mostrarVistaAsignacion("trabajo");
        cargarInventarioAsignacion();
        renderizarBorrador();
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
        bridge.listarProductos((json) => {
            asignacionInventario = JSON.parse(json);
            renderizarInventarioAsignacion();
        });
    }

    function cantidadEnBorrador(productoId) {
        const item = asignacionBorrador.find((i) => i.producto_id === productoId);
        return item ? item.cantidad : 0;
    }

    function renderizarInventarioAsignacion() {
        const filtro = document.getElementById("input-buscar-asignacion-inventario").value.trim().toLowerCase();
        const productos = filtro
            ? asignacionInventario.filter((p) => p.nombre.toLowerCase().includes(filtro))
            : asignacionInventario;

        const tbody = document.getElementById("tabla-asignacion-inventario-body");
        tbody.innerHTML = "";

        productos.forEach((p) => {
            const disponible = p.stock - cantidadEnBorrador(p.id);
            const sinStock = disponible <= 0;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${p.nombre}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td class="${sinStock ? "badge-stock-bajo" : ""}">${disponible}</td>
                <td><input type="number" min="1" max="${disponible}" class="input-cantidad-asignar" data-id="${p.id}" placeholder="0" ${sinStock ? "disabled" : ""} /></td>
                <td>
                    <button class="boton-secundario btn-agregar-lista-asignacion" data-id="${p.id}" ${sinStock ? "disabled" : ""}>Agregar a la lista</button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll(".btn-agregar-lista-asignacion").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                const producto = asignacionInventario.find((p) => p.id === id);
                const input = tbody.querySelector(`.input-cantidad-asignar[data-id="${id}"]`);
                const cantidad = parseInt(input.value, 10) || 0;
                const disponible = producto.stock - cantidadEnBorrador(id);
                ocultarErrorAsignacion();

                if (cantidad <= 0) {
                    mostrarErrorAsignacion("Ingresa una cantidad válida.");
                    return;
                }
                if (cantidad > disponible) {
                    mostrarErrorAsignacion(`Solo hay ${disponible} unidades disponibles de ${producto.nombre}.`);
                    return;
                }

                const existente = asignacionBorrador.find((i) => i.producto_id === id);
                if (existente) {
                    existente.cantidad += cantidad;
                } else {
                    asignacionBorrador.push({
                        producto_id: id,
                        nombre: producto.nombre,
                        precio: producto.precio,
                        cantidad,
                    });
                }

                renderizarInventarioAsignacion();
                renderizarBorrador();
            });
        });
    }

    document.getElementById("input-buscar-asignacion-inventario").addEventListener("input", renderizarInventarioAsignacion);

    function renderizarBorrador() {
        const tbody = document.getElementById("tabla-asignacion-borrador-body");
        const vacio = document.getElementById("vacio-asignacion-borrador");
        tbody.innerHTML = "";

        let totalUnidades = 0;
        let totalValor = 0;

        asignacionBorrador.forEach((item) => {
            totalUnidades += item.cantidad;
            totalValor += item.cantidad * item.precio;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${item.nombre}</td>
                <td>${item.cantidad}</td>
                <td>${formatoMoneda(item.cantidad * item.precio)}</td>
                <td>
                    <button class="btn-icono-eliminar" data-id="${item.producto_id}" title="Quitar de la lista">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        vacio.style.display = asignacionBorrador.length === 0 ? "block" : "none";
        document.getElementById("asignacion-total-unidades").textContent = totalUnidades;
        document.getElementById("asignacion-total-valor").textContent = formatoMoneda(totalValor);

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                asignacionBorrador = asignacionBorrador.filter((i) => i.producto_id !== id);
                renderizarInventarioAsignacion();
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
        const fechaLimite = document.getElementById("input-fecha-limite-asignacion").value;
        if (!fechaLimite) {
            mostrarErrorAsignacion("Selecciona la fecha límite de devolución.");
            return;
        }

        const items = asignacionBorrador.map((i) => ({ producto_id: i.producto_id, cantidad: i.cantidad }));

        bridge.guardarListaAsignacion(asignacionEmpleadoActual.id, fechaLimite, JSON.stringify(items), (json) => {
            const resultado = JSON.parse(json);
            if (!resultado.ok) {
                mostrarErrorAsignacion(resultado.error);
                return;
            }
            cargarTarjetasVendedores();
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

        let totalUnidades = 0;
        let totalValor = 0;

        detalles.forEach((d) => {
            totalUnidades += d.cantidad;
            totalValor += d.cantidad * d.precio;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${d.nombre}</td>
                <td>${d.cantidad}</td>
                <td>${formatoMoneda(d.precio)}</td>
                <td>${formatoMoneda(d.cantidad * d.precio)}</td>
            `;
            tbody.appendChild(tr);
        });

        document.getElementById("detalle-total-unidades").textContent = totalUnidades;
        document.getElementById("detalle-total-valor").textContent = formatoMoneda(totalValor);
    }

    function nombreArchivoAsignacion() {
        const base = asignacionEmpleadoActual ? asignacionEmpleadoActual.nombre : "vendedor";
        return `Mercancia_${base.trim().replace(/\s+/g, "_")}`;
    }

    function activarAreaImprimible(id) {
        document.querySelectorAll(".area-imprimible").forEach((el) => el.classList.remove("activa"));
        document.getElementById(id).classList.add("activa");
    }

    function prepararAreaImprimible() {
        activarAreaImprimible("area-imprimible");
        const { fecha_limite: fechaLimite, detalles } = asignacionDetalleActual;
        document.getElementById("imprimible-titulo").textContent =
            `Mercancía asignada · ${asignacionEmpleadoActual ? asignacionEmpleadoActual.nombre : ""}`;
        document.getElementById("imprimible-fecha-limite").textContent = fechaLimite
            ? `Fecha límite de devolución: ${new Date(fechaLimite + "T00:00:00").toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" })}`
            : "Fecha límite de devolución: sin definir";

        const tbody = document.getElementById("imprimible-tabla-body");
        tbody.innerHTML = "";
        let totalUnidades = 0;
        let totalValor = 0;
        detalles.forEach((d) => {
            totalUnidades += d.cantidad;
            totalValor += d.cantidad * d.precio;
            const tr = document.createElement("tr");
            tr.innerHTML = `<td>${d.nombre}</td><td>${d.cantidad}</td><td>${formatoMoneda(d.precio)}</td><td>${formatoMoneda(d.cantidad * d.precio)}</td>`;
            tbody.appendChild(tr);
        });

        document.getElementById("imprimible-totales").textContent =
            `Total unidades: ${totalUnidades} — Total mercancía: ${formatoMoneda(totalValor)}`;
    }

    document.getElementById("btn-imprimir-asignacion").addEventListener("click", () => {
        prepararAreaImprimible();
        bridge.imprimirVista();
    });

    document.getElementById("btn-exportar-pdf-asignacion").addEventListener("click", () => {
        prepararAreaImprimible();
        bridge.exportarVistaPdf(nombreArchivoAsignacion());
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

    function renderizarProductosDisponiblesVenta() {
        const tbody = document.getElementById("tabla-venta-productos-body");
        tbody.innerHTML = "";

        ventaProductosDisponibles.forEach((p) => {
            const restante = p.disponible - cantidadEnVentaBorrador(p.producto_id);
            const sinStock = restante <= 0;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${p.nombre}</td>
                <td>${formatoMoneda(p.precio)}</td>
                <td>${restante}</td>
                <td><input type="number" min="1" max="${restante}" class="input-cantidad-asignar" data-id="${p.producto_id}" placeholder="0" ${sinStock ? "disabled" : ""} /></td>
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
                    ventaBorrador.push({ producto_id: id, nombre: producto.nombre, precio: producto.precio, cantidad });
                }

                renderizarProductosDisponiblesVenta();
                renderizarVentaBorrador();
            });
        });
    }

    function renderizarVentaBorrador() {
        const tbody = document.getElementById("tabla-venta-borrador-body");
        const vacio = document.getElementById("vacio-venta-borrador");
        tbody.innerHTML = "";

        let total = 0;
        ventaBorrador.forEach((item) => {
            total += item.cantidad * item.precio;
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${item.nombre}</td>
                <td>${item.cantidad}</td>
                <td>${formatoMoneda(item.cantidad * item.precio)}</td>
                <td>
                    <button class="btn-icono-eliminar" data-id="${item.producto_id}" title="Quitar">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        vacio.style.display = ventaBorrador.length === 0 ? "block" : "none";
        document.getElementById("venta-total-valor").textContent = formatoMoneda(total);

        tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
            btn.addEventListener("click", () => {
                const id = parseInt(btn.dataset.id, 10);
                ventaBorrador = ventaBorrador.filter((i) => i.producto_id !== id);
                renderizarProductosDisponiblesVenta();
                renderizarVentaBorrador();
            });
        });
    }

    function abrirModalVenta() {
        if (!asignacionEmpleadoActual) return;
        ventaBorrador = [];
        ocultarErrorVenta();
        document.getElementById("venta-tipo-pago").value = "contado";

        bridge.listarClientes((json) => {
            const clientes = JSON.parse(json);
            const select = document.getElementById("venta-cliente");
            select.innerHTML = clientes
                .map((c) => `<option value="${c.id}">${c.nombre} — ${c.identificacion}</option>`)
                .join("");
        });

        bridge.obtenerProductosDisponiblesVenta(asignacionEmpleadoActual.id, (json) => {
            ventaProductosDisponibles = JSON.parse(json);
            renderizarProductosDisponiblesVenta();
            renderizarVentaBorrador();
        });

        document.getElementById("overlay-venta").classList.add("abierto");
    }

    document.getElementById("btn-registrar-venta").addEventListener("click", abrirModalVenta);
    document.getElementById("btn-cancelar-venta").addEventListener("click", () => {
        document.getElementById("overlay-venta").classList.remove("abierto");
    });
    document.getElementById("overlay-venta").addEventListener("click", (e) => {
        if (e.target.id === "overlay-venta") document.getElementById("overlay-venta").classList.remove("abierto");
    });

    document.getElementById("btn-guardar-venta").addEventListener("click", () => {
        ocultarErrorVenta();
        const clienteId = parseInt(document.getElementById("venta-cliente").value, 10);
        if (!clienteId) {
            mostrarErrorVenta("Selecciona un cliente.");
            return;
        }
        if (ventaBorrador.length === 0) {
            mostrarErrorVenta("Agrega al menos un producto a la venta.");
            return;
        }
        const tipoPago = document.getElementById("venta-tipo-pago").value;
        const items = ventaBorrador.map((i) => ({
            producto_id: i.producto_id,
            cantidad: i.cantidad,
            precio_unitario: i.precio,
        }));

        bridge.crearVenta(asignacionEmpleadoActual.id, clienteId, tipoPago, JSON.stringify(items), (json) => {
            const resultado = JSON.parse(json);
            if (!resultado.ok) {
                mostrarErrorVenta(resultado.error);
                return;
            }
            document.getElementById("overlay-venta").classList.remove("abierto");
        });
    });

    // ---------- Ver detalle de recibos ----------
    function abrirModalRecibos(empleadoId) {
        bridge.listarRecibos(empleadoId, (json) => {
            const recibos = JSON.parse(json);
            const tbody = document.getElementById("tabla-recibos-body");
            const vacio = document.getElementById("vacio-recibos");
            tbody.innerHTML = "";

            if (recibos.length === 0) {
                vacio.style.display = "block";
            } else {
                vacio.style.display = "none";
                recibos.forEach((r) => {
                    const productosTexto = r.productos.map((p) => `${p.nombre} (${p.cantidad})`).join(", ");
                    const tr = document.createElement("tr");
                    tr.innerHTML = `
                        <td>${r.fecha}</td>
                        <td>${r.cliente}</td>
                        <td>${r.tipo_pago === "contado" ? "Contado" : "Crédito"}</td>
                        <td>${productosTexto}</td>
                        <td>${formatoMoneda(r.total)}</td>
                    `;
                    tbody.appendChild(tr);
                });
            }

            document.getElementById("overlay-recibos").classList.add("abierto");
        });
    }

    document.getElementById("btn-cerrar-recibos").addEventListener("click", () => {
        document.getElementById("overlay-recibos").classList.remove("abierto");
    });
    document.getElementById("overlay-recibos").addEventListener("click", (e) => {
        if (e.target.id === "overlay-recibos") document.getElementById("overlay-recibos").classList.remove("abierto");
    });

    // ---------- Cierre de Ruta ----------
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
                    infoExtra = `<div class="valor-mercancia">Ruta cerrada · ${resumen.ventas.numero_recibos} recibo(s)</div>`;
                } else {
                    etiquetaBoton = "Hacer cierre de ruta";
                    infoExtra = `<div>${resumen.ventas.numero_recibos} recibo(s) registrados</div>`;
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

    document.getElementById("input-buscar-tarjeta-cierre").addEventListener("input", renderizarTarjetasCierre);
    document.getElementById("btn-volver-cierre").addEventListener("click", cargarTarjetasCierre);

    function mostrarErrorCierre(mensaje) {
        const el = document.getElementById("mensaje-error-cierre");
        el.textContent = mensaje;
        el.style.display = "block";
    }

    function ocultarErrorCierre() {
        document.getElementById("mensaje-error-cierre").style.display = "none";
    }

    function totalRecibidoCierre() {
        const efectivo = parseFloat(document.getElementById("cierre-efectivo").value) || 0;
        const transferencias = parseFloat(document.getElementById("cierre-transferencias").value) || 0;
        return efectivo + transferencias;
    }

    function actualizarValidacionCierre() {
        if (!cierreDatosActuales) return;
        const totalCobrado = cierreDatosActuales.ventas.total_cobrado;
        const totalRecibido = totalRecibidoCierre();
        const diferencia = Math.round((totalCobrado - totalRecibido) * 100) / 100;
        const banner = document.getElementById("cierre-validacion");

        if (Math.abs(diferencia) < 1) {
            banner.className = "aviso-vencimiento ok";
            banner.textContent = "✅ Todo cuadra correctamente.";
        } else if (diferencia > 0) {
            banner.className = "aviso-vencimiento vencido";
            banner.textContent = `⚠ Diferencia encontrada — Faltante: ${formatoMoneda(diferencia)}`;
        } else {
            banner.className = "aviso-vencimiento pronto";
            banner.textContent = `⚠ Diferencia encontrada — Sobrante: ${formatoMoneda(Math.abs(diferencia))}`;
        }

        renderizarTarjetasResumenCierre();
    }

    function actualizarTotalRecibidoCierre() {
        document.getElementById("cierre-total-recibido").textContent = formatoMoneda(totalRecibidoCierre());
        actualizarValidacionCierre();
    }

    document.getElementById("cierre-efectivo").addEventListener("input", actualizarTotalRecibidoCierre);
    document.getElementById("cierre-transferencias").addEventListener("input", actualizarTotalRecibidoCierre);

    function renderizarTarjetasResumenCierre() {
        const datos = cierreDatosActuales;
        if (!datos) return;
        const totalRecibido = totalRecibidoCierre();
        const diferencia = Math.round((datos.ventas.total_cobrado - totalRecibido) * 100) / 100;

        document.getElementById("grid-stats-cierre").innerHTML = `
            <div class="tarjeta stat-card stat-card--azul">
                <div class="stat-icono"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><polyline points="14 2 14 8 20 8"/><line x1="9" y1="13" x2="15" y2="13"/><line x1="9" y1="17" x2="15" y2="17"/></svg></div>
                <div class="stat-label">Recibos registrados</div>
                <div class="stat-valor">${datos.ventas.numero_recibos}</div>
            </div>
            <div class="tarjeta stat-card stat-card--verde">
                <div class="stat-icono"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/></svg></div>
                <div class="stat-label">Dinero recibido</div>
                <div class="stat-valor">${formatoMoneda(totalRecibido)}</div>
            </div>
            <div class="tarjeta stat-card stat-card--purpura">
                <div class="stat-icono"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="1" y="4" width="22" height="16" rx="2"/><line x1="1" y1="10" x2="23" y2="10"/></svg></div>
                <div class="stat-label">Ventas a crédito</div>
                <div class="stat-valor">${formatoMoneda(datos.ventas.total_credito)}</div>
            </div>
            <div class="tarjeta stat-card stat-card--naranja">
                <div class="stat-icono"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8 12 3 3 8l9 5 9-5Z"/><path d="M3 8v8l9 5 9-5V8"/></svg></div>
                <div class="stat-label">Mercancía devuelta</div>
                <div class="stat-valor">${formatoMoneda(datos.mercancia.devuelta_valor)}</div>
            </div>
            <div class="tarjeta stat-card ${Math.abs(diferencia) < 1 ? "stat-card--verde" : "stat-card--rojo"}">
                <div class="stat-icono"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg></div>
                <div class="stat-label">Diferencia</div>
                <div class="stat-valor">${formatoMoneda(Math.abs(diferencia))}</div>
            </div>
        `;
    }

    function renderizarCierre() {
        const datos = cierreDatosActuales;
        const cerrado = !!datos.cierre;

        document.getElementById("cierre-hora").textContent = cerrado
            ? datos.cierre.fecha_hora
            : "Aún no se ha guardado el cierre";

        document.getElementById("cierre-mercancia-entregada").textContent = formatoMoneda(datos.mercancia.entregada_valor);
        document.getElementById("cierre-cantidad-entregada").textContent = datos.mercancia.entregada_unidades;
        document.getElementById("cierre-mercancia-vendida").textContent = formatoMoneda(datos.mercancia.vendida_valor);
        document.getElementById("cierre-mercancia-devuelta").textContent = formatoMoneda(datos.mercancia.devuelta_valor);
        document.getElementById("cierre-cantidad-devuelta").textContent = datos.mercancia.devuelta_unidades;

        document.getElementById("cierre-numero-recibos").textContent = datos.ventas.numero_recibos;
        document.getElementById("cierre-total-vendido").textContent = formatoMoneda(datos.ventas.total_vendido);
        document.getElementById("cierre-total-cobrado").textContent = formatoMoneda(datos.ventas.total_cobrado);
        document.getElementById("cierre-total-credito").textContent = formatoMoneda(datos.ventas.total_credito);
        document.getElementById("cierre-clientes-atendidos").textContent = datos.ventas.clientes_atendidos;

        const inputEfectivo = document.getElementById("cierre-efectivo");
        const inputTransferencias = document.getElementById("cierre-transferencias");
        if (cerrado) {
            inputEfectivo.value = datos.cierre.efectivo_entregado;
            inputTransferencias.value = datos.cierre.transferencias;
        } else {
            inputEfectivo.value = "";
            inputTransferencias.value = "";
        }
        inputEfectivo.disabled = cerrado;
        inputTransferencias.disabled = cerrado;

        document.getElementById("cierre-deuda-clientes").textContent = datos.deudas.numero_clientes;
        document.getElementById("cierre-deuda-valor").textContent = formatoMoneda(datos.deudas.valor_total);
        const tbodyDeudas = document.getElementById("tabla-cierre-deudas-body");
        const vacioDeudas = document.getElementById("vacio-cierre-deudas");
        tbodyDeudas.innerHTML = "";
        if (datos.deudas.clientes.length === 0) {
            vacioDeudas.style.display = "block";
        } else {
            vacioDeudas.style.display = "none";
            datos.deudas.clientes.forEach((c) => {
                const tr = document.createElement("tr");
                tr.innerHTML = `<td>${c.cliente}</td><td>${formatoMoneda(c.valor)}</td>`;
                tbodyDeudas.appendChild(tr);
            });
        }

        const textareaObs = document.getElementById("cierre-observaciones");
        textareaObs.value = cerrado ? datos.cierre.observaciones : "";
        textareaObs.disabled = cerrado;

        document.getElementById("btn-guardar-cierre").style.display = cerrado ? "none" : "block";

        actualizarValidacionCierre();
    }

    function abrirCierreVendedor(empleado) {
        cierreEmpleadoActual = empleado;
        ocultarErrorCierre();
        document.getElementById("cierre-nombre-vendedor").textContent = `Cierre de Ruta · ${empleado.nombre}`;
        document.getElementById("cierre-vendedor").textContent = empleado.nombre;
        document.getElementById("cierre-fecha").textContent = new Date().toLocaleDateString("es-CO", {
            day: "numeric",
            month: "long",
            year: "numeric",
        });
        mostrarVistaCierre("formulario");

        bridge.obtenerResumenCierre(empleado.id, (json) => {
            cierreDatosActuales = JSON.parse(json);
            renderizarCierre();
        });
    }

    document.getElementById("btn-guardar-cierre").addEventListener("click", () => {
        ocultarErrorCierre();
        const datos = {
            efectivo_entregado: parseFloat(document.getElementById("cierre-efectivo").value) || 0,
            transferencias: parseFloat(document.getElementById("cierre-transferencias").value) || 0,
            observaciones: document.getElementById("cierre-observaciones").value.trim(),
        };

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

    document.getElementById("btn-ver-recibos-cierre").addEventListener("click", () => {
        if (cierreEmpleadoActual) abrirModalRecibos(cierreEmpleadoActual.id);
    });

    function nombreArchivoCierre() {
        const base = cierreEmpleadoActual ? cierreEmpleadoActual.nombre : "vendedor";
        return `Cierre_${base.trim().replace(/\s+/g, "_")}`;
    }

    function prepararAreaImprimibleCierre() {
        activarAreaImprimible("area-imprimible-cierre");
        const datos = cierreDatosActuales;

        document.getElementById("imprimible-cierre-titulo").textContent =
            `Cierre de Ruta · ${cierreEmpleadoActual ? cierreEmpleadoActual.nombre : ""}`;
        document.getElementById("imprimible-cierre-fecha").textContent =
            `Fecha: ${document.getElementById("cierre-fecha").textContent} — Hora del cierre: ${document.getElementById("cierre-hora").textContent}`;

        const filaKV = (label, valor) => `<tr><td>${label}</td><td>${valor}</td></tr>`;

        document.getElementById("imprimible-cierre-mercancia").innerHTML =
            filaKV("Mercancía entregada", formatoMoneda(datos.mercancia.entregada_valor)) +
            filaKV("Cantidad entregada", datos.mercancia.entregada_unidades) +
            filaKV("Mercancía vendida", formatoMoneda(datos.mercancia.vendida_valor)) +
            filaKV("Mercancía devuelta", formatoMoneda(datos.mercancia.devuelta_valor)) +
            filaKV("Cantidad devuelta", datos.mercancia.devuelta_unidades);

        document.getElementById("imprimible-cierre-ventas").innerHTML =
            filaKV("Recibos registrados", datos.ventas.numero_recibos) +
            filaKV("Total vendido", formatoMoneda(datos.ventas.total_vendido)) +
            filaKV("Total cobrado", formatoMoneda(datos.ventas.total_cobrado)) +
            filaKV("Total a crédito", formatoMoneda(datos.ventas.total_credito)) +
            filaKV("Clientes atendidos", datos.ventas.clientes_atendidos);

        document.getElementById("imprimible-cierre-dinero").innerHTML =
            filaKV("Efectivo entregado", formatoMoneda(parseFloat(document.getElementById("cierre-efectivo").value) || 0)) +
            filaKV("Transferencias", formatoMoneda(parseFloat(document.getElementById("cierre-transferencias").value) || 0)) +
            filaKV("Total recibido", formatoMoneda(totalRecibidoCierre()));

        document.getElementById("imprimible-cierre-deudas").innerHTML =
            filaKV("Clientes con deuda", datos.deudas.numero_clientes) +
            filaKV("Valor total pendiente", formatoMoneda(datos.deudas.valor_total));

        document.getElementById("imprimible-cierre-validacion").textContent =
            document.getElementById("cierre-validacion").textContent;
        document.getElementById("imprimible-cierre-observaciones").textContent =
            document.getElementById("cierre-observaciones").value || "Sin observaciones.";
    }

    document.getElementById("btn-imprimir-cierre").addEventListener("click", () => {
        prepararAreaImprimibleCierre();
        bridge.imprimirVista();
    });

    document.getElementById("btn-exportar-pdf-cierre").addEventListener("click", () => {
        prepararAreaImprimibleCierre();
        bridge.exportarVistaPdf(nombreArchivoCierre());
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
        document.getElementById("calendario-mes-titulo").textContent = `${NOMBRES_MESES[calendarioMes - 1]} ${calendarioAnio}`;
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
                if (actividad.recibos > 0) puntosHtml += `<span class="punto punto-recibo"></span>`;
                if (actividad.cierres > 0) puntosHtml += `<span class="punto punto-cierre"></span>`;
                puntosHtml += `</div>`;
            }

            boton.innerHTML = `<span>${dia}</span>${puntosHtml}`;
            boton.addEventListener("click", () => onClickDia(fechaIso));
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

        document.getElementById("calendario-dinero-entregado").textContent = formatoMoneda(datos.dinero_entregado);
        document.getElementById("calendario-dinero-recibido").textContent = formatoMoneda(datos.dinero_recibido);
        document.getElementById("calendario-deuda-valor").textContent = formatoMoneda(datos.deuda.valor_total);

        llenarTabla(
            "tabla-calendario-recibos",
            "vacio-calendario-recibos",
            datos.recibos,
            (r) => `<td>${r.hora}</td><td>${r.empleado}</td><td>${r.cliente}</td><td>${r.tipo_pago === "contado" ? "Contado" : "Crédito"}</td><td>${formatoMoneda(r.total)}</td>`
        );

        llenarTabla(
            "tabla-calendario-asignaciones",
            "vacio-calendario-asignaciones",
            datos.asignaciones,
            (a) => `<td>${a.hora}</td><td>${a.empleado}</td><td>${a.productos}</td><td>${a.unidades}</td><td>${formatoMoneda(a.valor)}</td>`
        );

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
    }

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
        const titulo = document.getElementById("panel-vendedor-titulo");

        if (vista === "info") {
            icono.innerHTML = ICONO_CALENDARIO_PANEL;
            botonAccion.title = "Ver calendario del vendedor";
            titulo.textContent = "Información del vendedor";
        } else if (vista === "calendario") {
            icono.innerHTML = ICONO_VOLVER_PANEL;
            botonAccion.title = "Volver a la información";
            titulo.textContent = "Movimientos de mercancía";
        } else {
            icono.innerHTML = ICONO_VOLVER_PANEL;
            botonAccion.title = "Volver al calendario";
            titulo.textContent = "Detalle del día";
        }
    }

    document.getElementById("btn-accion-panel-vendedor").addEventListener("click", () => {
        if (panelVendedorVista === "info") {
            abrirCalendarioPanelVendedor();
        } else if (panelVendedorVista === "calendario") {
            mostrarVistaPanelVendedor("info");
        } else {
            mostrarVistaPanelVendedor("calendario");
        }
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
        document.getElementById("panel-calendario-mes-titulo").textContent =
            `${NOMBRES_MESES[panelVendedorMes - 1]} ${panelVendedorAnio}`;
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

        document.getElementById("panel-dia-dinero-entregado").textContent = formatoMoneda(datos.dinero_entregado);
        document.getElementById("panel-dia-dinero-recibido").textContent = formatoMoneda(datos.dinero_recibido);
        document.getElementById("panel-dia-deuda-valor").textContent = formatoMoneda(datos.deuda.valor_total);

        llenarTabla(
            "panel-dia-tabla-recibos",
            "vacio-panel-dia-recibos",
            datos.recibos,
            (r) => `<td>${r.hora}</td><td>${r.cliente}</td><td>${r.tipo_pago === "contado" ? "Contado" : "Crédito"}</td><td>${formatoMoneda(r.total)}</td>`
        );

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

            document.getElementById("topbar-titulo-app").textContent = `BLUSS (${rolCapitalizado.toUpperCase()})`;
            tituloBienvenida.textContent = `¡Bienvenido, ${rolCapitalizado}!`;
        });
        cargarDashboard();
        cargarUbicaciones();
    });
})();
