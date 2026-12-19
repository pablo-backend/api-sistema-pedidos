"""Pedidos: creación con control de stock, consulta y cambios de estado."""

from collections import Counter
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from ..base_datos import transaccion
from ..esquemas import CambioEstado, PedidoNuevo, PedidoSalida
from ..seguridad import Conexion, Usuario

router = APIRouter(prefix="/pedidos", tags=["pedidos"])
Id = Annotated[int, Path(ge=1, le=2**63 - 1)]

# Desde cada estado, a cuáles se puede pasar.
TRANSICIONES = {
    "pendiente": {"pagado", "cancelado"},
    "pagado": {"enviado", "cancelado"},
    "enviado": {"entregado"},
    "entregado": set(),
    "cancelado": set(),
}


def buscar_pedido(conexion, pedido_id, usuario):
    fila = conexion.execute(
        "SELECT * FROM pedidos WHERE id = ?", (pedido_id,)
    ).fetchone()
    # Un pedido ajeno responde igual que uno inexistente.
    if fila is None or not (
        usuario["es_admin"] or fila["usuario_id"] == usuario["id"]
    ):
        raise HTTPException(404, "Pedido no encontrado")
    return fila


def con_detalle(conexion, pedido):
    lineas = conexion.execute(
        """SELECT d.producto_id, p.nombre, d.cantidad, d.precio_unitario
           FROM detalles d JOIN productos p ON p.id = d.producto_id
           WHERE d.pedido_id = ? ORDER BY d.producto_id""",
        (pedido["id"],),
    )
    return {**dict(pedido), "productos": [dict(linea) for linea in lineas]}


@router.post("", status_code=201, response_model=PedidoSalida)
def crear(datos: PedidoNuevo, usuario: Usuario, conexion: Conexion):
    # Si un producto viene repetido, se suman sus cantidades.
    cantidades = Counter()
    for linea in datos.productos:
        cantidades[linea.producto_id] += linea.cantidad

    with transaccion(conexion):
        precios = {}
        for producto_id, cantidad in cantidades.items():
            producto = conexion.execute(
                "SELECT * FROM productos WHERE id = ? AND activo = 1",
                (producto_id,),
            ).fetchone()
            if producto is None:
                raise HTTPException(404, f"No existe el producto {producto_id}")
            if producto["stock"] < cantidad:
                raise HTTPException(
                    409, f"Stock insuficiente de {producto['nombre']}"
                )
            precios[producto_id] = producto["precio"]

        total = sum(precios[p] * c for p, c in cantidades.items())
        pedido_id = conexion.execute(
            "INSERT INTO pedidos (usuario_id, total, fecha) VALUES (?, ?, ?)",
            (
                usuario["id"],
                total,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        ).lastrowid
        for producto_id, cantidad in cantidades.items():
            conexion.execute(
                "INSERT INTO detalles VALUES (?, ?, ?, ?)",
                (pedido_id, producto_id, cantidad, precios[producto_id]),
            )
            conexion.execute(
                "UPDATE productos SET stock = stock - ? WHERE id = ?",
                (cantidad, producto_id),
            )
    return con_detalle(conexion, buscar_pedido(conexion, pedido_id, usuario))


@router.get("", response_model=list[PedidoSalida])
def listar(
    usuario: Usuario,
    conexion: Conexion,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    desde: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    """Un cliente ve sus pedidos; un administrador los ve todos."""
    filas = conexion.execute(
        """SELECT * FROM pedidos WHERE ? OR usuario_id = ?
           ORDER BY id DESC LIMIT ? OFFSET ?""",
        (usuario["es_admin"], usuario["id"], limite, desde),
    ).fetchall()
    return [con_detalle(conexion, fila) for fila in filas]


@router.get("/{pedido_id}", response_model=PedidoSalida)
def ver(pedido_id: Id, usuario: Usuario, conexion: Conexion):
    return con_detalle(conexion, buscar_pedido(conexion, pedido_id, usuario))


@router.patch("/{pedido_id}", response_model=PedidoSalida)
def cambiar_estado(
    pedido_id: Id, datos: CambioEstado, usuario: Usuario, conexion: Conexion
):
    """Un cliente solo puede cancelar un pedido propio que siga pendiente."""
    nuevo = datos.estado.value
    with transaccion(conexion):
        pedido = buscar_pedido(conexion, pedido_id, usuario)
        actual = pedido["estado"]
        if not usuario["es_admin"] and (actual, nuevo) != (
            "pendiente",
            "cancelado",
        ):
            raise HTTPException(403, "Solo puedes cancelar pedidos pendientes")
        if nuevo not in TRANSICIONES[actual]:
            raise HTTPException(
                409, f"Un pedido {actual} no puede pasar a {nuevo}"
            )
        conexion.execute(
            "UPDATE pedidos SET estado = ? WHERE id = ?", (nuevo, pedido_id)
        )
        if nuevo == "cancelado":
            conexion.execute(
                """UPDATE productos SET stock = stock + (
                       SELECT cantidad FROM detalles
                       WHERE pedido_id = ? AND producto_id = productos.id)
                   WHERE id IN (
                       SELECT producto_id FROM detalles WHERE pedido_id = ?)""",
                (pedido_id, pedido_id),
            )
    return con_detalle(conexion, buscar_pedido(conexion, pedido_id, usuario))
