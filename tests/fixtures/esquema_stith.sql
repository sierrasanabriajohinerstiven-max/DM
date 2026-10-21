-- Esquema (solo DDL, sin datos) de una version anterior de DM.
-- Generado con el codigo del commit 98445d2: ultima version con el subsistema de vendedores, usuarios y categorias.
-- Sirve para probar que init_db() migra una base vieja sin perder datos.

CREATE TABLE abonos_cliente (
	id INTEGER NOT NULL, 
	cliente_id INTEGER NOT NULL, 
	empleado_id INTEGER, 
	venta_id INTEGER, 
	consecutivo INTEGER, 
	fecha DATETIME NOT NULL, 
	monto FLOAT NOT NULL, 
	observaciones VARCHAR(300), 
	PRIMARY KEY (id), 
	FOREIGN KEY(cliente_id) REFERENCES clientes (id), 
	FOREIGN KEY(empleado_id) REFERENCES empleados (id), 
	FOREIGN KEY(venta_id) REFERENCES ventas (id), 
	UNIQUE (consecutivo)
);

CREATE TABLE asignacion_detalle (
	id INTEGER NOT NULL, 
	asignacion_id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	cantidad_trasladada INTEGER NOT NULL, 
	cantidad_nueva INTEGER NOT NULL, 
	cantidad_vendida INTEGER NOT NULL, 
	cantidad_sobrante INTEGER NOT NULL, 
	cantidad_devuelta INTEGER NOT NULL, 
	sobrante_resuelto BOOLEAN NOT NULL, 
	precio_unitario FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id)
);

CREATE TABLE asignacion_movimientos (
	id INTEGER NOT NULL, 
	asignacion_id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	entrega_id INTEGER, 
	fecha DATETIME NOT NULL, 
	cantidad INTEGER NOT NULL, 
	precio_unitario FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(entrega_id) REFERENCES entregas_mercancia (id)
);

CREATE TABLE asignaciones (
	id INTEGER NOT NULL, 
	consecutivo INTEGER, 
	empleado_id INTEGER NOT NULL, 
	periodo DATE NOT NULL, 
	fecha_creacion DATETIME, 
	fecha_limite DATE, 
	estado VARCHAR(7) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (consecutivo), 
	FOREIGN KEY(empleado_id) REFERENCES empleados (id)
);

CREATE TABLE categorias (
	id INTEGER NOT NULL, 
	nombre VARCHAR(60) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

CREATE TABLE cierres (
	id INTEGER NOT NULL, 
	asignacion_id INTEGER NOT NULL, 
	fecha_hora DATETIME NOT NULL, 
	efectivo_entregado FLOAT NOT NULL, 
	transferencias FLOAT NOT NULL, 
	observaciones VARCHAR(1000), 
	PRIMARY KEY (id), 
	UNIQUE (asignacion_id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id)
);

CREATE TABLE clientes (
	id INTEGER NOT NULL, 
	tipo VARCHAR(7) NOT NULL, 
	nombre VARCHAR(150) NOT NULL, 
	tipo_documento VARCHAR(3) NOT NULL, 
	identificacion VARCHAR(30) NOT NULL, 
	telefono VARCHAR(30) NOT NULL, 
	telefono_alterno VARCHAR(30), 
	es_reparto BOOLEAN NOT NULL, 
	representante VARCHAR(150), 
	correo VARCHAR(150), 
	departamento VARCHAR(100), 
	municipio VARCHAR(100), 
	centro_poblado VARCHAR(150), 
	corregimiento VARCHAR(150), 
	barrio VARCHAR(150), 
	direccion VARCHAR(200), 
	referencia VARCHAR(200), 
	zona_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (identificacion), 
	FOREIGN KEY(zona_id) REFERENCES zonas (id)
);

CREATE TABLE configuracion (
	clave VARCHAR(50) NOT NULL, 
	valor VARCHAR(500) NOT NULL, 
	PRIMARY KEY (clave)
);

CREATE TABLE consecutivos (
	nombre VARCHAR(50) NOT NULL, 
	valor INTEGER NOT NULL, 
	PRIMARY KEY (nombre)
);

CREATE TABLE deudas (
	id INTEGER NOT NULL, 
	cliente_id INTEGER NOT NULL, 
	empleado_id INTEGER, 
	producto_id INTEGER NOT NULL, 
	asignacion_detalle_id INTEGER, 
	venta_id INTEGER, 
	cantidad FLOAT NOT NULL, 
	precio_unitario FLOAT NOT NULL, 
	monto_pagado FLOAT NOT NULL, 
	fecha DATE NOT NULL, 
	estado VARCHAR(9) NOT NULL, 
	fecha_pago DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(cliente_id) REFERENCES clientes (id), 
	FOREIGN KEY(empleado_id) REFERENCES empleados (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(asignacion_detalle_id) REFERENCES asignacion_detalle (id), 
	FOREIGN KEY(venta_id) REFERENCES ventas (id)
);

CREATE TABLE empleados (
	id INTEGER NOT NULL, 
	nombre VARCHAR(150) NOT NULL, 
	identificacion VARCHAR(30) NOT NULL, 
	telefono VARCHAR(30), 
	correo VARCHAR(150) NOT NULL, 
	tipo_sangre VARCHAR(5), 
	activo BOOLEAN NOT NULL, 
	departamento VARCHAR(100) NOT NULL, 
	municipio VARCHAR(100) NOT NULL, 
	centro_poblado VARCHAR(150), 
	corregimiento VARCHAR(150), 
	barrio VARCHAR(150), 
	direccion VARCHAR(200) NOT NULL, 
	referencia VARCHAR(200), 
	zona_id INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (identificacion), 
	FOREIGN KEY(zona_id) REFERENCES zonas (id)
);

CREATE TABLE entregas_dinero (
	id INTEGER NOT NULL, 
	asignacion_id INTEGER NOT NULL, 
	entrega_id INTEGER, 
	consecutivo INTEGER, 
	fecha DATETIME NOT NULL, 
	monto FLOAT NOT NULL, 
	observaciones VARCHAR(300), 
	PRIMARY KEY (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id), 
	FOREIGN KEY(entrega_id) REFERENCES entregas_mercancia (id), 
	UNIQUE (consecutivo)
);

CREATE TABLE entregas_mercancia (
	id INTEGER NOT NULL, 
	asignacion_id INTEGER NOT NULL, 
	fecha DATETIME NOT NULL, 
	consecutivo INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id), 
	UNIQUE (consecutivo)
);

CREATE TABLE historial_acciones (
	id INTEGER NOT NULL, 
	fecha DATETIME NOT NULL, 
	tipo VARCHAR(21) NOT NULL, 
	descripcion VARCHAR(300) NOT NULL, 
	involucrados VARCHAR(300) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE movimientos_inventario (
	id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	tipo VARCHAR(17) NOT NULL, 
	cantidad FLOAT NOT NULL, 
	stock_resultante FLOAT NOT NULL, 
	fecha DATETIME NOT NULL, 
	motivo VARCHAR(300), 
	asignacion_id INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id)
);

CREATE TABLE notificaciones_stock (
	producto_id INTEGER NOT NULL, 
	stock_al_leer INTEGER, 
	stock_al_silenciar INTEGER, 
	actualizada DATETIME, 
	PRIMARY KEY (producto_id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id) ON DELETE CASCADE
);

CREATE TABLE presentaciones_producto (
	id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	nombre VARCHAR(40) NOT NULL, 
	factor FLOAT NOT NULL, 
	precio FLOAT NOT NULL, 
	es_predeterminada BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id)
);

CREATE TABLE productos (
	id INTEGER NOT NULL, 
	codigo VARCHAR(30) NOT NULL, 
	codigo_barras VARCHAR(64), 
	nombre VARCHAR(150) NOT NULL, 
	categoria_id INTEGER, 
	precio FLOAT NOT NULL, 
	stock FLOAT NOT NULL, 
	stock_minimo FLOAT NOT NULL, 
	unidad_base VARCHAR(40) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (codigo), 
	UNIQUE (codigo_barras), 
	FOREIGN KEY(categoria_id) REFERENCES categorias (id)
);

CREATE TABLE recibos (
	numero INTEGER NOT NULL, 
	tipo VARCHAR(16) NOT NULL, 
	fecha DATETIME NOT NULL, 
	descripcion VARCHAR(300) NOT NULL, 
	venta_id INTEGER, 
	asignacion_id INTEGER, 
	entrega_id INTEGER, 
	abono_cliente_id INTEGER, 
	entrega_dinero_id INTEGER, 
	PRIMARY KEY (numero), 
	FOREIGN KEY(venta_id) REFERENCES ventas (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id), 
	FOREIGN KEY(entrega_id) REFERENCES entregas_mercancia (id), 
	FOREIGN KEY(abono_cliente_id) REFERENCES abonos_cliente (id), 
	FOREIGN KEY(entrega_dinero_id) REFERENCES entregas_dinero (id)
);

CREATE TABLE ubicaciones (
	id INTEGER NOT NULL, 
	zona_id INTEGER, 
	departamento VARCHAR(100) NOT NULL, 
	municipio VARCHAR(100) NOT NULL, 
	centro_poblado VARCHAR(150), 
	corregimiento VARCHAR(150), 
	barrio VARCHAR(150), 
	PRIMARY KEY (id), 
	FOREIGN KEY(zona_id) REFERENCES zonas (id)
);

CREATE TABLE usuarios (
	id INTEGER NOT NULL, 
	identificacion VARCHAR(30) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	rol VARCHAR(13) NOT NULL, 
	empleado_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (identificacion), 
	FOREIGN KEY(empleado_id) REFERENCES empleados (id)
);

CREATE TABLE venta_detalle (
	id INTEGER NOT NULL, 
	venta_id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	cantidad FLOAT NOT NULL, 
	precio_unitario FLOAT NOT NULL, 
	presentacion_id INTEGER, 
	factor_presentacion FLOAT NOT NULL, 
	presentacion_nombre VARCHAR(40), 
	PRIMARY KEY (id), 
	FOREIGN KEY(venta_id) REFERENCES ventas (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(presentacion_id) REFERENCES presentaciones_producto (id)
);

CREATE TABLE ventas (
	id INTEGER NOT NULL, 
	consecutivo INTEGER NOT NULL, 
	empleado_id INTEGER, 
	asignacion_id INTEGER, 
	cliente_id INTEGER NOT NULL, 
	fecha DATETIME NOT NULL, 
	tipo_pago VARCHAR(7) NOT NULL, 
	monto_efectivo FLOAT NOT NULL, 
	monto_electronico FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (consecutivo), 
	FOREIGN KEY(empleado_id) REFERENCES empleados (id), 
	FOREIGN KEY(asignacion_id) REFERENCES asignaciones (id), 
	FOREIGN KEY(cliente_id) REFERENCES clientes (id)
);

CREATE TABLE zonas (
	id INTEGER NOT NULL, 
	nombre VARCHAR(100) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

CREATE UNIQUE INDEX ix_abonos_cliente_consecutivo ON abonos_cliente (consecutivo);

CREATE UNIQUE INDEX ix_asignaciones_consecutivo ON asignaciones (consecutivo);

CREATE UNIQUE INDEX ix_entregas_dinero_consecutivo ON entregas_dinero (consecutivo);

CREATE UNIQUE INDEX ix_productos_codigo ON productos (codigo);

CREATE UNIQUE INDEX ix_ventas_consecutivo ON ventas (consecutivo);
