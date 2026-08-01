(function () {
    "use strict";

    let bridge = null;

    const STOCK_MINIMO_ALERTA = 15;
    const ETIQUETAS_UNIDAD = { g: "g", kg: "kg", l: "L", gal: "gal" };

    const DEPARTAMENTOS = [
        "Amazonas", "Antioquia", "Arauca", "Atlántico", "Bogotá D.C.", "Bolívar", "Boyacá",
        "Caldas", "Caquetá", "Casanare", "Cauca", "Cesar", "Chocó", "Córdoba", "Cundinamarca",
        "Guainía", "Guaviare", "Huila", "La Guajira", "Magdalena", "Meta", "Nariño",
        "Norte de Santander", "Putumayo", "Quindío", "Risaralda", "San Andrés y Providencia",
        "Santander", "Sucre", "Tolima", "Valle del Cauca", "Vaupés", "Vichada",
    ];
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
    const SECCIONES_ACTIVAS = new Set(["dashboard", "inventario", "clientes"]);
    const TITULOS = {
        dashboard: { titulo: "¡Bienvenido!", subtitulo: "Resumen general de tu negocio" },
        inventario: { titulo: "Inventario", subtitulo: "Administra los productos de la distribuidora" },
        clientes: { titulo: "Clientes", subtitulo: "Administra tus clientes naturales y empresas" },
        vendedores: { titulo: "Vendedores", subtitulo: "" },
        asignacion: { titulo: "Asignación de mercancía", subtitulo: "" },
        deudas: { titulo: "Deudas y pagos", subtitulo: "" },
        cierre: { titulo: "Cierre de jornada", subtitulo: "" },
        calendario: { titulo: "Calendario", subtitulo: "" },
        configuracion: { titulo: "Configuración", subtitulo: "" },
        backups: { titulo: "Copias de seguridad", subtitulo: "" },
        acerca: { titulo: "Acerca del sistema", subtitulo: "" },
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

    // ---------- Menu de usuario / cerrar sesion ----------
    const contenedorUsuario = document.querySelector(".topbar-usuario-contenedor");
    document.getElementById("btn-usuario-menu").addEventListener("click", (e) => {
        e.stopPropagation();
        contenedorNotificaciones.classList.remove("abierto");
        contenedorUsuario.classList.toggle("abierto");
    });

    // ---------- Notificaciones ----------
    const contenedorNotificaciones = document.getElementById("notificaciones-contenedor");
    document.getElementById("btn-notificaciones").addEventListener("click", (e) => {
        e.stopPropagation();
        contenedorUsuario.classList.remove("abierto");
        contenedorNotificaciones.classList.toggle("abierto");
    });

    // ---------- Menu "Nuevo cliente" ----------
    const contenedorNuevoCliente = document.getElementById("nuevo-cliente-contenedor");
    document.getElementById("btn-nuevo-cliente").addEventListener("click", (e) => {
        e.stopPropagation();
        contenedorUsuario.classList.remove("abierto");
        contenedorNotificaciones.classList.remove("abierto");
        contenedorNuevoCliente.classList.toggle("abierto");
    });

    document.addEventListener("click", () => {
        contenedorUsuario.classList.remove("abierto");
        contenedorNotificaciones.classList.remove("abierto");
        contenedorNuevoCliente.classList.remove("abierto");
    });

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

    // ---------- Clientes ----------
    let clientesData = [];
    let clienteEditandoId = null;

    function poblarDepartamentos(selectId) {
        document.getElementById(selectId).innerHTML = DEPARTAMENTOS.map(
            (d) => `<option value="${d}">${d}</option>`
        ).join("");
    }
    poblarDepartamentos("natural-departamento");
    poblarDepartamentos("empresa-departamento");

    function renderizarClientes() {
        const filtro = document.getElementById("input-buscar-cliente").value.trim().toLowerCase();
        const clientes = filtro
            ? clientesData.filter(
                  (c) => c.nombre.toLowerCase().includes(filtro) || c.identificacion.toLowerCase().includes(filtro)
              )
            : clientesData;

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
        document.getElementById("natural-departamento").value = cliente ? cliente.departamento : DEPARTAMENTOS[0];
        document.getElementById("natural-municipio").value = cliente ? cliente.municipio : "";
        document.getElementById("natural-zona").value = cliente ? cliente.zona : "";
        document.getElementById("natural-direccion").value = cliente ? cliente.direccion : "";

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
            municipio: document.getElementById("natural-municipio").value.trim(),
            zona: document.getElementById("natural-zona").value.trim(),
            direccion: document.getElementById("natural-direccion").value.trim(),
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
        document.getElementById("empresa-departamento").value = cliente ? cliente.departamento : DEPARTAMENTOS[0];
        document.getElementById("empresa-municipio").value = cliente ? cliente.municipio : "";
        document.getElementById("empresa-zona").value = cliente ? cliente.zona : "";
        document.getElementById("empresa-direccion").value = cliente ? cliente.direccion : "";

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
            municipio: document.getElementById("empresa-municipio").value.trim(),
            zona: document.getElementById("empresa-zona").value.trim(),
            direccion: document.getElementById("empresa-direccion").value.trim(),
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
    });
})();
