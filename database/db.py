import logging
from datetime import datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config import DATABASE_URL

log = logging.getLogger("dm.db")

# hide_parameters: cuando una consulta falla, SQLAlchemy pega en el mensaje los valores
# que llevaba (nombre, telefono y documento de un cliente, por ejemplo) y ese mensaje
# acaba en registro.log. El tipo de error y la consulta se conservan, que es lo que
# sirve para diagnosticar.
engine = create_engine(DATABASE_URL, hide_parameters=True)


@event.listens_for(engine, "connect")
def _activar_foreign_keys(dbapi_connection, connection_record):
    # SQLite ignora las FK por defecto; sin esto, las relaciones no se validan.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine)


def init_db():
    from models.base import Base
    import models.producto  # noqa: F401 (registra los modelos en Base.metadata)
    import models.categoria  # noqa: F401
    import models.presentacion_producto  # noqa: F401
    import models.cliente  # noqa: F401
    import models.deuda  # noqa: F401
    import models.venta  # noqa: F401
    import models.historial  # noqa: F401
    import models.consecutivo  # noqa: F401
    import models.recibo  # noqa: F401
    import models.movimiento_inventario  # noqa: F401
    import models.abono_cliente  # noqa: F401
    import models.configuracion  # noqa: F401
    import models.notificacion_stock  # noqa: F401
    import models.apunte_caja  # noqa: F401
    import models.pedido  # noqa: F401
    import models.devolucion  # noqa: F401

    Base.metadata.create_all(engine)
    _descartar_migraciones_interrumpidas()
    _migrar_columnas_nuevas()
    _migrar_asignaciones_sin_unique()
    _migrar_ventas_sin_vendedor()
    _migrar_clientes_ubicacion_opcional()
    _migrar_quitar_subsistema_vendedores()
    _migrar_clientes_zona_texto()
    _migrar_clientes_documento_opcional()
    _migrar_clientes_notas()
    _migrar_quitar_usuarios()
    _migrar_quitar_columnas_reparto()
    _migrar_devoluciones()       # despues de las reconstrucciones de tablas: se llevarian estas columnas
    _crear_indices()      # al final: las migraciones que reconstruyen una tabla se llevan sus indices

    problemas = verificar_integridad()
    if problemas["integridad"] or problemas["referencias_rotas"]:
        log.error("La base tiene problemas de integridad tras arrancar: %s", problemas)


# SQLite no crea indices para las claves foraneas. Sin ellos, mirar las compras o
# las deudas de UN cliente recorria toda la tabla de ventas/deudas (con 30.000
# ventas, ~50 ms por cliente) y el libro de movimientos de un producto, todo el libro.
# (nombre, tabla, columnas). Se crean con IF NOT EXISTS, en cada arranque.
_INDICES = (
    ("ix_ventas_cliente_id", "ventas", "cliente_id"),
    ("ix_ventas_fecha", "ventas", "fecha"),
    ("ix_venta_detalle_venta_id", "venta_detalle", "venta_id"),
    ("ix_venta_detalle_producto_id", "venta_detalle", "producto_id"),
    ("ix_deudas_cliente_estado", "deudas", "cliente_id, estado"),
    ("ix_deudas_venta_id", "deudas", "venta_id"),
    ("ix_movimientos_producto_id", "movimientos_inventario", "producto_id"),
    ("ix_abonos_cliente_cliente_id", "abonos_cliente", "cliente_id"),
    ("ix_abonos_cliente_fecha", "abonos_cliente", "fecha"),
    ("ix_recibos_venta_id", "recibos", "venta_id"),
    ("ix_recibos_abono_cliente_id", "recibos", "abono_cliente_id"),
)


def _migrar_devoluciones() -> None:
    """Columnas nuevas de las devoluciones en tablas que ya existian. Las tablas
    'devoluciones' y 'devolucion_detalle' las crea create_all. Va despues de las
    migraciones que reconstruyen 'deudas' y 'recibos' con una lista fija de columnas:
    si fuera antes, esas reconstrucciones se llevarian estas columnas."""
    with engine.connect() as conn:
        deudas = {f[1] for f in conn.exec_driver_sql("PRAGMA table_info(deudas)")}
        if "monto_devuelto" not in deudas:
            conn.exec_driver_sql("ALTER TABLE deudas ADD COLUMN monto_devuelto FLOAT NOT NULL DEFAULT 0")
        recibos = {f[1] for f in conn.exec_driver_sql("PRAGMA table_info(recibos)")}
        if "devolucion_id" not in recibos:
            conn.exec_driver_sql(
                "ALTER TABLE recibos ADD COLUMN devolucion_id INTEGER REFERENCES devoluciones(id)"
            )
        conn.commit()


def _crear_indices() -> None:
    with engine.connect() as conn:
        for nombre, tabla, columnas in _INDICES:
            conn.exec_driver_sql(f"CREATE INDEX IF NOT EXISTS {nombre} ON {tabla} ({columnas})")
        conn.commit()


# Tablas temporales que usan las migraciones que reconstruyen una tabla (CREATE
# TABLE x_nueva, copiar, DROP x, RENAME). Es una lista cerrada a proposito: borrar
# "todo lo que termine en _nueva" podria llevarse una tabla de verdad.
_TABLAS_TEMPORALES_DE_MIGRACION = (
    "clientes_nueva", "ventas_nueva", "deudas_nueva", "recibos_nueva",
    "abonos_cliente_nueva", "movimientos_inventario_nueva", "usuarios_nueva",
    "asignaciones_nueva",
)


def _descartar_migraciones_interrumpidas() -> None:
    """Si el programa se cerro (corte de luz, cierre forzado) en medio de una
    migracion que reconstruye una tabla, queda la tabla temporal. La copia a medias
    se deshizo sola (iba dentro de una transaccion), pero sin esto el siguiente
    arranque falla con 'table ventas_nueva already exists' y la aplicacion no
    vuelve a abrir. Se descartan y la migracion se rehace desde cero."""
    with engine.connect() as conn:
        existentes = {
            f[0] for f in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
        }
        sobrantes = [t for t in _TABLAS_TEMPORALES_DE_MIGRACION if t in existentes]
        for tabla in sobrantes:
            conn.exec_driver_sql(f"DROP TABLE IF EXISTS {tabla}")
        if sobrantes:
            conn.commit()
            log.warning("Se descartaron tablas de una migracion interrumpida: %s", sobrantes)


def verificar_integridad() -> dict:
    """Estado de salud de la base: {'integridad': [mensajes], 'referencias_rotas': [filas]}.
    Ambas listas vacias significa que esta sana."""
    with engine.connect() as conn:
        integridad = [f[0] for f in conn.exec_driver_sql("PRAGMA integrity_check")]
        rotas = [tuple(f) for f in conn.exec_driver_sql("PRAGMA foreign_key_check")]
    return {
        "integridad": [] if integridad == ["ok"] else integridad,
        "referencias_rotas": rotas,
    }


def _migrar_quitar_usuarios():
    """La aplicación no tiene login (un solo equipo, una sola persona): la tabla
    'usuarios' quedó huérfana. Se borra si existe."""
    with engine.connect() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS usuarios")
        conn.commit()


def _migrar_quitar_columnas_reparto():
    """Quita de 'clientes' las columnas que venían del reparto por rutas de una
    aplicación anterior y que esta tienda nunca usó: departamento, centro_poblado,
    corregimiento, referencia. SQLite no permite DROP COLUMN aquí: se reconstruye
    la tabla conservando ids y el resto de columnas. Va la última."""
    with engine.connect() as conn:
        columnas = {f[1] for f in conn.exec_driver_sql("PRAGMA table_info(clientes)")}
        muertas = {"departamento", "centro_poblado", "corregimiento", "referencia"}
        if not (muertas & columnas):
            return
        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        conn.exec_driver_sql(
            """
            CREATE TABLE clientes_nueva (
                id INTEGER NOT NULL,
                tipo VARCHAR(7) NOT NULL,
                nombre VARCHAR(150) NOT NULL,
                tipo_documento VARCHAR(3),
                identificacion VARCHAR(30),
                telefono VARCHAR(30) NOT NULL,
                telefono_alterno VARCHAR(30),
                es_reparto BOOLEAN NOT NULL,
                es_tienda BOOLEAN NOT NULL DEFAULT 0,
                representante VARCHAR(150),
                correo VARCHAR(150),
                municipio VARCHAR(100),
                barrio VARCHAR(150),
                direccion VARCHAR(200),
                zona VARCHAR(100),
                notas VARCHAR(400),
                PRIMARY KEY (id),
                UNIQUE (identificacion)
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO clientes_nueva SELECT id, tipo, nombre, tipo_documento, "
            "identificacion, telefono, telefono_alterno, es_reparto, es_tienda, "
            "representante, correo, municipio, barrio, direccion, zona, notas "
            "FROM clientes"
        )
        conn.exec_driver_sql("DROP TABLE clientes")
        conn.exec_driver_sql("ALTER TABLE clientes_nueva RENAME TO clientes")
        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _migrar_clientes_notas():
    """Columna 'notas' del cliente. Va la última: las reconstrucciones de la
    tabla clientes (arriba) no la conocen y la borrarían."""
    with engine.connect() as conn:
        columnas = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(clientes)")}
        if "notas" not in columnas:
            conn.exec_driver_sql("ALTER TABLE clientes ADD COLUMN notas VARCHAR(400)")
            conn.commit()


def _migrar_columnas_nuevas():
    """create_all no altera tablas existentes; agrega columnas nuevas si faltan."""
    with engine.connect() as conn:
        columnas_deudas = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(deudas)")}
        if "venta_id" not in columnas_deudas:
            conn.exec_driver_sql("ALTER TABLE deudas ADD COLUMN venta_id INTEGER REFERENCES ventas(id)")
            conn.commit()

        if "monto_pagado" not in columnas_deudas:
            conn.exec_driver_sql("ALTER TABLE deudas ADD COLUMN monto_pagado FLOAT NOT NULL DEFAULT 0")
            # Las deudas ya marcadas PAGADA se dan por completamente abonadas: sin
            # esto, la pendiente calculada como cantidad*precio - monto_pagado les
            # mostraria el monto entero como si nunca se hubiera pagado.
            conn.exec_driver_sql(
                """
                UPDATE deudas SET monto_pagado = cantidad * precio_unitario
                WHERE estado = 'PAGADA'
                """
            )
            conn.commit()

        # Los recibos de abono del cliente comparten la serie de recibos.
        columnas_recibos = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(recibos)")}
        if "abono_cliente_id" not in columnas_recibos:
            conn.exec_driver_sql(
                "ALTER TABLE recibos ADD COLUMN abono_cliente_id INTEGER REFERENCES abonos_cliente(id)"
            )
            conn.commit()

        columnas_abonos_cliente = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(abonos_cliente)")
        }
        if "consecutivo" not in columnas_abonos_cliente:
            conn.exec_driver_sql("ALTER TABLE abonos_cliente ADD COLUMN consecutivo INTEGER")
            conn.commit()
        # SQLite no deja agregar UNIQUE con ALTER TABLE; va por indice.
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_abonos_cliente_consecutivo "
            "ON abonos_cliente (consecutivo)"
        )
        conn.commit()

        columnas_ventas = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(ventas)")}
        if "monto_efectivo" not in columnas_ventas:
            conn.exec_driver_sql("ALTER TABLE ventas ADD COLUMN monto_efectivo FLOAT NOT NULL DEFAULT 0")
            conn.exec_driver_sql("ALTER TABLE ventas ADD COLUMN monto_electronico FLOAT NOT NULL DEFAULT 0")
            # Ventas historicas 'contado' se dan por completamente pagadas en efectivo
            # (no se guardo el desglose real); las 'credito' quedan en 0, tal como ya
            # reflejan sus registros de Deuda existentes.
            conn.exec_driver_sql(
                """
                UPDATE ventas SET monto_efectivo = (
                    SELECT COALESCE(SUM(cantidad * precio_unitario), 0)
                    FROM venta_detalle WHERE venta_detalle.venta_id = ventas.id
                )
                WHERE tipo_pago = 'CONTADO'
                """
            )
            conn.commit()

        # Numero de factura. Va con UNIQUE por indice porque SQLite no permite
        # agregar una restriccion UNIQUE con ALTER TABLE.
        if "consecutivo" not in columnas_ventas:
            conn.exec_driver_sql("ALTER TABLE ventas ADD COLUMN consecutivo INTEGER NOT NULL DEFAULT 0")
            # Las ventas que ya existian toman su id, para no dejar varias en 0.
            conn.exec_driver_sql("UPDATE ventas SET consecutivo = id WHERE consecutivo = 0")
            conn.commit()
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_ventas_consecutivo ON ventas (consecutivo)"
        )

        # Las ventas que ya existian pasan al libro unico de recibos conservando su
        # numero. Va despues de crear ventas.consecutivo, que es de donde lo lee.
        conn.exec_driver_sql(
            """
            INSERT INTO recibos (numero, tipo, fecha, descripcion, venta_id)
            SELECT v.consecutivo, 'VENTA', v.fecha,
                   'Venta a ' || COALESCE(
                       (SELECT nombre FROM clientes WHERE clientes.id = v.cliente_id), 'cliente'),
                   v.id
            FROM ventas v
            WHERE v.consecutivo > 0
              AND NOT EXISTS (SELECT 1 FROM recibos r WHERE r.venta_id = v.id)
            """
        )
        conn.commit()

        columnas_productos = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(productos)")}
        if "codigo" not in columnas_productos:
            conn.exec_driver_sql("ALTER TABLE productos ADD COLUMN codigo VARCHAR(30) NOT NULL DEFAULT ''")
            # Los productos que ya existian no traen codigo: se les asigna 1001, 1002...
            # a partir del id para que la factura nunca salga con esa columna vacia.
            conn.exec_driver_sql("UPDATE productos SET codigo = 1000 + id WHERE codigo = ''")
            conn.commit()
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_productos_codigo ON productos (codigo)"
        )
        conn.commit()

        if "stock_minimo" not in columnas_productos:
            conn.exec_driver_sql(
                "ALTER TABLE productos ADD COLUMN stock_minimo INTEGER NOT NULL DEFAULT 15"
            )
            conn.commit()

        # El libro de movimientos arranca con un asiento de apertura por producto:
        # sin el, la suma de los movimientos no explicaria el stock que ya existe
        # y todo producto apareceria descuadrado desde el primer dia.
        pendientes = conn.exec_driver_sql(
            """
            SELECT p.id, p.stock FROM productos p
            WHERE p.stock <> 0
              AND NOT EXISTS (
                  SELECT 1 FROM movimientos_inventario m WHERE m.producto_id = p.id
              )
            """
        ).fetchall()
        if pendientes:
            ahora = datetime.now().isoformat(sep=" ", timespec="seconds")
            for producto_id, stock in pendientes:
                conn.exec_driver_sql(
                    """
                    INSERT INTO movimientos_inventario
                        (producto_id, tipo, cantidad, stock_resultante, fecha, motivo)
                    VALUES (?, 'AJUSTE', ?, ?, ?, ?)
                    """,
                    (
                        producto_id,
                        stock,
                        stock,
                        ahora,
                        "Saldo inicial al empezar a registrar los movimientos",
                    ),
                )
            conn.commit()

        # Un cliente puede ser otra tienda a la que se le lleva mercancia, no
        # solo un comprador normal. Los que ya existian quedan en False: nadie
        # dijo que lo fueran, y marcarlos a ojo inventaria una categoria que no
        # se sabe si aplica.
        columnas_clientes = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(clientes)")}
        if "es_tienda" not in columnas_clientes:
            conn.exec_driver_sql(
                "ALTER TABLE clientes ADD COLUMN es_tienda BOOLEAN NOT NULL DEFAULT 0"
            )
            conn.commit()


def _migrar_ventas_sin_vendedor():
    """La empresa tambien vende directo al cliente, sin vendedor de por medio.

    'ventas.empleado_id' y, en las deudas, 'empleado_id' y 'asignacion_detalle_id'
    eran NOT NULL. SQLite no permite quitar esa restriccion con ALTER TABLE, asi
    que se reconstruyen las dos tablas conservando los ids: 'venta_detalle',
    'deudas' y 'recibos' apuntan a 'ventas' y sus referencias deben seguir validas.
    """
    with engine.connect() as conn:
        definicion_ventas = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='ventas'"
        ).fetchone()
        # Si empleado_id ya admite nulos, la migracion no tiene nada que hacer.
        necesita_ventas = definicion_ventas is not None and (
            "empleado_id INTEGER NOT NULL" in definicion_ventas[0]
        )

        definicion_deudas = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='deudas'"
        ).fetchone()
        necesita_deudas = definicion_deudas is not None and (
            "empleado_id INTEGER NOT NULL" in definicion_deudas[0]
            or "asignacion_detalle_id INTEGER NOT NULL" in definicion_deudas[0]
        )

        if not necesita_ventas and not necesita_deudas:
            return

        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")

        if necesita_ventas:
            conn.exec_driver_sql(
                """
                CREATE TABLE ventas_nueva (
                    id INTEGER NOT NULL,
                    consecutivo INTEGER NOT NULL,
                    empleado_id INTEGER,
                    cliente_id INTEGER NOT NULL,
                    fecha DATETIME NOT NULL,
                    tipo_pago VARCHAR(7) NOT NULL,
                    monto_efectivo FLOAT NOT NULL DEFAULT 0,
                    monto_electronico FLOAT NOT NULL DEFAULT 0,
                    PRIMARY KEY (id),
                    UNIQUE (consecutivo),
                    FOREIGN KEY(empleado_id) REFERENCES empleados (id),
                    FOREIGN KEY(cliente_id) REFERENCES clientes (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO ventas_nueva SELECT id, consecutivo, empleado_id, cliente_id, "
                "fecha, tipo_pago, monto_efectivo, monto_electronico FROM ventas"
            )
            conn.exec_driver_sql("DROP TABLE ventas")
            conn.exec_driver_sql("ALTER TABLE ventas_nueva RENAME TO ventas")

        if necesita_deudas:
            conn.exec_driver_sql(
                """
                CREATE TABLE deudas_nueva (
                    id INTEGER NOT NULL,
                    cliente_id INTEGER NOT NULL,
                    empleado_id INTEGER,
                    producto_id INTEGER NOT NULL,
                    asignacion_detalle_id INTEGER,
                    venta_id INTEGER,
                    cantidad INTEGER NOT NULL,
                    precio_unitario FLOAT NOT NULL,
                    monto_pagado FLOAT NOT NULL DEFAULT 0,
                    fecha DATE NOT NULL,
                    estado VARCHAR(9) NOT NULL,
                    fecha_pago DATE,
                    PRIMARY KEY (id),
                    FOREIGN KEY(cliente_id) REFERENCES clientes (id),
                    FOREIGN KEY(empleado_id) REFERENCES empleados (id),
                    FOREIGN KEY(producto_id) REFERENCES productos (id),
                    FOREIGN KEY(asignacion_detalle_id) REFERENCES asignacion_detalle (id),
                    FOREIGN KEY(venta_id) REFERENCES ventas (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO deudas_nueva SELECT id, cliente_id, empleado_id, producto_id, "
                "asignacion_detalle_id, venta_id, cantidad, precio_unitario, monto_pagado, "
                "fecha, estado, fecha_pago FROM deudas"
            )
            conn.exec_driver_sql("DROP TABLE deudas")
            conn.exec_driver_sql("ALTER TABLE deudas_nueva RENAME TO deudas")

        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _migrar_clientes_ubicacion_opcional():
    """Un cliente de mostrador (la mayoria en una tienda de barrio) no tiene por
    que traer departamento/municipio/direccion para poder registrarlo: esos tres
    campos venian NOT NULL heredados del reparto por rutas, donde toda entrega
    necesitaba una direccion. SQLite no permite quitar NOT NULL con ALTER TABLE,
    asi que la tabla se reconstruye conservando ids para no romper las FK de
    ventas/deudas/abonos que apuntan a clientes."""
    with engine.connect() as conn:
        definicion = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='clientes'"
        ).fetchone()
        if definicion is None or "departamento VARCHAR(100) NOT NULL" not in definicion[0]:
            return

        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        conn.exec_driver_sql(
            """
            CREATE TABLE clientes_nueva (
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
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO clientes_nueva SELECT id, tipo, nombre, tipo_documento, identificacion, "
            "telefono, telefono_alterno, es_reparto, representante, correo, departamento, "
            "municipio, centro_poblado, corregimiento, barrio, direccion, referencia, zona_id "
            "FROM clientes"
        )
        conn.exec_driver_sql("DROP TABLE clientes")
        conn.exec_driver_sql("ALTER TABLE clientes_nueva RENAME TO clientes")
        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _migrar_asignaciones_sin_unique():
    """Bases antiguas tienen UNIQUE(empleado_id, periodo) en 'asignaciones', lo cual ya no aplica
    (un vendedor ahora puede tener varias asignaciones dentro del mismo mes: una por cada ciclo
    asignar -> vender -> cerrar ruta). SQLite no soporta DROP CONSTRAINT, asi que se reconstruye
    la tabla sin esa restriccion, conservando ids para no romper las FK de asignacion_detalle/cierre."""
    with engine.connect() as conn:
        definicion = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='asignaciones'"
        ).fetchone()
        if definicion is None or "uq_empleado_periodo" not in definicion[0]:
            return

        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        conn.exec_driver_sql(
            """
            CREATE TABLE asignaciones_nueva (
                id INTEGER NOT NULL,
                empleado_id INTEGER NOT NULL,
                periodo DATE NOT NULL,
                estado VARCHAR(7) NOT NULL,
                fecha_limite DATE,
                fecha_creacion DATETIME,
                PRIMARY KEY (id),
                FOREIGN KEY(empleado_id) REFERENCES empleados (id)
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO asignaciones_nueva "
            "SELECT id, empleado_id, periodo, estado, fecha_limite, fecha_creacion FROM asignaciones"
        )
        conn.exec_driver_sql("DROP TABLE asignaciones")
        conn.exec_driver_sql("ALTER TABLE asignaciones_nueva RENAME TO asignaciones")
        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _migrar_quitar_subsistema_vendedores():
    """Esta es una tienda de mostrador: la empresa vende directo, sin vendedores
    de ruta que carguen su propia mercancia. Ese subsistema (empleados,
    asignaciones, cierres, entregas de mercancia y de dinero) venia de una
    aplicacion anterior y aqui no aplica.

    Se borran las tablas completas (en este negocio nacen vacias) y se
    reconstruyen sin sus columnas las tablas nucleo que tenian una FK opcional
    hacia ellas: 'ventas', 'deudas', 'recibos', 'abonos_cliente' y
    'movimientos_inventario'. SQLite no permite DROP COLUMN con ALTER TABLE en
    estas versiones, asi que toca reconstruir conservando ids, igual que en
    las migraciones de arriba.
    """
    with engine.connect() as conn:
        tablas_vendedor = conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('empleados', 'asignaciones', 'asignacion_detalle', "
            "'asignacion_movimientos', 'entregas_mercancia', 'entregas_dinero', 'cierres')"
        ).fetchall()

        columnas_ventas = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(ventas)")}
        columnas_deudas = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(deudas)")}
        columnas_recibos = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(recibos)")}
        columnas_abonos = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(abonos_cliente)")}
        columnas_movs = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(movimientos_inventario)")
        }
        columnas_usuarios = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(usuarios)")
        }

        necesita_algo = (
            bool(tablas_vendedor)
            or "empleado_id" in columnas_ventas
            or "empleado_id" in columnas_deudas
            or "asignacion_id" in columnas_recibos
            or "empleado_id" in columnas_abonos
            or "asignacion_id" in columnas_movs
            or "empleado_id" in columnas_usuarios
        )
        if not necesita_algo:
            return

        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")

        if "empleado_id" in columnas_ventas or "asignacion_id" in columnas_ventas:
            conn.exec_driver_sql(
                """
                CREATE TABLE ventas_nueva (
                    id INTEGER NOT NULL,
                    consecutivo INTEGER NOT NULL,
                    cliente_id INTEGER NOT NULL,
                    fecha DATETIME NOT NULL,
                    tipo_pago VARCHAR(7) NOT NULL,
                    monto_efectivo FLOAT NOT NULL DEFAULT 0,
                    monto_electronico FLOAT NOT NULL DEFAULT 0,
                    PRIMARY KEY (id),
                    UNIQUE (consecutivo),
                    FOREIGN KEY(cliente_id) REFERENCES clientes (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO ventas_nueva SELECT id, consecutivo, cliente_id, "
                "fecha, tipo_pago, monto_efectivo, monto_electronico FROM ventas"
            )
            conn.exec_driver_sql("DROP TABLE ventas")
            conn.exec_driver_sql("ALTER TABLE ventas_nueva RENAME TO ventas")
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_ventas_consecutivo ON ventas (consecutivo)"
            )

        if "empleado_id" in columnas_deudas or "asignacion_detalle_id" in columnas_deudas:
            conn.exec_driver_sql(
                """
                CREATE TABLE deudas_nueva (
                    id INTEGER NOT NULL,
                    cliente_id INTEGER NOT NULL,
                    producto_id INTEGER NOT NULL,
                    venta_id INTEGER,
                    cantidad INTEGER NOT NULL,
                    precio_unitario FLOAT NOT NULL,
                    monto_pagado FLOAT NOT NULL DEFAULT 0,
                    fecha DATE NOT NULL,
                    estado VARCHAR(9) NOT NULL,
                    fecha_pago DATE,
                    PRIMARY KEY (id),
                    FOREIGN KEY(cliente_id) REFERENCES clientes (id),
                    FOREIGN KEY(producto_id) REFERENCES productos (id),
                    FOREIGN KEY(venta_id) REFERENCES ventas (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO deudas_nueva SELECT id, cliente_id, producto_id, "
                "venta_id, cantidad, precio_unitario, monto_pagado, "
                "fecha, estado, fecha_pago FROM deudas"
            )
            conn.exec_driver_sql("DROP TABLE deudas")
            conn.exec_driver_sql("ALTER TABLE deudas_nueva RENAME TO deudas")

        if (
            "asignacion_id" in columnas_recibos
            or "entrega_id" in columnas_recibos
            or "entrega_dinero_id" in columnas_recibos
        ):
            conn.exec_driver_sql(
                """
                CREATE TABLE recibos_nueva (
                    numero INTEGER NOT NULL,
                    tipo VARCHAR(13) NOT NULL,
                    fecha DATETIME NOT NULL,
                    descripcion VARCHAR(300) NOT NULL DEFAULT '',
                    venta_id INTEGER,
                    abono_cliente_id INTEGER,
                    PRIMARY KEY (numero),
                    FOREIGN KEY(venta_id) REFERENCES ventas (id),
                    FOREIGN KEY(abono_cliente_id) REFERENCES abonos_cliente (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO recibos_nueva SELECT numero, tipo, fecha, descripcion, "
                "venta_id, abono_cliente_id FROM recibos "
                "WHERE tipo IN ('VENTA', 'ABONO_CLIENTE')"
            )
            conn.exec_driver_sql("DROP TABLE recibos")
            conn.exec_driver_sql("ALTER TABLE recibos_nueva RENAME TO recibos")

        if "empleado_id" in columnas_abonos:
            conn.exec_driver_sql(
                """
                CREATE TABLE abonos_cliente_nueva (
                    id INTEGER NOT NULL,
                    cliente_id INTEGER NOT NULL,
                    venta_id INTEGER,
                    consecutivo INTEGER,
                    fecha DATETIME NOT NULL,
                    monto FLOAT NOT NULL,
                    observaciones VARCHAR(300),
                    PRIMARY KEY (id),
                    UNIQUE (consecutivo),
                    FOREIGN KEY(cliente_id) REFERENCES clientes (id),
                    FOREIGN KEY(venta_id) REFERENCES ventas (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO abonos_cliente_nueva SELECT id, cliente_id, venta_id, "
                "consecutivo, fecha, monto, observaciones FROM abonos_cliente"
            )
            conn.exec_driver_sql("DROP TABLE abonos_cliente")
            conn.exec_driver_sql("ALTER TABLE abonos_cliente_nueva RENAME TO abonos_cliente")
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_abonos_cliente_consecutivo "
                "ON abonos_cliente (consecutivo)"
            )

        if "asignacion_id" in columnas_movs:
            conn.exec_driver_sql(
                """
                CREATE TABLE movimientos_inventario_nueva (
                    id INTEGER NOT NULL,
                    producto_id INTEGER NOT NULL,
                    tipo VARCHAR(12) NOT NULL,
                    cantidad FLOAT NOT NULL,
                    stock_resultante FLOAT NOT NULL DEFAULT 0.0,
                    fecha DATETIME NOT NULL,
                    motivo VARCHAR(300),
                    PRIMARY KEY (id),
                    FOREIGN KEY(producto_id) REFERENCES productos (id)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO movimientos_inventario_nueva SELECT id, producto_id, tipo, "
                "cantidad, stock_resultante, fecha, motivo FROM movimientos_inventario "
                "WHERE tipo IN ('PRODUCCION', 'SALIDA_VENTA', 'AJUSTE')"
            )
            conn.exec_driver_sql("DROP TABLE movimientos_inventario")
            conn.exec_driver_sql(
                "ALTER TABLE movimientos_inventario_nueva RENAME TO movimientos_inventario"
            )

        if "empleado_id" in columnas_usuarios:
            conn.exec_driver_sql(
                """
                CREATE TABLE usuarios_nueva (
                    id INTEGER NOT NULL,
                    identificacion VARCHAR(30) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    rol VARCHAR(13) NOT NULL,
                    PRIMARY KEY (id),
                    UNIQUE (identificacion)
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO usuarios_nueva SELECT id, identificacion, password_hash, rol "
                "FROM usuarios"
            )
            conn.exec_driver_sql("DROP TABLE usuarios")
            conn.exec_driver_sql("ALTER TABLE usuarios_nueva RENAME TO usuarios")

        # Las tablas del subsistema de vendedores, en el orden que respeta sus FK
        # entre si (los hijos antes que los padres, aunque con las FK apagadas no
        # es estrictamente necesario, es mas facil de leer asi).
        for tabla in (
            "asignacion_movimientos",
            "asignacion_detalle",
            "entregas_dinero",
            "entregas_mercancia",
            "cierres",
            "asignaciones",
            "empleados",
        ):
            conn.exec_driver_sql(f"DROP TABLE IF EXISTS {tabla}")

        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _migrar_clientes_zona_texto():
    """La zona deja de ser un catalogo aparte (tabla 'zonas' + FK, con su propia
    pantalla de "Ubicaciones") y pasa a ser un campo de texto libre en el
    cliente, igual que el municipio o el barrio.

    Ese catalogo -- zonas, y el de 'ubicaciones' que las detallaba por
    departamento/municipio/barrio -- era del reparto por rutas de una aplicacion
    anterior, donde hacia falta para asignarle territorio a cada vendedor. Aqui
    no hay esa pantalla, asi que la unica zona que existia en la practica era la
    que el cliente ya traia escrita; se preserva ese nombre antes de tirar la tabla.
    """
    with engine.connect() as conn:
        columnas_clientes = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(clientes)")}
        if "zona_id" not in columnas_clientes:
            return

        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        conn.exec_driver_sql(
            """
            CREATE TABLE clientes_nueva (
                id INTEGER NOT NULL,
                tipo VARCHAR(7) NOT NULL,
                nombre VARCHAR(150) NOT NULL,
                tipo_documento VARCHAR(3) NOT NULL,
                identificacion VARCHAR(30) NOT NULL,
                telefono VARCHAR(30) NOT NULL,
                telefono_alterno VARCHAR(30),
                es_reparto BOOLEAN NOT NULL,
                es_tienda BOOLEAN NOT NULL DEFAULT 0,
                representante VARCHAR(150),
                correo VARCHAR(150),
                departamento VARCHAR(100),
                municipio VARCHAR(100),
                centro_poblado VARCHAR(150),
                corregimiento VARCHAR(150),
                barrio VARCHAR(150),
                direccion VARCHAR(200),
                referencia VARCHAR(200),
                zona VARCHAR(100),
                PRIMARY KEY (id),
                UNIQUE (identificacion)
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO clientes_nueva SELECT c.id, c.tipo, c.nombre, c.tipo_documento, "
            "c.identificacion, c.telefono, c.telefono_alterno, c.es_reparto, c.es_tienda, "
            "c.representante, c.correo, c.departamento, c.municipio, c.centro_poblado, "
            "c.corregimiento, c.barrio, c.direccion, c.referencia, z.nombre "
            "FROM clientes c LEFT JOIN zonas z ON z.id = c.zona_id"
        )
        conn.exec_driver_sql("DROP TABLE clientes")
        conn.exec_driver_sql("ALTER TABLE clientes_nueva RENAME TO clientes")

        # El catalogo entero se va con ella: nada mas lo usaba.
        conn.exec_driver_sql("DROP TABLE IF EXISTS ubicaciones")
        conn.exec_driver_sql("DROP TABLE IF EXISTS zonas")

        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _migrar_clientes_documento_opcional():
    """El documento del cliente pasa a ser OPCIONAL.

    En una tienda de barrio, de la mayoria de clientes solo se sabe el nombre y
    el telefono. 'tipo_documento' e 'identificacion' eran NOT NULL; SQLite no
    permite quitar esa restriccion con ALTER TABLE, asi que se reconstruye la
    tabla. El UNIQUE de 'identificacion' se conserva: en SQLite dos NULL no
    chocan, asi que pueden existir muchos clientes sin documento y a la vez
    seguir sin poder repetir uno que si tenga.
    """
    with engine.connect() as conn:
        definicion = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='clientes'"
        ).fetchone()
        if definicion is None or "identificacion VARCHAR(30) NOT NULL" not in definicion[0]:
            return

        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        conn.exec_driver_sql(
            """
            CREATE TABLE clientes_nueva (
                id INTEGER NOT NULL,
                tipo VARCHAR(7) NOT NULL,
                nombre VARCHAR(150) NOT NULL,
                tipo_documento VARCHAR(3),
                identificacion VARCHAR(30),
                telefono VARCHAR(30) NOT NULL,
                telefono_alterno VARCHAR(30),
                es_reparto BOOLEAN NOT NULL,
                es_tienda BOOLEAN NOT NULL DEFAULT 0,
                representante VARCHAR(150),
                correo VARCHAR(150),
                departamento VARCHAR(100),
                municipio VARCHAR(100),
                centro_poblado VARCHAR(150),
                corregimiento VARCHAR(150),
                barrio VARCHAR(150),
                direccion VARCHAR(200),
                referencia VARCHAR(200),
                zona VARCHAR(100),
                PRIMARY KEY (id),
                UNIQUE (identificacion)
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO clientes_nueva SELECT id, tipo, nombre, tipo_documento, "
            "identificacion, telefono, telefono_alterno, es_reparto, es_tienda, "
            "representante, correo, departamento, municipio, centro_poblado, "
            "corregimiento, barrio, direccion, referencia, zona FROM clientes"
        )
        conn.exec_driver_sql("DROP TABLE clientes")
        conn.exec_driver_sql("ALTER TABLE clientes_nueva RENAME TO clientes")
        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
