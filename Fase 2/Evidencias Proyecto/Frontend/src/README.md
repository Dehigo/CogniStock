# Código fuente del frontend

Instalación y comandos: ver el [README del Frontend](../README.md).

| Archivo o carpeta | Contenido |
|---|---|
| `main.jsx` | Punto de entrada de React |
| `App.jsx` | Sesión (token en `localStorage`), pantalla «Sin conexión» y panel según el rol |
| `pages/Login.jsx` | Inicio de sesión |
| `pages/admin/PanelAdmin.jsx` | Estructura del panel: menú lateral y contenido |
| `pages/admin/secciones.js` | Secciones del menú y roles que ven cada una (los permisos reales los valida la API) |
| `pages/admin/<sección>/` | Una carpeta por pantalla: inicio (dashboard), cotizaciones, entradas, salidas (QR), movimientos, vencimientos, alertas, agente (asistente IA), productos, categorías, proveedores, ubicaciones, usuarios, bitácora y parámetros |
| `components/` | Lector QR (`QrScanner.jsx`), alertas y botón de tema claro/oscuro |
| `services/api.js` | Todas las llamadas a la API REST |
| `tema.js` | Tema claro/oscuro guardado en el navegador |
| `styles/` | Hojas de estilo |

Regla del proyecto: las validaciones y las reglas de negocio están en el backend; el frontend solo las muestra.
