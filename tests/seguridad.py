"""Seguridad y privacidad de lo que DM guarda y escribe en disco.

    venv\\Scripts\\python tests\\seguridad.py

DM es local y de un solo usuario, asi que aqui no hay autenticacion que probar: lo que se
comprueba es que los textos raros no rompan nada ni se interpreten como instrucciones,
que no queden datos de clientes tirados en disco y que los errores no los repitan.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

import _arnes as arnes
from _arnes import arrancar_base, revisar


# ============================================================ X1
def escenario_x1():
    """Los PDF temporales viven en una carpeta privada con nombres seguros y se borran."""
    from utils import temporales

    carpeta = temporales.carpeta()
    revisar(carpeta.exists() and carpeta.name.startswith("DM_privado_"), f"hay una carpeta privada propia ({carpeta.name})")
    revisar(temporales.carpeta() == carpeta, "y es la misma durante toda la ejecucion")

    for nombre in ("DM_Factura_0001", "../../Windows/system32/x", "a/b\\c:d*?<>|e", "", "   ", "ñandú café", "x" * 500):
        ruta = Path(temporales.ruta_pdf(nombre))
        revisar(ruta.parent == carpeta and ruta.suffix == ".pdf" and len(ruta.name) <= 90 and ".." not in ruta.name
                and not any(ch in ruta.name for ch in '/\\:*?<>|"'),
                f"el nombre {nombre[:25]!r} se convierte en un archivo seguro dentro de la carpeta ({ruta.name[:40]})")

    archivo = Path(temporales.ruta_pdf("prueba"))
    archivo.write_bytes(b"%PDF datos del cliente")
    temporales.limpiar()
    revisar(not archivo.exists() and not carpeta.exists(), "al limpiar se borra la carpeta con todo lo que tenia")
    revisar(temporales.carpeta().exists() and temporales.carpeta() != carpeta, "y se puede volver a usar (carpeta nueva)")
    temporales.limpiar()


# ============================================================ X2
def escenario_x2():
    """Se barren los PDF que dejaron versiones anteriores, y solo esos."""
    from utils import temporales

    falsa = Path(os.environ["DM_DATA_DIR"]) / "TEMP"
    falsa.mkdir()
    real = tempfile.gettempdir
    tempfile.gettempdir = lambda: str(falsa)
    try:
        viejo = falsa / "DM_Factura_0001.pdf"
        reciente = falsa / "DM_Factura_0002.pdf"
        ajeno = falsa / "informe.pdf"
        otro_dm = falsa / "DM_notas.txt"
        for f in (viejo, reciente, ajeno, otro_dm):
            f.write_bytes(b"x")
        hace_dos_horas = time.time() - 7200
        os.utime(viejo, (hace_dos_horas, hace_dos_horas))
        os.utime(ajeno, (hace_dos_horas, hace_dos_horas))
        os.utime(otro_dm, (hace_dos_horas, hace_dos_horas))

        n = temporales.barrer_restos_antiguos()
        revisar(n == 1 and not viejo.exists(), f"se borra el DM_*.pdf viejo ({n})")
        revisar(reciente.exists(), "no se toca uno de hace un momento (puede estar en uso)")
        revisar(ajeno.exists() and otro_dm.exists(), "ni archivos que no son PDF de DM")
        revisar(temporales.barrer_restos_antiguos() == 0, "y repetir no borra nada mas")
    finally:
        tempfile.gettempdir = real


# ============================================================ X3
def escenario_x3():
    """Texto con comillas, SQL, rutas y control: se guarda tal cual y no rompe nada."""
    arrancar_base()
    import sqlite3

    from config import DB_PATH
    from controllers.caja_controller import CajaController
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.pedido_controller import PedidoController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    raros = ["'; DROP TABLE clientes; --", '" OR "1"="1', "Robert'); DROP TABLE productos;--",
             "%_\\", "..\\..\\x", "línea1\nlínea2\ttab", "‮evil‬", "\x00nul", "😀 emoji", "<script>alert(1)</script>"]
    antes = {f[0] for f in sqlite3.connect(DB_PATH).execute("SELECT name FROM sqlite_master WHERE type='table'")}

    pc, cc, cj = ProductoController(), ClienteController(), CajaController()
    for i, texto in enumerate(raros):
        p = pc.crear(f"R{i}", f"Prod {texto}", 100, 10, "unidad", 1, None, None, [])
        c = cc.crear({"nombre": f"Cli {texto}", "telefono": "300", "notas": texto})
        a = cj.registrar("entra", 100, texto)
        revisar(p.get("ok") and c.get("ok") and a.get("ok"), f"el texto #{i} se acepta en producto, cliente y caja ({p.get('error', c.get('error', a.get('error', '')))})")
    nombres = [p["nombre"] for p in pc.listar_dict()]
    revisar(all(f"Prod {t}" in nombres for t in raros), "y se guarda exactamente igual, sin interpretarse")
    revisar(pc.buscar_por_codigo_barras("' OR '1'='1") is None and pc.buscar_por_codigo_barras("1; DROP TABLE x") is None,
            "buscar por un codigo de barras con SQL no encuentra nada ni rompe")

    cli = next(c for c in cc.listar() if "DROP TABLE clientes" in c.nombre).id
    pid = pc.listar_dict()[0]["id"]
    v = VentaController().crear_venta_directa(cli, 0, 0, [{"producto_id": pid, "cantidad": 1, "precio_unitario": 100, "factor_presentacion": 1}])
    g = DeudaController().listar_deudas_por_cliente(cli)[0]["id"]
    revisar(DeudaController().registrar_abono(cli, g, 50, "'; DELETE FROM deudas; --").get("ok"), "las observaciones de un abono con SQL se guardan como texto")
    revisar(PedidoController().crear("negocio", "'; DROP TABLE pedidos;--", "detalle").get("ok"), "y un pedido")
    despues = {f[0] for f in sqlite3.connect(DB_PATH).execute("SELECT name FROM sqlite_master WHERE type='table'")}
    revisar(antes == despues, "ninguna tabla desaparecio")
    revisar(len(DeudaController().listar_deudas_por_cliente(cli)) == 1 and v.get("ok"), "y la deuda sigue ahi")


# ============================================================ X4
def escenario_x4():
    """Los mensajes de error no repiten los datos de las personas."""
    arrancar_base()
    from sqlalchemy.exc import IntegrityError

    from controllers.cliente_controller import ClienteController
    from database.db import SessionLocal
    from models.cliente import Cliente, TipoCliente

    cc = ClienteController()
    cc.crear({"nombre": "Doña Secreta Pérez", "telefono": "3109998877", "identificacion": "55512345"})
    with SessionLocal() as s:
        s.add(Cliente(tipo=TipoCliente.NATURAL, nombre="Otra Persona Gómez", telefono="3224445566",
                      identificacion="55512345", es_reparto=False))
        try:
            s.commit()
            revisar(False, "el documento repetido debia fallar")
        except IntegrityError as e:
            mensaje = str(e)
            revisar("3224445566" not in mensaje and "Otra Persona" not in mensaje and "55512345" not in mensaje,
                    f"el texto del error NO incluye nombre, telefono ni documento ({mensaje[:90]!r})")
            revisar("UNIQUE" in mensaje or "unique" in mensaje, "pero si dice que es un duplicado (sirve para diagnosticar)")


def escenario_x5():
    """Un cierre fatal (fallo nativo, sin excepcion de Python) deja su traza en fallo_nativo.log."""
    import subprocess

    carpeta = Path(os.environ["DM_DATA_DIR"])
    destino = carpeta / "fallo_nativo.log"
    destino.unlink(missing_ok=True)
    codigo = chr(10).join([
        "import sys, ctypes",
        f"sys.path.insert(0, {str(arnes.RAIZ)!r})",
        "from utils import registro",
        "registro.instalar_captura_de_errores()",
        "def funcion_que_se_cae():",
        "    ctypes.string_at(0)              # leer la direccion 0: un fallo nativo de verdad",
        "funcion_que_se_cae()",
    ])
    r = subprocess.run([sys.executable, "-c", codigo], env=dict(os.environ), capture_output=True, text=True, check=False)
    revisar(r.returncode != 0, f"el proceso murio por el fallo nativo (codigo {r.returncode})")
    texto = destino.read_text(encoding="utf-8", errors="replace") if destino.exists() else ""
    revisar("fatal" in texto.lower(), f"queda el aviso del fallo en fallo_nativo.log ({texto[:60]!r})")
    revisar("funcion_que_se_cae" in texto, "y la traza dice en que funcion de Python ocurrio")


ESCENARIOS = {
    "x1": ("X1  PDF temporales en carpeta privada", escenario_x1),
    "x2": ("X2  Barrido de PDF de versiones anteriores", escenario_x2),
    "x3": ("X3  Texto con SQL, comillas y caracteres raros", escenario_x3),
    "x4": ("X4  Los errores no repiten datos personales", escenario_x4),
    "x5": ("X5  Los fallos nativos dejan traza", escenario_x5),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "SEGURIDAD - privacidad y entradas hostiles")
