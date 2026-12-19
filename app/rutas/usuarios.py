"""Registro, inicio y cierre de sesión."""

import sqlite3

from fastapi import APIRouter, HTTPException

from ..esquemas import Credenciales, TokenSalida, UsuarioNuevo, UsuarioSalida
from ..seguridad import (
    DURACION_SESION,
    HASH_FICTICIO,
    Conexion,
    Usuario,
    crear_hash,
    crear_sesion,
    verificar_clave,
)

router = APIRouter(tags=["usuarios"])


@router.post("/usuarios", status_code=201, response_model=UsuarioSalida)
def registrar(datos: UsuarioNuevo, conexion: Conexion):
    try:
        cursor = conexion.execute(
            "INSERT INTO usuarios (nombre, correo, clave_hash) VALUES (?, ?, ?)",
            (datos.nombre, datos.correo, crear_hash(datos.clave)),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Ese correo ya está registrado")
    return {
        "id": cursor.lastrowid,
        "nombre": datos.nombre,
        "correo": datos.correo,
        "es_admin": False,
    }


@router.post("/sesiones", status_code=201, response_model=TokenSalida)
def iniciar_sesion(datos: Credenciales, conexion: Conexion):
    usuario = conexion.execute(
        "SELECT id, clave_hash FROM usuarios WHERE correo = ?", (datos.correo,)
    ).fetchone()
    guardado = usuario["clave_hash"] if usuario else HASH_FICTICIO
    if not verificar_clave(datos.clave, guardado) or usuario is None:
        raise HTTPException(401, "Correo o contraseña incorrectos")
    return {
        "token": crear_sesion(conexion, usuario["id"]),
        "expira_en": DURACION_SESION,
    }


@router.delete("/sesiones/actual", status_code=204)
def cerrar_sesion(usuario: Usuario, conexion: Conexion):
    conexion.execute(
        "DELETE FROM sesiones WHERE token_hash = ?", (usuario["token_hash"],)
    )


@router.get("/usuarios/yo", response_model=UsuarioSalida)
def ver_mi_usuario(usuario: Usuario):
    return dict(usuario)
