"""Catálogo: todos pueden verlo, solo un administrador lo modifica."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from ..esquemas import ProductoEntrada, ProductoSalida
from ..seguridad import Conexion, solo_admin

router = APIRouter(prefix="/productos", tags=["productos"])
Id = Annotated[int, Path(ge=1, le=2**63 - 1)]


@router.get("", response_model=list[ProductoSalida])
def listar(
    conexion: Conexion,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    desde: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    filas = conexion.execute(
        "SELECT * FROM productos WHERE activo = 1 ORDER BY id LIMIT ? OFFSET ?",
        (limite, desde),
    )
    return [dict(fila) for fila in filas]


@router.get("/{producto_id}", response_model=ProductoSalida)
def ver(producto_id: Id, conexion: Conexion):
    fila = conexion.execute(
        "SELECT * FROM productos WHERE id = ? AND activo = 1", (producto_id,)
    ).fetchone()
    if fila is None:
        raise HTTPException(404, "Producto no encontrado")
    return dict(fila)


@router.post(
    "",
    status_code=201,
    response_model=ProductoSalida,
    dependencies=[Depends(solo_admin)],
)
def crear(datos: ProductoEntrada, conexion: Conexion):
    cursor = conexion.execute(
        "INSERT INTO productos (nombre, precio, stock) VALUES (?, ?, ?)",
        (datos.nombre, datos.precio, datos.stock),
    )
    return {"id": cursor.lastrowid, **datos.model_dump()}


@router.put(
    "/{producto_id}",
    response_model=ProductoSalida,
    dependencies=[Depends(solo_admin)],
)
def actualizar(producto_id: Id, datos: ProductoEntrada, conexion: Conexion):
    cursor = conexion.execute(
        """UPDATE productos SET nombre = ?, precio = ?, stock = ?
           WHERE id = ? AND activo = 1""",
        (datos.nombre, datos.precio, datos.stock, producto_id),
    )
    if cursor.rowcount == 0:
        raise HTTPException(404, "Producto no encontrado")
    return {"id": producto_id, **datos.model_dump()}


@router.delete(
    "/{producto_id}", status_code=204, dependencies=[Depends(solo_admin)]
)
def retirar(producto_id: Id, conexion: Conexion):
    # No se borra la fila: los pedidos antiguos todavía la necesitan.
    cursor = conexion.execute(
        "UPDATE productos SET activo = 0 WHERE id = ? AND activo = 1",
        (producto_id,),
    )
    if cursor.rowcount == 0:
        raise HTTPException(404, "Producto no encontrado")
