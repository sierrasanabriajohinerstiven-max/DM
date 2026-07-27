(function () {
    "use strict";

    // ---------- Estrellas flotantes de fondo (estilo destellos del logo) ----------
    const fondoEstrellas = document.getElementById("fondo-estrellas");
    const ESTRELLA_PATH =
        "M12 0 L14.5 9.5 L24 12 L14.5 14.5 L12 24 L9.5 14.5 L0 12 L9.5 9.5 Z";
    const totalEstrellas = 10;

    for (let i = 0; i < totalEstrellas; i++) {
        const x = Math.random() * 100;
        const y = Math.random() * 100;
        const tam = 5 + Math.random() * 10;
        const duracionFlote = 5 + Math.random() * 5;
        const duracionDestello = 2.5 + Math.random() * 3;
        const retrasoFlote = Math.random() * 5;
        const retrasoDestello = Math.random() * 4;

        const contenedor = document.createElement("div");
        contenedor.className = "estrella";
        contenedor.style.left = `${x}%`;
        contenedor.style.top = `${y}%`;
        contenedor.style.animationDuration = `${duracionFlote}s`;
        contenedor.style.animationDelay = `${retrasoFlote}s`;

        contenedor.innerHTML =
            `<svg width="${tam}" height="${tam}" viewBox="0 0 24 24" ` +
            `style="animation-duration:${duracionDestello}s; animation-delay:${retrasoDestello}s;">` +
            `<path d="${ESTRELLA_PATH}" fill="white" /></svg>`;

        fondoEstrellas.appendChild(contenedor);
    }

    // ---------- Fallback de imágenes (logo / mascota) ----------
    const logoImg = document.getElementById("logo-img");
    const logoTexto = document.getElementById("logo-texto");
    logoImg.addEventListener("error", () => {
        logoImg.style.display = "none";
        logoTexto.style.display = "block";
    });

    const mascotaImg = document.getElementById("mascota-img");
    mascotaImg.addEventListener("error", () => {
        mascotaImg.style.display = "none";
    });

    // ---------- Mostrar / ocultar contraseña ----------
    const passwordInput = document.getElementById("password");
    const botonToggle = document.getElementById("boton-toggle-password");
    const iconoOjo = document.getElementById("icono-ojo");
    const OJO_ABIERTO =
        '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z" /><circle cx="12" cy="12" r="3" />';
    const OJO_CERRADO =
        '<path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-7 0-11-7-11-7a20.4 20.4 0 0 1 5.06-5.94" />' +
        '<path d="M9.9 4.24A10.94 10.94 0 0 1 12 4c7 0 11 7 11 7a20.4 20.4 0 0 1-2.16 3.19" />' +
        '<line x1="1" y1="1" x2="23" y2="23" />';

    botonToggle.addEventListener("click", () => {
        const oculto = passwordInput.type === "password";
        passwordInput.type = oculto ? "text" : "password";
        iconoOjo.innerHTML = oculto ? OJO_CERRADO : OJO_ABIERTO;
    });

    // ---------- Recordarme (guarda solo el documento, nunca la contraseña) ----------
    const documentoInput = document.getElementById("documento");
    const recordarmeCheck = document.getElementById("recordarme");
    try {
        const ultimoDocumento = localStorage.getItem("bluss_ultimo_documento");
        if (ultimoDocumento) {
            documentoInput.value = ultimoDocumento;
        }
    } catch (e) {
        // localStorage puede no estar disponible bajo file://.
    }

    // ---------- Puente con Python (QWebChannel) ----------
    const mensajeError = document.getElementById("mensaje-error");
    const botonLogin = document.getElementById("boton-login");
    const textoBotonLogin = document.getElementById("texto-boton-login");

    let bridge = null;

    function establecerCargando(cargando) {
        botonLogin.disabled = cargando;
        textoBotonLogin.textContent = cargando ? "Verificando..." : "Iniciar sesión";
    }

    function mostrarError(msg) {
        mensajeError.textContent = msg;
        establecerCargando(false);
    }

    function intentarLogin() {
        mensajeError.textContent = "";
        const documento = documentoInput.value.trim();
        const password = passwordInput.value;

        if (!documento || !password) {
            mostrarError("Ingresa tu documento y tu contraseña.");
            return;
        }
        if (!bridge) {
            mostrarError("No se pudo conectar con la aplicación.");
            return;
        }

        try {
            if (recordarmeCheck.checked) {
                localStorage.setItem("bluss_ultimo_documento", documento);
            } else {
                localStorage.removeItem("bluss_ultimo_documento");
            }
        } catch (e) {
            // localStorage puede no estar disponible bajo file://; no debe bloquear el login.
        }

        establecerCargando(true);
        bridge.iniciarSesion(documento, password);
    }

    botonLogin.addEventListener("click", intentarLogin);
    passwordInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") intentarLogin();
    });
    documentoInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") intentarLogin();
    });

    new QWebChannel(qt.webChannelTransport, (channel) => {
        bridge = channel.objects.bridge;
        bridge.loginFallido.connect((msg) => mostrarError(msg));
        // loginExitoso lo maneja Python directamente (cierra esta ventana y abre la principal).
    });
})();
