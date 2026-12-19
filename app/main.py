"""Punto de entrada de la API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .base_datos import crear_tablas
from .rutas import pedidos, productos, usuarios


@asynccontextmanager
async def ciclo_de_vida(app):
    crear_tablas()
    yield


app = FastAPI(
    title="API Sistema de Pedidos",
    description="Usuarios, productos y pedidos con control de stock.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
)
app.include_router(usuarios.router)
app.include_router(productos.router)
app.include_router(pedidos.router)
