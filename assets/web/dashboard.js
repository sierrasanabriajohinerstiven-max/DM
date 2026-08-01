(function () {
    "use strict";

    let bridge = null;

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
    const SECCIONES_ACTIVAS = new Set(["dashboard", "inventario"]);
    const TITULOS = {
        dashboard: { titulo: "¡Bienvenido!", subtitulo: "Resumen general de tu negocio" },
        inventario: { titulo: "Inventario", subtitulo: "Administra los productos de la distribuidora" },
        clientes: { titulo: "Clientes", subtitulo: "" },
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
        contenedorUsuario.classList.toggle("abierto");
    });
    document.addEventListener("click", () => contenedorUsuario.classList.remove("abierto"));

    function cerrarSesion() {
        bridge.solicitarCerrarSesion();
    }
    document.getElementById("btn-cerrar-sesion").addEventListener("click", cerrarSesion);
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
                    <div class="minimo">Mínimo: ${p.stock_minimo}</div>
                `;
                lista.appendChild(li);
            });
        });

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
    function cargarInventario() {
        bridge.listarProductos((json) => {
            const productos = JSON.parse(json);
            const tbody = document.getElementById("tabla-inventario-body");
            const vacio = document.getElementById("vacio-inventario");
            tbody.innerHTML = "";
            if (productos.length === 0) {
                vacio.style.display = "block";
                return;
            }
            vacio.style.display = "none";
            productos.forEach((p) => {
                const bajo = p.stock <= p.stock_minimo;
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${p.nombre}</td>
                    <td>${formatoMoneda(p.precio)}</td>
                    <td class="${bajo ? "badge-stock-bajo" : ""}">${p.stock}</td>
                    <td>${p.stock_minimo}</td>
                    <td>${p.peso_neto_gramos} g</td>
                    <td>
                        <button class="btn-icono-eliminar" data-id="${p.id}" title="Eliminar">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });

            tbody.querySelectorAll(".btn-icono-eliminar").forEach((btn) => {
                btn.addEventListener("click", () => {
                    bridge.eliminarProducto(parseInt(btn.dataset.id, 10), () => cargarInventario());
                });
            });
        });
    }

    // ---------- Modal nuevo producto ----------
    const overlay = document.getElementById("overlay-producto");
    const abrirModal = () => {
        overlay.classList.add("abierto");
        document.getElementById("input-nombre-producto").value = "";
        document.getElementById("input-precio-producto").value = "";
        document.getElementById("input-peso-producto").value = "";
        document.getElementById("input-stock-producto").value = "";
        document.getElementById("input-stock-minimo-producto").value = "10";
    };
    const cerrarModal = () => overlay.classList.remove("abierto");

    document.getElementById("btn-nuevo-producto").addEventListener("click", abrirModal);
    document.getElementById("btn-cancelar-producto").addEventListener("click", cerrarModal);
    overlay.addEventListener("click", (e) => { if (e.target === overlay) cerrarModal(); });

    document.getElementById("btn-guardar-producto").addEventListener("click", () => {
        const nombre = document.getElementById("input-nombre-producto").value.trim();
        const precio = parseFloat(document.getElementById("input-precio-producto").value) || 0;
        const peso = parseFloat(document.getElementById("input-peso-producto").value) || 0;
        const stock = parseInt(document.getElementById("input-stock-producto").value, 10) || 0;
        const stockMinimo = parseInt(document.getElementById("input-stock-minimo-producto").value, 10) || 0;

        if (!nombre) return;

        bridge.crearProducto(nombre, precio, stock, peso, stockMinimo, () => {
            cerrarModal();
            cargarInventario();
        });
    });

    // ---------- Conexion con Python ----------
    new QWebChannel(qt.webChannelTransport, (channel) => {
        bridge = channel.objects.bridge;
        bridge.obtenerUsuario((json) => {
            const u = JSON.parse(json);
            const rolCapitalizado = u.rol.charAt(0).toUpperCase() + u.rol.slice(1);
            const inicial = u.identificacion.charAt(0).toUpperCase();

            document.getElementById("sidebar-nombre-usuario").textContent = u.identificacion;
            document.getElementById("sidebar-rol-usuario").textContent = rolCapitalizado;
            document.getElementById("avatar-usuario").textContent = inicial;

            document.getElementById("btn-usuario-menu").textContent = inicial;
            document.getElementById("menu-nombre-usuario").textContent = u.identificacion;
            document.getElementById("menu-rol-usuario").textContent = rolCapitalizado;

            document.getElementById("topbar-titulo-app").textContent = `BLUSS (${rolCapitalizado.toUpperCase()})`;
            tituloBienvenida.textContent = `¡Bienvenido, ${rolCapitalizado}!`;
        });
        cargarDashboard();
    });
})();
