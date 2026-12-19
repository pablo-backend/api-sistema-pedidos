"""Convierte en administrador a un usuario ya registrado.

Uso: python -m app.hacer_admin correo@ejemplo.com
"""

import sys

from .base_datos import conectar, crear_tablas


def hacer_admin(correo):
    crear_tablas()
    conexion = conectar()
    try:
        cursor = conexion.execute(
            "UPDATE usuarios SET es_admin = 1 WHERE correo = ?",
            (correo.strip().lower(),),
        )
        return cursor.rowcount == 1
    finally:
        conexion.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m app.hacer_admin correo@ejemplo.com")
    if not hacer_admin(sys.argv[1]):
        sys.exit("No hay ningún usuario con ese correo. Regístralo primero.")
    print("Listo: el usuario ahora es administrador.")
