"""Datos que la API recibe y entrega."""

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Nombre = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Correo = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
Precio = Annotated[int, Field(gt=0, le=1_000_000_000, description="Pesos, sin decimales")]
Stock = Annotated[int, Field(ge=0, le=1_000_000)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UsuarioNuevo(Entrada):
    nombre: Nombre
    correo: Correo
    clave: str = Field(min_length=8, max_length=128)


class Credenciales(Entrada):
    correo: Correo
    clave: str = Field(max_length=128)


class UsuarioSalida(BaseModel):
    id: int
    nombre: str
    correo: str
    es_admin: bool


class TokenSalida(BaseModel):
    token: str
    tipo: str = "bearer"
    expira_en: int


class ProductoEntrada(Entrada):
    nombre: Nombre
    precio: Precio
    stock: Stock


class ProductoSalida(BaseModel):
    id: int
    nombre: str
    precio: int
    stock: int


class LineaEntrada(Entrada):
    producto_id: int = Field(ge=1, le=2**63 - 1)
    cantidad: int = Field(ge=1, le=1000)


class PedidoNuevo(Entrada):
    productos: list[LineaEntrada] = Field(min_length=1, max_length=50)


class LineaSalida(BaseModel):
    producto_id: int
    nombre: str
    cantidad: int
    precio_unitario: int


class Estado(str, Enum):
    pendiente = "pendiente"
    pagado = "pagado"
    enviado = "enviado"
    entregado = "entregado"
    cancelado = "cancelado"


class CambioEstado(Entrada):
    estado: Estado


class PedidoSalida(BaseModel):
    id: int
    usuario_id: int
    estado: Estado
    total: int
    fecha: str
    productos: list[LineaSalida]
