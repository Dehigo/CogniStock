# CogniStock — Escritorio (NW.js)

App de escritorio del **administrador**. Abre el mismo panel web en una ventana propia
y solo usa la API REST: la página no tiene acceso a Node, así que no puede tocar PostgreSQL.
Si entra un usuario que no es administrador, ve un aviso y no accede al panel.

> Si es tu primera vez, empieza por la [instalación rápida del README principal](../../../README.md#instalación-rápida).

## Cómo abrirla

1. Levanta el [backend](../Backend/README.md) (`python manage.py runserver`) y el [frontend](../Frontend/README.md) (`npm run dev`).
2. En esta carpeta, la primera vez: `npm install` (descarga NW.js 0.117).
   Si npm avisa que bloqueó el script de `nw`, ejecuta `npm approve-scripts nw` y repite `npm install`.
3. Abre la app con `npm start` y entra con `admin@cognistock.cl`.

Al entrar, el administrador ve **Inicio** con los indicadores del negocio, y en el menú: usuarios y roles, bitácora de auditoría y parámetros del sistema.

## Configuración

La dirección que abre la app está en `main` de `package.json` (`http://localhost:5173/?escritorio`).
Para usarla con una web publicada, cambia esa dirección y deja `?escritorio` al final.

## Problemas comunes

- **Ventana en blanco o «Sin conexión»:** el frontend (puerto 5173) o el backend (puerto 8000) no están corriendo.
- **`nw: command not found`:** falta `npm install` en esta carpeta.
