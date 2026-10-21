from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from config import EMPRESA
from database.db import SessionLocal
from models.categoria import Categoria
from models.producto import Producto, UNIDAD_BASE_POR_DEFECTO
from models.presentacion_producto import PresentacionProducto
from models.movimiento_inventario import MovimientoInventario, TipoMovimiento
from models.venta import VentaDetalle
from models.deuda import Deuda
from models.consecutivo import siguiente_numero_listado
from controllers.inventario_controller import registrar_movimiento
from utils.similitud import posibles_duplicados
from utils.codigo_barras_externo import buscar_producto_externo
from utils.numeros import LIMITE_CANTIDAD, a_numero, cantidad as _cantidad_valida, dinero

# Valor con el que arranca stock_minimo en los productos que no lo tengan fijado.
STOCK_MINIMO_POR_DEFECTO = 15


def _en_plural(cantidad: int, singular: str, plural: str) -> str:
    return f"{cantidad} {singular if cantidad == 1 else plural}"


def _productos_a_dict(productos: list[Producto]) -> list[dict]:
    return [
        {
            "id": p.id,
            "codigo": p.codigo,
            "codigo_barras": p.codigo_barras or "",
            "nombre": p.nombre,
            "categoria_id": p.categoria_id,
            "categoria": p.categoria.nombre if p.categoria else "",
            "precio": p.precio,
            "stock": p.stock,
            "stock_minimo": p.stock_minimo,
            "bajo_stock": p.stock < p.stock_minimo,
            "unidad_base": p.unidad_base,
            "unidad_texto": p.unidad_texto,
            "descripcion": p.descripcion,
            "presentaciones": [
                {
                    "id": pr.id,
                    "nombre": pr.nombre,
                    "factor": pr.factor,
                    "precio": pr.precio,
                    "es_predeterminada": pr.es_predeterminada,
                    "stock_equivalente": p.stock_en_presentacion(pr),
                }
                for pr in p.presentaciones
            ],
        }
        for p in productos
    ]


def _normalizar_presentaciones(presentaciones) -> tuple[list[dict], str | None]:
    """(presentaciones limpias, error). Mismo criterio al crear y al editar: el
    factor es cuantas unidades base trae (un factor negativo sumaria stock al
    vender) y el precio no puede ser negativo."""
    limpias = []
    for p in presentaciones or []:
        factor = a_numero(p.get("factor") or 1)
        if factor is None or factor <= 0 or factor > LIMITE_CANTIDAD:
            return [], "Cada presentación necesita un factor mayor a cero (cuántas unidades trae)."
        precio = dinero(p.get("precio") or 0)
        if precio is None:
            return [], "El precio de una presentación no es válido."
        limpias.append({
            "nombre": (p.get("nombre") or "").strip(),
            "factor": max(0.0001, factor),
            "precio": precio,
            "es_predeterminada": bool(p.get("es_predeterminada")),
        })
    return limpias, None


class ProductoController:
    def listar(self) -> list[Producto]:
        with SessionLocal() as session:
            return list(
                session.query(Producto)
                # categoria: joinedload (uno a uno, no multiplica filas).
                # presentaciones: selectinload -- una segunda consulta en lote,
                # en vez de un LEFT JOIN que devuelve una fila por presentacion
                # y obliga a SQLAlchemy a deduplicar miles de filas en Python.
                # Con un catalogo de miles de productos esa diferencia se nota
                # al abrir Inventario.
                .options(
                    joinedload(Producto.categoria),
                    selectinload(Producto.presentaciones),
                )
                .order_by(Producto.nombre)
                .all()
            )

    def listar_dict(self) -> list[dict]:
        """El catálogo entero como dicts. Consulta plana por columnas (no
        hidrata objetos ORM): con ~2.600 productos es unas 3 veces más rápido
        que `_productos_a_dict(self.listar())`, y es lo que se pide en cada
        entrada a Inventario y a Vender."""
        with SessionLocal() as session:
            categorias = dict(session.execute(select(Categoria.id, Categoria.nombre)).all())

            pres_por_producto: dict[int, list[dict]] = {}
            for pr in session.execute(select(
                PresentacionProducto.id, PresentacionProducto.producto_id,
                PresentacionProducto.nombre, PresentacionProducto.factor,
                PresentacionProducto.precio, PresentacionProducto.es_predeterminada,
            )).all():
                pres_por_producto.setdefault(pr.producto_id, []).append({
                    "id": pr.id, "nombre": pr.nombre, "factor": pr.factor,
                    "precio": pr.precio, "es_predeterminada": pr.es_predeterminada,
                    "_factor": pr.factor,
                })

            filas = session.execute(select(
                Producto.id, Producto.codigo, Producto.codigo_barras, Producto.nombre,
                Producto.categoria_id, Producto.precio, Producto.stock,
                Producto.stock_minimo, Producto.unidad_base,
            ).order_by(Producto.nombre)).all()

        salida = []
        for p in filas:
            presentaciones = pres_por_producto.get(p.id, [])
            for pr in presentaciones:
                f = pr.pop("_factor")
                pr["stock_equivalente"] = p.stock / f if f > 0 else 0.0
            salida.append({
                "id": p.id, "codigo": p.codigo, "codigo_barras": p.codigo_barras or "",
                "nombre": p.nombre, "categoria_id": p.categoria_id,
                "categoria": categorias.get(p.categoria_id, "") if p.categoria_id else "",
                "precio": p.precio, "stock": p.stock, "stock_minimo": p.stock_minimo,
                "bajo_stock": p.stock < p.stock_minimo,
                "unidad_base": p.unidad_base, "unidad_texto": p.unidad_base,
                "descripcion": p.nombre, "presentaciones": presentaciones,
            })
        return salida

    def a_dict(self, producto: Producto) -> dict:
        return _productos_a_dict([producto])[0]

    def obtener(self, producto_id: int) -> Producto | None:
        with SessionLocal() as session:
            return (
                session.query(Producto)
                .options(joinedload(Producto.categoria), joinedload(Producto.presentaciones))
                .filter(Producto.id == producto_id)
                .first()
            )

    def _codigo_libre(self, session, codigo: str, producto_id: int | None = None) -> bool:
        consulta = session.query(Producto).filter(func.lower(Producto.codigo) == codigo.lower())
        if producto_id is not None:
            consulta = consulta.filter(Producto.id != producto_id)
        return consulta.first() is None

    def siguiente_codigo(self) -> str:
        """El código numérico más alto + 1, con 5 cifras ("02601"). Para
        proponerlo al crear un producto; el usuario lo puede cambiar."""
        with SessionLocal() as session:
            maximo = 0
            for (codigo,) in session.query(Producto.codigo).all():
                digitos = "".join(c for c in (codigo or "") if c.isdigit())
                if digitos and (codigo or "").strip().isdigit():
                    maximo = max(maximo, int(digitos))
            siguiente = maximo + 1
            # por si el hueco ya estuviera ocupado por un código no numérico
            while not self._codigo_libre(session, f"{siguiente:05d}"):
                siguiente += 1
            return f"{siguiente:05d}"

    def _codigo_barras_libre(self, session, codigo_barras: str, producto_id: int | None = None) -> bool:
        consulta = session.query(Producto).filter(Producto.codigo_barras == codigo_barras)
        if producto_id is not None:
            consulta = consulta.filter(Producto.id != producto_id)
        return consulta.first() is None

    # ---------------------------------------------------------- busqueda

    def buscar_por_codigo_barras(self, codigo_barras: str) -> Producto | None:
        codigo_barras = (codigo_barras or "").strip()
        if not codigo_barras:
            return None
        with SessionLocal() as session:
            return (
                session.query(Producto)
                .options(joinedload(Producto.categoria), joinedload(Producto.presentaciones))
                .filter(Producto.codigo_barras == codigo_barras)
                .first()
            )

    def buscar_info_externa(self, codigo_barras: str) -> dict | None:
        """Autocompletar para un producto nuevo que no esta en el inventario.

        Solo se llama cuando ya se confirmo que el codigo NO existe localmente
        (ver buscar_por_codigo_barras). No garantiza respuesta: sin internet o
        sin match, devuelve None y el alta sigue siendo manual."""
        return buscar_producto_externo(codigo_barras)

    def sugerir_duplicados(self, nombre: str, excluir_id: int | None = None) -> list[dict]:
        """Productos cuyo nombre se parece sospechosamente al que se va a guardar.

        No es la validacion de codigo de barras (esa es exacta): es la red para
        el error de tipeo, ej. 'Alcohol antiseptico 1L' escrito dos veces distinto.
        """
        nombre = (nombre or "").strip()
        if not nombre:
            return []
        with SessionLocal() as session:
            candidatos = session.query(Producto).all()
            if excluir_id is not None:
                candidatos = [c for c in candidatos if c.id != excluir_id]
            parecidos = posibles_duplicados(nombre, candidatos)
            return [{"id": p.id, "nombre": p.nombre, "codigo": p.codigo} for p in parecidos]

    # ---------------------------------------------------------- alta / edicion

    def crear(
        self,
        codigo: str,
        nombre: str,
        precio: float,
        stock: float,
        unidad_base: str,
        stock_minimo: float = STOCK_MINIMO_POR_DEFECTO,
        categoria_id: int | None = None,
        codigo_barras: str | None = None,
        presentaciones: list[dict] | None = None,
    ) -> dict:
        codigo = codigo.strip()
        nombre = nombre.strip()
        codigo_barras = (codigo_barras or "").strip() or None
        if not nombre:
            return {"ok": False, "error": "El nombre del producto es obligatorio."}
        precio = dinero(precio)
        if precio is None:
            return {"ok": False, "error": "El precio tiene que ser un número válido (no negativo)."}
        stock = _cantidad_valida(stock)
        if stock is None:
            return {"ok": False, "error": "El stock inicial tiene que ser un número válido (no negativo)."}
        stock_minimo = _cantidad_valida(stock_minimo)
        if stock_minimo is None:
            return {"ok": False, "error": "El stock mínimo tiene que ser un número válido (no negativo)."}
        presentaciones, error = _normalizar_presentaciones(presentaciones)
        if error:
            return {"ok": False, "error": error}
        if not codigo:
            # sin código: se asigna el siguiente de la serie (00001, 00002…)
            codigo = self.siguiente_codigo()

        with SessionLocal() as session:
            if not self._codigo_libre(session, codigo):
                return {"ok": False, "error": f"Ya existe un producto con el código {codigo}."}
            if codigo_barras and not self._codigo_barras_libre(session, codigo_barras):
                return {
                    "ok": False,
                    "error": "Ya existe un producto con ese código de barras.",
                }

            producto = Producto(
                codigo=codigo,
                codigo_barras=codigo_barras,
                nombre=nombre,
                precio=precio,
                stock=0.0,  # entra por el libro de movimientos, no de una asignacion directa
                stock_minimo=stock_minimo,
                unidad_base=(unidad_base or "").strip() or UNIDAD_BASE_POR_DEFECTO,
                categoria_id=categoria_id,
            )
            for p in presentaciones:
                producto.presentaciones.append(PresentacionProducto(**p))
            session.add(producto)
            session.flush()

            # El stock inicial tambien deja rastro: si entrara directo, la suma de
            # los movimientos ya no explicaria el stock desde el primer dia.
            if stock > 0:
                registrar_movimiento(
                    session,
                    producto,
                    TipoMovimiento.PRODUCCION,
                    stock,
                    "Stock inicial al crear el producto",
                )

            session.commit()
            return {"ok": True, "id": producto.id}

    def editar(
        self,
        producto_id: int,
        codigo: str,
        nombre: str,
        precio: float,
        unidad_base: str,
        stock_minimo: float = STOCK_MINIMO_POR_DEFECTO,
        categoria_id: int | None = None,
        codigo_barras: str | None = None,
        presentaciones: list[dict] | None = None,
    ) -> dict:
        """El stock no se edita aqui a proposito: se mueve con una produccion o un
        ajuste, para que siempre quede dicho de donde salio la diferencia."""
        codigo = codigo.strip()
        nombre = nombre.strip()
        codigo_barras = (codigo_barras or "").strip() or None
        if not codigo:
            return {"ok": False, "error": "El código del producto es obligatorio."}
        if not nombre:
            return {"ok": False, "error": "El nombre del producto es obligatorio."}
        precio = dinero(precio)
        if precio is None:
            return {"ok": False, "error": "El precio tiene que ser un número válido (no negativo)."}
        stock_minimo = _cantidad_valida(stock_minimo)
        if stock_minimo is None:
            return {"ok": False, "error": "El stock mínimo tiene que ser un número válido (no negativo)."}
        if presentaciones is not None:
            presentaciones, error = _normalizar_presentaciones(presentaciones)
            if error:
                return {"ok": False, "error": error}

        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return {"ok": False, "error": "No se encontró el producto."}
            if not self._codigo_libre(session, codigo, producto_id):
                return {"ok": False, "error": f"Ya existe un producto con el código {codigo}."}
            if codigo_barras and not self._codigo_barras_libre(session, codigo_barras, producto_id):
                return {
                    "ok": False,
                    "error": "Ya existe un producto con ese código de barras.",
                }

            producto.codigo = codigo
            producto.codigo_barras = codigo_barras
            producto.nombre = nombre
            producto.precio = precio
            producto.stock_minimo = stock_minimo
            producto.unidad_base = (unidad_base or "").strip() or UNIDAD_BASE_POR_DEFECTO
            producto.categoria_id = categoria_id

            if presentaciones is not None:
                self._actualizar_presentaciones(session, producto, presentaciones)

            session.commit()
            return {"ok": True, "id": producto.id}

    @staticmethod
    def _actualizar_presentaciones(session, producto: Producto, nuevas: list[dict]) -> None:
        """Deja las presentaciones del producto como dice `nuevas`, SIN borrar y recrear
        las que siguen existiendo.

        La pantalla reenvia la lista completa (sin ids) en cada edicion. Borrarla y
        volver a crearla chocaba con las facturas que ya vendieron por esa presentacion
        (venta_detalle.presentacion_id es una clave foranea): no se podia ni cambiar el
        nombre de un producto vendido por canastilla. Por eso: la que coincide por
        nombre se actualiza (conserva su id), la nueva se agrega y a la que se quita se
        le suelta la referencia en las ventas viejas, que ya guardan una copia del nombre
        y del factor para seguir explicandose."""
        por_nombre: dict[str, PresentacionProducto] = {}
        for existente in producto.presentaciones:
            por_nombre.setdefault(existente.nombre.strip().lower(), existente)

        usadas: set[int] = set()
        for datos in nuevas:
            clave = datos["nombre"].strip().lower()
            actual = por_nombre.get(clave)
            if actual is not None and actual.id not in usadas:
                actual.nombre = datos["nombre"]
                actual.factor = datos["factor"]
                actual.precio = datos["precio"]
                actual.es_predeterminada = datos["es_predeterminada"]
                usadas.add(actual.id)
            else:
                producto.presentaciones.append(PresentacionProducto(**datos))

        for existente in list(producto.presentaciones):
            if existente.id is not None and existente.id not in usadas:
                session.query(VentaDetalle).filter(
                    VentaDetalle.presentacion_id == existente.id
                ).update({VentaDetalle.presentacion_id: None}, synchronize_session=False)
                producto.presentaciones.remove(existente)

    def eliminar(self, producto_id: int) -> dict:
        """No deja borrar un producto que ya se vendio o que tiene deuda
        encima: el detalle de esa factura/deuda quedaria apuntando a un
        producto inexistente. El libro de movimientos de inventario (ajustes,
        saldo inicial) no cuenta como motivo para bloquear: es historial
        interno del producto, no un documento entregado a nadie, asi que se
        borra junto con el en vez de dejar la eliminacion reventar con un
        error de base de datos.
        """
        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return {"ok": True}

            ventas = (
                session.query(func.count(VentaDetalle.id))
                .filter(VentaDetalle.producto_id == producto_id)
                .scalar()
            )
            deudas = (
                session.query(func.count(Deuda.id))
                .filter(Deuda.producto_id == producto_id)
                .scalar()
            )

            motivos = []
            if ventas:
                motivos.append(_en_plural(ventas, "venta registrada", "ventas registradas"))
            if deudas:
                motivos.append(_en_plural(deudas, "deuda", "deudas"))

            if motivos:
                return {
                    "ok": False,
                    "titulo": f"No se puede eliminar {producto.nombre}",
                    "error": "Tiene movimientos registrados y borrarlo dejaría "
                             "sin producto a las facturas que ya se emitieron.",
                    "detalles": motivos,
                }

            session.query(MovimientoInventario).filter(
                MovimientoInventario.producto_id == producto_id
            ).delete()
            session.delete(producto)
            session.commit()
            return {"ok": True}

    # ---------------------------------------------------------- consultas

    def productos_bajo_stock(self) -> list[Producto]:
        with SessionLocal() as session:
            return list(
                session.query(Producto)
                .filter(Producto.stock < Producto.stock_minimo)
                .order_by(Producto.stock)
                .all()
            )

    def valor_total_inventario(self) -> float:
        with SessionLocal() as session:
            productos = session.query(Producto).all()
            return sum(p.precio * p.stock for p in productos)

    def datos_listado(self) -> dict:
        """Cabecera del listado de inventario imprimible: numero, membrete y fecha.

        Mismo patron que ClienteController.datos_listado: las filas las arma la
        pantalla (que sabe con que filtro se esta mirando), esto solo numera
        y le pone fecha al papel."""
        with SessionLocal() as session:
            numero = siguiente_numero_listado(session)
            session.commit()

        hoy = date.today()
        return {
            "ok": True,
            "empresa": EMPRESA,
            "titulo": "LISTADO DE INVENTARIO",
            "consecutivo": f"{numero:04d}",
            "fecha": {
                "dia": f"{hoy.day:02d}",
                "mes": f"{hoy.month:02d}",
                "anio": str(hoy.year),
            },
        }
