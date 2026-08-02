"""Guarda las credenciales de inicio de sesion cifradas con DPAPI de Windows.

DPAPI ata el cifrado a la cuenta de Windows del usuario actual: el archivo
resultante solo puede descifrarse en esta misma maquina y con esta misma
cuenta, por lo que la contraseña nunca queda en texto plano en disco.
"""

import base64
import ctypes
import json

from config import DATA_DIR

CREDENCIALES_PATH = DATA_DIR / "credenciales.json"


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _crear_blob(data: bytes):
    buffer = ctypes.create_string_buffer(data, len(data))
    blob = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    return blob, buffer  # se retorna el buffer para mantenerlo vivo mientras se usa el blob


def _proteger(data: bytes) -> bytes:
    entrada, _buffer = _crear_blob(data)
    salida = _DataBlob()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(entrada), None, None, None, None, 0, ctypes.byref(salida)
    )
    if not ok:
        raise OSError("No se pudo cifrar la información con DPAPI")
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(salida.pbData)


def _desproteger(data: bytes) -> bytes:
    entrada, _buffer = _crear_blob(data)
    salida = _DataBlob()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(entrada), None, None, None, None, 0, ctypes.byref(salida)
    )
    if not ok:
        raise OSError("No se pudo descifrar la información protegida")
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(salida.pbData)


def guardar_credenciales(identificacion: str, password: str) -> None:
    protegido = _proteger(password.encode("utf-8"))
    datos = {
        "identificacion": identificacion,
        "password_protegido": base64.b64encode(protegido).decode("ascii"),
    }
    CREDENCIALES_PATH.write_text(json.dumps(datos), encoding="utf-8")


def cargar_credenciales() -> dict | None:
    if not CREDENCIALES_PATH.exists():
        return None
    try:
        datos = json.loads(CREDENCIALES_PATH.read_text(encoding="utf-8"))
        protegido = base64.b64decode(datos["password_protegido"])
        password = _desproteger(protegido).decode("utf-8")
        return {"identificacion": datos["identificacion"], "password": password}
    except Exception:
        return None


def borrar_credenciales() -> None:
    CREDENCIALES_PATH.unlink(missing_ok=True)
