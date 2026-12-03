# Frontend de CogniStock

Aplicación web en **React 19 + Vite 8**. La usan el encargado de inventario y el usuario operativo; el administrador
la abre dentro de la [app de escritorio](../Desktop/README.md). Solo se comunica con la [API del backend](../Backend/README.md).

> Si es tu primera vez, empieza por la [instalación rápida del README principal](../../../README.md#instalación-rápida).

## Requisitos

- Node.js 22 y npm. Con [nvm](https://github.com/nvm-sh/nvm): `nvm install 22`
- El backend corriendo en `http://localhost:8000`

## Instalar y levantar

```bash
cd "Fase 2/Evidencias Proyecto/Frontend"
npm install
npm run dev          # http://localhost:5173
```

El repositorio ya trae un `.env` que apunta a la API en `http://127.0.0.1:8000/api`. Sin esa línea, Vite reenvía las llamadas a `/api` hacia `http://localhost:8000` (proxy en `vite.config.js`).

### Variables opcionales (`.env`)

Ver `.env.example`.

| Variable | Valor por defecto | Para qué sirve |
|---|---|---|
| `VITE_API_URL` | `/api` (usa el proxy) | Dirección de la API. Cámbiala solo si el backend está en otro servidor |
| `VITE_ADMIN_SOLO_ESCRITORIO` | `true` | Con `false`, el administrador también puede entrar desde la web |

> **Para usar el celular** (abajo), comenta la línea `VITE_API_URL` del `.env` (ponle `#` al inicio) y reinicia `npm run dev`: si apunta a `127.0.0.1`, el celular buscaría la API en sí mismo.

## Usar el celular para escanear QR

El navegador del celular solo permite la cámara en páginas **HTTPS**. Hay dos formas de conseguirlo.

### Opción A: misma red WiFi, con certificado propio

```bash
npm run cert          # solo la primera vez: crea .cert/ (no se sube al repo)
npm run dev:celular   # https://<IP-del-PC>:5443
```

1. Conecta el celular a la misma red WiFi que el PC.
2. Abre `https://<IP-del-PC>:5443` (la IP aparece en la terminal como `Network`).
3. El navegador avisará que el certificado no es de confianza: elige continuar una vez.

Si la red de la sala no deja conectarse entre equipos, comparte internet desde el celular, conecta el PC a esa red y repite los pasos.

### Opción B: túnel con ngrok (cualquier red)

`vite.config.js` ya acepta dominios externos (`allowedHosts`), y el proxy de `/api` hace que baste un solo túnel.

```bash
npm run dev                          # modo normal, puerto 5173
ngrok config add-authtoken <token>   # solo la primera vez (requiere cuenta en ngrok.com)
ngrok http 5173
```

Abre en el celular la dirección `https://….ngrok-free.app` que muestra ngrok. El certificado es válido, así que la cámara funciona sin avisos.
En el plan gratuito, la dirección cambia cada vez que se inicia ngrok, y la primera visita muestra un aviso con el botón **Visit Site**.

## Otros comandos

| Comando | Qué hace |
|---|---|
| `npm run lint` | Revisa el código con oxlint |
| `npm run build` | Genera la versión de producción en `dist/` |
| `npm run preview` | Sirve la versión compilada para probarla |

## Estructura

```text
Frontend/
├── src/
│   ├── App.jsx            sesión y elección del panel según el rol
│   ├── pages/Login.jsx
│   ├── pages/admin/       una carpeta por sección (inicio, cotizaciones, entradas, salidas,
│   │                      movimientos, agente, usuarios, …) y secciones.js (menú por rol)
│   ├── components/        lector QR, alertas, botón de tema claro/oscuro
│   ├── services/api.js    todas las llamadas a la API
│   └── styles/
├── vite.config.js         proxy /api, HTTPS del modo celular y allowedHosts
└── .env.example
```

## Problemas comunes

- **Pantalla «Sin conexión» o «No se pudo conectar con el servidor»:** el backend no está corriendo en el puerto 8000.
- **Puerto 5173 ocupado:** `npm run dev -- --port 4173`.
- **La cámara no abre en el celular:** la página no es HTTPS. Usa la opción A o la B.
- **`npm run dev:celular` falla con `ENOENT .cert/dev.key`:** falta ejecutar `npm run cert`.
- **Dependencias rotas:** `rm -rf node_modules && npm install`.
