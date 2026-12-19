"""Contraseñas, tokens de sesión y permisos."""

import hashlib
import hmac
import secrets
import sqlite3
import time
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .base_datos import obtener_conexion

DURACION_SESION = 8 * 60 * 60  # segundos

esquema_bearer = HTTPBearer(auto_error=False)
Conexion = Annotated[sqlite3.Connection, Depends(obtener_conexion)]


def _derivar(clave, sal):
    return hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1)


def crear_hash(clave):
    sal = secrets.token_bytes(16)
    return f"{sal.hex()}:{_derivar(clave, sal).hex()}"


def verificar_clave(clave, guardado):
    sal, esperado = guardado.split(":")
    return hmac.compare_digest(
        _derivar(clave, bytes.fromhex(sal)), bytes.fromhex(esperado)
    )


# Se compara contra este valor cuando el correo no existe, para que la
# respuesta tarde lo mismo y no revele qué correos están registrados.
HASH_FICTICIO = crear_hash(secrets.token_hex(16))


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def crear_sesion(conexion, usuario_id):
    token = secrets.token_urlsafe(32)
    ahora = int(time.time())
    conexion.execute("DELETE FROM sesiones WHERE expira <= ?", (ahora,))
    conexion.execute(
        "INSERT INTO sesiones (token_hash, usuario_id, expira) VALUES (?, ?, ?)",
        (hash_token(token), usuario_id, ahora + DURACION_SESION),
    )
    return token


def usuario_actual(
    conexion: Conexion,
    credenciales: Annotated[
        HTTPAuthorizationCredentials | None, Depends(esquema_bearer)
    ],
):
    usuario = None
    if credenciales:
        usuario = conexion.execute(
            """SELECT u.id, u.nombre, u.correo, u.es_admin, s.token_hash
               FROM sesiones s JOIN usuarios u ON u.id = s.usuario_id
               WHERE s.token_hash = ? AND s.expira > ?""",
            (hash_token(credenciales.credentials), int(time.time())),
        ).fetchone()
    if usuario is None:
        raise HTTPException(
            401,
            "Inicia sesión para continuar",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return usuario


Usuario = Annotated[sqlite3.Row, Depends(usuario_actual)]


def solo_admin(usuario: Usuario):
    if not usuario["es_admin"]:
        raise HTTPException(403, "Solo un administrador puede hacer esto")
    return usuario
