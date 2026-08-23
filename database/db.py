from datetime import datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config import DATABASE_URL

engine = create_engine(DATABASE_URL)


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
    import models.zona  # noqa: F401
    import models.ubicacion  # noqa: F401
    import models.cliente  # noqa: F401
    import models.empleado  # noqa: F401
    import models.asignacion  # noqa: F401
    import models.asignacion_detalle  # noqa: F401
    import models.deuda  # noqa: F401
    import models.venta  # noqa: F401
    import models.cierre  # noqa: F401
    import models.usuario  # noqa: F401
    import models.historial  # noqa: F401
    import models.entrega_dinero  # noqa: F401
    import models.asignacion_movimiento  # noqa: F401
    import models.entrega_mercancia  # noqa: F401
    import models.consecutivo  # noqa: F401
    import models.recibo  # noqa: F401
    import models.movimiento_inventario  # noqa: F401
    import models.abono_cliente  # noqa: F401
    import models.configuracion  # noqa: F401
    import models.notificacion_stock  # noqa: F401

    Base.metadata.create_all(engine)
    _migrar_columnas_nuevas()
    _migrar_asignaciones_sin_unique()
    _migrar_ventas_sin_vendedor()
    _migrar_clientes_ubicacion_opcional()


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

        columnas_detalle = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(asignacion_detalle)")}
        # Devoluciones a mitad de ciclo. Arranca en 0 para todos: hasta ahora la
        # mercancia solo podia volver al inventario pasando por el cierre.
        if "cantidad_devuelta" not in columnas_detalle:
            conn.exec_driver_sql(
                "ALTER TABLE asignacion_detalle ADD COLUMN cantidad_devuelta INTEGER NOT NULL DEFAULT 0"
            )
            conn.commit()

        if "sobrante_resuelto" not in columnas_detalle:
            conn.exec_driver_sql(
                "ALTER TABLE asignacion_detalle ADD COLUMN sobrante_resuelto BOOLEAN NOT NULL DEFAULT 0"
            )
            conn.commit()

        # Precio al que el vendedor recibio la mercancia. Antes se leia de productos.precio,
        # lo que hacia que cambiar una lista de precios moviera deudas ya contraidas.
        if "precio_unitario" not in columnas_detalle:
            conn.exec_driver_sql(
                "ALTER TABLE asignacion_detalle ADD COLUMN precio_unitario FLOAT NOT NULL DEFAULT 0"
            )
            # Las asignaciones anteriores nunca lo guardaron: se rellena con el precio
            # actual del producto, que es la unica aproximacion disponible.
            conn.exec_driver_sql(
                """
                UPDATE asignacion_detalle SET precio_unitario = COALESCE(
                    (SELECT precio FROM productos WHERE productos.id = asignacion_detalle.producto_id), 0
                )
                WHERE precio_unitario = 0
                """
            )
            conn.commit()

        # Numero del recibo de entrega de mercancia. Va con indice unico aparte
        # porque SQLite no permite agregar una restriccion UNIQUE con ALTER TABLE.
        columnas_asignaciones = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(asignaciones)")
        }
        if "consecutivo" not in columnas_asignaciones:
            conn.exec_driver_sql("ALTER TABLE asignaciones ADD COLUMN consecutivo INTEGER")
            conn.commit()
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_asignaciones_consecutivo "
            "ON asignaciones (consecutivo)"
        )

        columnas_movimientos = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(asignacion_movimientos)")
        }
        if "precio_unitario" not in columnas_movimientos:
            conn.exec_driver_sql(
                "ALTER TABLE asignacion_movimientos ADD COLUMN precio_unitario FLOAT NOT NULL DEFAULT 0"
            )
            conn.exec_driver_sql(
                """
                UPDATE asignacion_movimientos SET precio_unitario = COALESCE(
                    (SELECT precio FROM productos WHERE productos.id = asignacion_movimientos.producto_id), 0
                )
                WHERE precio_unitario = 0
                """
            )
            conn.commit()

        # Cada salida de mercancia pasa a ser un documento con su propio numero.
        # Antes el recibo numeraba la asignacion entera y salia acumulado, lo que
        # obligaba a entregar un papel que repetia lo de los dias anteriores.
        if "entrega_id" not in columnas_movimientos:
            conn.exec_driver_sql(
                "ALTER TABLE asignacion_movimientos "
                "ADD COLUMN entrega_id INTEGER REFERENCES entregas_mercancia(id)"
            )
            conn.commit()

        # Los movimientos que ya existian se reparten en entregas por fecha: todos
        # los de una misma llamada se guardaron con el mismo instante, asi que esa
        # marca reconstruye exactamente lo que salio junto cada vez.
        conn.exec_driver_sql(
            """
            INSERT INTO entregas_mercancia (asignacion_id, fecha)
            SELECT DISTINCT m.asignacion_id, m.fecha
            FROM asignacion_movimientos m
            WHERE m.entrega_id IS NULL
              AND NOT EXISTS (
                  SELECT 1 FROM entregas_mercancia e
                  WHERE e.asignacion_id = m.asignacion_id AND e.fecha = m.fecha
              )
            """
        )
        conn.exec_driver_sql(
            """
            UPDATE asignacion_movimientos SET entrega_id = (
                SELECT e.id FROM entregas_mercancia e
                WHERE e.asignacion_id = asignacion_movimientos.asignacion_id
                  AND e.fecha = asignacion_movimientos.fecha
            )
            WHERE entrega_id IS NULL
            """
        )
        conn.commit()

        # El vendedor abona contra la factura de entrega que firmo, no contra el
        # saldo del mes. Los abonos anteriores se quedan sin factura: se hicieron
        # contra el ciclo completo y asi deben seguir leyendose.
        columnas_dinero = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(entregas_dinero)")
        }
        if "entrega_id" not in columnas_dinero:
            conn.exec_driver_sql(
                "ALTER TABLE entregas_dinero "
                "ADD COLUMN entrega_id INTEGER REFERENCES entregas_mercancia(id)"
            )
            conn.commit()

        # Los recibos de entrega anteriores numeraban la asignacion entera; los
        # nuevos numeran una entrega. Conviven, y por eso la columna admite nulos.
        columnas_recibos = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(recibos)")}
        if "entrega_id" not in columnas_recibos:
            conn.exec_driver_sql(
                "ALTER TABLE recibos ADD COLUMN entrega_id INTEGER REFERENCES entregas_mercancia(id)"
            )
            conn.commit()

        # Los abonos tambien se entregan en papel: el del cliente que paga su
        # fiado y el del vendedor que trae plata. Comparten la serie de recibos.
        if "abono_cliente_id" not in columnas_recibos:
            conn.exec_driver_sql(
                "ALTER TABLE recibos ADD COLUMN abono_cliente_id INTEGER REFERENCES abonos_cliente(id)"
            )
            conn.exec_driver_sql(
                "ALTER TABLE recibos ADD COLUMN entrega_dinero_id INTEGER REFERENCES entregas_dinero(id)"
            )
            conn.commit()

        for tabla in ("abonos_cliente", "entregas_dinero"):
            columnas = {fila[1] for fila in conn.exec_driver_sql(f"PRAGMA table_info({tabla})")}
            if "consecutivo" not in columnas:
                conn.exec_driver_sql(f"ALTER TABLE {tabla} ADD COLUMN consecutivo INTEGER")
                conn.commit()
            # SQLite no deja agregar UNIQUE con ALTER TABLE; va por indice.
            conn.exec_driver_sql(
                f"CREATE UNIQUE INDEX IF NOT EXISTS ix_{tabla}_consecutivo ON {tabla} (consecutivo)"
            )
        conn.commit()

        # La ubicacion pasa a pertenecer a una zona: es asi como la empresa
        # reparte el territorio entre sus vendedores. Las que ya estaban quedan
        # sin zona; repartirlas a ojo seria inventar cobertura que nadie definio.
        columnas_ubicaciones = {
            fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(ubicaciones)")
        }
        if "zona_id" not in columnas_ubicaciones:
            conn.exec_driver_sql(
                "ALTER TABLE ubicaciones ADD COLUMN zona_id INTEGER REFERENCES zonas(id)"
            )
            conn.commit()

        columnas_ventas = {fila[1] for fila in conn.exec_driver_sql("PRAGMA table_info(ventas)")}
        # De que mercancia salio cada venta. Las que ya existen se rellenan por
        # vendedor y periodo, que es la unica pista que quedo: alcanza porque hasta
        # ahora una venta solo podia cargarse contra un ciclo de su propio mes.
        # Si un vendedor tuviera dos ciclos en el mismo mes se toma el mas antiguo,
        # que es donde estaba la mercancia cuando esas ventas se registraron.
        if "asignacion_id" not in columnas_ventas:
            conn.exec_driver_sql(
                "ALTER TABLE ventas ADD COLUMN asignacion_id INTEGER REFERENCES asignaciones(id)"
            )
            conn.exec_driver_sql(
                """
                UPDATE ventas SET asignacion_id = (
                    SELECT MIN(a.id) FROM asignaciones a
                    WHERE a.empleado_id = ventas.empleado_id
                      AND a.periodo = date(ventas.fecha, 'start of month')
                )
                WHERE empleado_id IS NOT NULL
                """
            )
            conn.commit()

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
