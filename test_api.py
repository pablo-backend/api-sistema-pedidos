import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.base_datos import conectar
from app.hacer_admin import hacer_admin
from app.main import app

CLAVE = "clave-de-prueba"


class PruebasApi(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        os.environ["PEDIDOS_DB"] = os.path.join(carpeta.name, "prueba.db")
        self.addCleanup(os.environ.pop, "PEDIDOS_DB", None)
        self.api = self.enterContext(TestClient(app))
        self.ana = self.crear_usuario("ana@ejemplo.com")
        self.admin = self.crear_usuario("admin@ejemplo.com")
        self.assertTrue(hacer_admin("admin@ejemplo.com"))

    def crear_usuario(self, correo):
        r = self.api.post(
            "/usuarios", json={"nombre": "Prueba", "correo": correo, "clave": CLAVE}
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.assertNotIn("clave", r.text)
        r = self.api.post("/sesiones", json={"correo": correo, "clave": CLAVE})
        self.assertEqual(r.status_code, 201, r.text)
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def crear_producto(self, precio=1000, stock=5):
        r = self.api.post(
            "/productos",
            json={"nombre": "Teclado", "precio": precio, "stock": stock},
            headers=self.admin,
        )
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["id"]

    def pedir(self, *lineas, quien=None):
        return self.api.post(
            "/pedidos",
            json={
                "productos": [
                    {"producto_id": p, "cantidad": c} for p, c in lineas
                ]
            },
            headers=quien or self.ana,
        )

    def stock(self, producto_id):
        return self.api.get(f"/productos/{producto_id}").json()["stock"]

    def cambiar(self, pedido_id, estado, quien):
        return self.api.patch(
            f"/pedidos/{pedido_id}", json={"estado": estado}, headers=quien
        ).status_code

    # Usuarios y sesiones

    def test_correo_repetido_sin_importar_mayusculas(self):
        r = self.api.post(
            "/usuarios",
            json={"nombre": "Otra", "correo": "ANA@ejemplo.com", "clave": CLAVE},
        )
        self.assertEqual(r.status_code, 409)

    def test_datos_invalidos(self):
        for cambio in (
            {"correo": "sin-arroba"},
            {"clave": "corta"},
            {"nombre": "   "},
            {"es_admin": True},
        ):
            datos = {"nombre": "Eva", "correo": "eva@ejemplo.com", "clave": CLAVE}
            with self.subTest(cambio):
                r = self.api.post("/usuarios", json=datos | cambio)
                self.assertEqual(r.status_code, 422)

    def test_credenciales_incorrectas(self):
        for correo, clave in (
            ("ana@ejemplo.com", "otra-clave"),
            ("nadie@ejemplo.com", CLAVE),
        ):
            with self.subTest(correo):
                r = self.api.post(
                    "/sesiones", json={"correo": correo, "clave": clave}
                )
                self.assertEqual(r.status_code, 401)

    def test_claves_y_tokens_no_se_guardan_en_texto(self):
        conexion = conectar()
        try:
            contenido = "\n".join(conexion.iterdump())
        finally:
            conexion.close()
        self.assertNotIn(CLAVE, contenido)
        self.assertNotIn(self.ana["Authorization"].split()[1], contenido)

    def test_cerrar_sesion_invalida_el_token(self):
        self.assertEqual(
            self.api.get("/usuarios/yo", headers=self.ana).status_code, 200
        )
        r = self.api.delete("/sesiones/actual", headers=self.ana)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(
            self.api.get("/usuarios/yo", headers=self.ana).status_code, 401
        )

    def test_sesion_vencida(self):
        conexion = conectar()
        try:
            conexion.execute("UPDATE sesiones SET expira = 0")
        finally:
            conexion.close()
        r = self.api.get("/pedidos", headers=self.ana)
        self.assertEqual(r.status_code, 401)

    def test_pedidos_exige_sesion(self):
        self.assertEqual(self.api.get("/pedidos").status_code, 401)

    # Productos

    def test_solo_admin_modifica_productos(self):
        producto = self.crear_producto()
        datos = {"nombre": "Mouse", "precio": 1, "stock": 1}
        for metodo, ruta, cuerpo in (
            ("POST", "/productos", datos),
            ("PUT", f"/productos/{producto}", datos),
            ("DELETE", f"/productos/{producto}", None),
        ):
            with self.subTest(metodo):
                r = self.api.request(metodo, ruta, json=cuerpo, headers=self.ana)
                self.assertEqual(r.status_code, 403)

    def test_actualizar_y_retirar_producto(self):
        producto = self.crear_producto()
        ruta = f"/productos/{producto}"
        r = self.api.put(
            ruta,
            json={"nombre": "Mouse", "precio": 500, "stock": 2},
            headers=self.admin,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.api.get(ruta).json()["nombre"], "Mouse")
        self.assertEqual(
            self.api.delete(ruta, headers=self.admin).status_code, 204
        )
        self.assertEqual(self.api.get(ruta).status_code, 404)
        self.assertEqual(self.api.get("/productos").json(), [])

    # Pedidos

    def test_pedido_calcula_total_y_descuenta_stock(self):
        uno = self.crear_producto(precio=1000, stock=5)
        dos = self.crear_producto(precio=250, stock=5)
        r = self.pedir((uno, 1), (dos, 2), (uno, 1))
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["total"], 2500)
        self.assertEqual(r.json()["estado"], "pendiente")
        self.assertEqual((self.stock(uno), self.stock(dos)), (3, 3))

    def test_pedido_fallido_no_cambia_nada(self):
        uno = self.crear_producto(stock=5)
        dos = self.crear_producto(stock=1)
        self.assertEqual(self.pedir((uno, 1), (dos, 2)).status_code, 409)
        self.assertEqual(self.pedir((uno, 1), (999, 1)).status_code, 404)
        self.assertEqual((self.stock(uno), self.stock(dos)), (5, 1))
        self.assertEqual(self.api.get("/pedidos", headers=self.ana).json(), [])

    def test_pedidos_simultaneos_no_venden_de_mas(self):
        producto = self.crear_producto(stock=3)
        with ThreadPoolExecutor(6) as grupo:
            codigos = list(
                grupo.map(lambda _: self.pedir((producto, 1)).status_code, range(6))
            )
        self.assertEqual(sorted(codigos), [201] * 3 + [409] * 3)
        self.assertEqual(self.stock(producto), 0)

    def test_pedido_conserva_el_precio_original(self):
        producto = self.crear_producto(precio=1000)
        pedido = self.pedir((producto, 1)).json()["id"]
        self.api.put(
            f"/productos/{producto}",
            json={"nombre": "Teclado", "precio": 9000, "stock": 4},
            headers=self.admin,
        )
        r = self.api.get(f"/pedidos/{pedido}", headers=self.ana).json()
        self.assertEqual(r["total"], 1000)
        self.assertEqual(r["productos"][0]["precio_unitario"], 1000)

    def test_cliente_no_ve_ni_cancela_pedidos_ajenos(self):
        pedido = self.pedir((self.crear_producto(), 1)).json()["id"]
        eva = self.crear_usuario("eva@ejemplo.com")
        ruta = f"/pedidos/{pedido}"
        self.assertEqual(self.api.get(ruta, headers=eva).status_code, 404)
        self.assertEqual(self.cambiar(pedido, "cancelado", eva), 404)
        self.assertEqual(self.api.get("/pedidos", headers=eva).json(), [])
        todos = self.api.get("/pedidos", headers=self.admin).json()
        self.assertEqual([p["id"] for p in todos], [pedido])

    def test_cancelar_devuelve_el_stock_una_sola_vez(self):
        producto = self.crear_producto(stock=5)
        pedido = self.pedir((producto, 2)).json()["id"]
        self.assertEqual(self.cambiar(pedido, "cancelado", self.ana), 200)
        self.assertEqual(self.cambiar(pedido, "cancelado", self.admin), 409)
        self.assertEqual(self.stock(producto), 5)

    def test_cambios_de_estado(self):
        pedido = self.pedir((self.crear_producto(), 1)).json()["id"]
        self.assertEqual(self.cambiar(pedido, "pagado", self.ana), 403)
        self.assertEqual(self.cambiar(pedido, "enviado", self.admin), 409)
        for estado in ("pagado", "enviado", "entregado"):
            self.assertEqual(self.cambiar(pedido, estado, self.admin), 200)
        self.assertEqual(self.cambiar(pedido, "cancelado", self.admin), 409)


if __name__ == "__main__":
    unittest.main()
