# api-sistema-pedidos

API backend para un sistema de pedidos, hecha con Python, FastAPI y SQLite como proyecto de portafolio.

## Funcionalidades

- Registro de usuarios, inicio y cierre de sesión
- Dos tipos de usuario: cliente y administrador
- Catálogo de productos con precio y stock
- Pedidos con varios productos, que calculan el total y descuentan el stock
- Estados del pedido: pendiente, pagado, enviado, entregado y cancelado
- Al cancelar un pedido, el stock se devuelve
- Documentación interactiva generada por FastAPI

## Rutas

| Método | Ruta | Quién puede usarla |
|---|---|---|
| POST | `/usuarios` | Todos |
| GET | `/usuarios/yo` | Usuario con sesión |
| POST | `/sesiones` | Todos |
| DELETE | `/sesiones/actual` | Usuario con sesión |
| GET | `/productos` y `/productos/{id}` | Todos |
| POST | `/productos` | Administrador |
| PUT, DELETE | `/productos/{id}` | Administrador |
| POST | `/pedidos` | Usuario con sesión |
| GET | `/pedidos` y `/pedidos/{id}` | Cliente: los suyos. Administrador: todos |
| PATCH | `/pedidos/{id}` | Cliente: cancelar uno pendiente. Administrador: cambiar el estado |

## Decisiones técnicas

- Las contraseñas se guardan con scrypt y una sal distinta para cada usuario.
- Los tokens duran 8 horas y en la base de datos solo se guarda su hash.
- Cada pedido se crea dentro de una transacción: se guarda completo o no se guarda.
- Cada pedido conserva el precio que tenía el producto al comprarlo.
- Los montos son pesos en números enteros, para evitar errores de redondeo.
- Las consultas SQL usan parámetros para evitar la inyección SQL.

## Cómo ejecutar el proyecto

Necesitas Python 3.11 o superior. En la carpeta del proyecto, con PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Luego abre <http://127.0.0.1:8000/docs> para probar la API desde el navegador. Inicia sesión en `POST /sesiones`, copia el token y pégalo en el botón **Authorize**.

La primera vez se crea el archivo `pedidos.db`. Ese archivo no se sube a GitHub.

### Crear un administrador

Registra el usuario en `POST /usuarios` y después ejecuta:

```powershell
.venv\Scripts\python -m app.hacer_admin correo@ejemplo.com
```

## Cómo ejecutar las pruebas

```powershell
.venv\Scripts\python -m unittest
```

## Estructura

- `app/main.py`: crea la aplicación
- `app/base_datos.py`: tablas, conexión y transacciones
- `app/esquemas.py`: validación de los datos
- `app/seguridad.py`: contraseñas, sesiones y permisos
- `app/rutas/`: usuarios, productos y pedidos
- `app/hacer_admin.py`: convierte a un usuario en administrador
- `test_api.py`: pruebas automáticas

## Alcance

Es un proyecto de aprendizaje: no procesa pagos reales ni limita los intentos de inicio de sesión.

## Autor

Pablo Contreras
