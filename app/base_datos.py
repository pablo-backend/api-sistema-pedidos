"""Conexión a SQLite y creación de las tablas."""

import os
import sqlite3
from contextlib import contextmanager

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE,
    clave_hash TEXT NOT NULL,
    es_admin INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sesiones (
    token_hash TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    expira INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    precio INTEGER NOT NULL CHECK (precio > 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    estado TEXT NOT NULL DEFAULT 'pendiente',
    total INTEGER NOT NULL,
    fecha TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS detalles (
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario INTEGER NOT NULL,
    PRIMARY KEY (pedido_id, producto_id)
);
"""


def conectar():
    # Cada solicitud usa su propia conexión, aunque FastAPI pueda
    # atenderla desde más de un hilo.
    conexion = sqlite3.connect(
        os.environ.get("PEDIDOS_DB", "pedidos.db"),
        isolation_level=None,
        check_same_thread=False,
    )
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def crear_tablas():
    conexion = conectar()
    try:
        conexion.executescript(ESQUEMA)
    finally:
        conexion.close()


def obtener_conexion():
    """Dependencia de FastAPI: abre y cierra una conexión por solicitud."""
    conexion = conectar()
    try:
        yield conexion
    finally:
        conexion.close()


@contextmanager
def transaccion(conexion):
    """Guarda todos los cambios o ninguno."""
    conexion.execute("BEGIN IMMEDIATE")
    try:
        yield
        conexion.execute("COMMIT")
    except BaseException:
        if conexion.in_transaction:
            conexion.execute("ROLLBACK")
        raise
