# CogniStock

**Sistema inteligente de control e integración operativa de inventarios.**
Proyecto de título APT122 · Duoc UC Puente Alto · Equipo: Enzo Araya, Juan Cáceres y Diego González · Docente: Julio Tapia.

CogniStock controla el inventario desde que se cotiza un producto hasta que sale de bodega:
cotización aprobada → entrada por lote → salida por QR (FEFO) → historial de movimientos.
Incluye un dashboard con indicadores del negocio y un asistente IA que consulta y propone, pero nunca modifica el stock.

## Estado

- 🟢 Fase 1 — Definición del proyecto
- 🟢 Fase 2 — Desarrollo del proyecto
- 🟢 Fase 3 — Presentación final (entrega 3: 03-12-2026)

## Arquitectura

```text
 Web (React + Vite)      Escritorio (NW.js, administrador)
          \                    /
           └── API REST (Django REST Framework) ──► PostgreSQL 16 (Docker)
                         │
                         └──► Servicios externos: Groq (IA, vía LangChain), Frankfurter,
                              Nager.Date y búsqueda por código de barras
```

Ningún cliente se conecta a la base de datos: todo pasa por la API, donde viven las reglas de negocio y los permisos por rol.

## Instalación automática

Un script instala lo que falte (Git, Python, Node.js, Docker), descarga el código, prepara la base de datos con los datos de demostración y abre CogniStock en el navegador. Se puede volver a ejecutar para iniciar el sistema otra vez.

- **Windows 10/11:** doble clic en `instalar.bat`, o en PowerShell, sin descargar nada antes:
  `irm https://raw.githubusercontent.com/Dehigo/CogniStock/main/instalar.ps1 | iex`
  La primera vez, Docker Desktop puede pedir aceptar sus condiciones o reiniciar el PC; después hay que volver a ejecutar el script.
- **Linux (Ubuntu/Debian):** `bash instalar.sh`, o sin descargar nada antes:
  `curl -fsSL https://raw.githubusercontent.com/Dehigo/CogniStock/main/instalar.sh | bash`

## Instalación rápida

Paso a paso, si prefieres no usar el script:

Requisitos: Git, Docker, Python 3.10, Node.js 22 (por ejemplo con `nvm`) y OpenSSL (solo para el modo celular).

```bash
git clone https://github.com/Dehigo/CogniStock.git
cd CogniStock/"Fase 2/Evidencias Proyecto"
```

**1. Base de datos y backend** (en una terminal):

```bash
cd Backend
cp .env.example .env            # completar SECRET_KEY y los datos DB_* (ver Backend/README.md)
docker compose up -d db         # PostgreSQL 16 en localhost:5432
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo    # usuarios, catálogos y 5 meses de datos de demostración
python manage.py runserver      # API en http://localhost:8000/api/
```

**2. Frontend web** (en otra terminal):

```bash
cd Frontend
npm install
npm run dev                     # http://localhost:5173
```

**3. Escritorio (opcional, para el administrador)** (en una tercera terminal):

```bash
cd Desktop
npm install
npm start
```

### Usuarios de demostración

Los crea `python manage.py cargar_demo`, que muestra la contraseña al terminar.

| Usuario | Rol | Dónde entra |
|---|---|---|
| `admin@cognistock.cl` | Administrador | App de escritorio |
| `encargado@cognistock.cl` | Encargado de inventario | Web |
| `vendedor@cognistock.cl` | Usuario operativo | Web o celular |

Para volver a los datos iniciales (por ejemplo, antes de una demostración): `python manage.py cargar_demo --reiniciar`.

### Comprobar que todo funciona

```bash
cd Backend && python manage.py test     # 92 pruebas automatizadas
cd Frontend && npm run lint
```

El detalle de cada parte, el uso desde el celular y la solución de problemas están en su propio README:

| README | Contenido |
|---|---|
| [Backend](Fase%202/Evidencias%20Proyecto/Backend/README.md) | Variables de entorno, base de datos, comandos, pruebas y API |
| [Frontend](Fase%202/Evidencias%20Proyecto/Frontend/README.md) | Web, modo celular con cámara (HTTPS) y compilación |
| [Desktop](Fase%202/Evidencias%20Proyecto/Desktop/README.md) | App de escritorio NW.js |

## Estructura del repositorio

```text
Fase 1/
├── Evidencias Individuales/   autoevaluaciones y diarios de reflexión
└── Evidencias Grupales/       acta, guía de la fase y presentación
Fase 2/
├── Evidencias Individuales/   diarios de reflexión
├── Evidencias Grupales/       guías de la fase 2
└── Evidencias Proyecto/       documentos 01–11 y el código del sistema
    ├── Backend/               Django + DRF (API, reglas de negocio, agente IA)
    ├── Frontend/              React + Vite (web y modo celular)
    ├── Desktop/               NW.js (escritorio del administrador)
    └── Manuales, plan de pruebas y retrospectiva (PDF)
Fase 3/
├── Evidencias Individuales/   diarios de reflexión de la fase 3
└── Evidencias Grupales/       informe técnico final, presentación y video de la demo
```

## Documentación principal

- **Entrega final**:
  - `Fase 3/Evidencias Grupales/`: Informe Técnico Final, presentación (`Cognistock.pptx`) y video de la demo (`Demo.mp4`)
  - `Fase 2/Evidencias Proyecto/`: Manual de instalación, Manual de usuario, Plan de pruebas y Retrospectiva (PDF)
- **Diseño** (`Fase 2/Evidencias Proyecto/`):
  - Requisitos: `02`
  - Diseño de la solución: `03`
  - Esquema SQL: `07_schema_postgresql.sql`
  - Arquitectura: `08_Arquitectura.md`
  - Modelo de datos: `11_Modelo_Base_Datos.md`
