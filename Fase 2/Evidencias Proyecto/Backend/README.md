# Backend de CogniStock

API REST en **Django 5.2 + Django REST Framework 3.18** con **PostgreSQL 16** (en Docker).
Aquí viven todas las reglas de negocio, los permisos por rol y el agente IA (LangChain + Groq).
La web y el escritorio solo consumen esta API.

> Si es tu primera vez, empieza por la [instalación rápida del README principal](../../../README.md#instalación-rápida).

## Requisitos

- Python 3.10 (puede instalarse con [pyenv](https://github.com/pyenv/pyenv))
- Docker con Docker Compose

## 1. Variables de entorno

Copia el ejemplo y complétalo. El archivo `.env` no se sube al repositorio.

```bash
cp .env.example .env
```

| Variable | Para qué sirve |
|---|---|
| `DEBUG` | `True` en desarrollo |
| `SECRET_KEY` | Clave de Django (cualquier texto largo y secreto) |
| `ALLOWED_HOSTS` | Hosts que acepta Django. Agrega la IP del PC si lo usas desde la red |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Deben coincidir con `docker-compose.yml` |
| `DB_HOST`, `DB_PORT` | `localhost` y `5432` |
| `CORS_ALLOWED_ORIGINS` | Orígenes del frontend (por defecto `http://localhost:5173`) |
| `GROQ_API_KEY` | Clave de Groq para el asistente IA. Sin ella, el resto del sistema funciona igual |
| `GROQ_MODEL` | Modelo de Groq (`openai/gpt-oss-120b`) |
| `FRANKFURTER_BASE_URL`, `NAGER_DATE_BASE_URL`, `PRODUCTOS_API_BASE_URL` | APIs externas: tipo de cambio, feriados y búsqueda por código de barras |

## 2. Base de datos

```bash
docker compose up -d db     # PostgreSQL 16 en localhost:5432
docker ps                   # comprobar que el contenedor está arriba
```

## 3. Entorno de Python y dependencias

```bash
python -m venv venv
source venv/bin/activate        # en Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 4. Preparar los datos y levantar la API

```bash
python manage.py migrate
python manage.py cargar_demo     # roles, catálogos, 3 usuarios y 5 meses de historia
python manage.py runserver       # http://localhost:8000/api/
```

- `cargar_demo` muestra la contraseña de los usuarios al terminar. Con `--reiniciar` borra todo y vuelve a cargar los datos de demostración.
- Si prefieres empezar sin datos de demostración, usa `python manage.py cargar_catalogos` (solo roles, estados y monedas) y `python manage.py createsuperuser`.
- Para comprobar que la API responde: `curl http://localhost:8000/api/health/`.

## Comandos útiles

| Comando | Qué hace |
|---|---|
| `python manage.py test` | Ejecuta las 92 pruebas automatizadas |
| `python manage.py makemigrations` | Crea migraciones después de cambiar `models.py` |
| `python manage.py shell` | Consola de Django |
| `docker compose exec db psql -U <DB_USER> -d <DB_NAME>` | Consola de PostgreSQL |

## Estructura

```text
Backend/
├── CogniStock/               configuración de Django (settings.py, urls.py)
├── api/
│   ├── models.py             modelo de datos
│   ├── servicio_inventario.py único punto donde cambia el stock (transacción + movimiento)
│   ├── permissions.py        permisos por rol
│   ├── agente.py             asistente IA: herramientas de solo lectura o propuesta
│   ├── indicadores.py        cálculos del dashboard del negocio
│   ├── integraciones.py      APIs externas
│   ├── bitacora.py           registro de auditoría
│   ├── views/ · serializers/ endpoints de la API
│   ├── management/commands/  cargar_catalogos y cargar_demo
│   └── tests/                pruebas automatizadas
├── docker-compose.yml        PostgreSQL
├── requirements.txt
└── .env.example
```

## Reglas que protege el backend

- Solo una cotización **APROBADA** permite registrar entradas.
- El stock cambia únicamente en `servicio_inventario.py`, dentro de una transacción, y siempre deja un movimiento.
- Las salidas descuentan primero el lote que vence antes (FEFO).
- La IA no ejecuta operaciones: solo consulta o deja propuestas que una persona acepta o descarta.

## Problemas comunes

- **`could not connect to server`:** el contenedor de PostgreSQL no está arriba (`docker compose up -d db`), o los `DB_*` del `.env` no coinciden con `docker-compose.yml`.
- **`DisallowedHost`:** agrega el host o la IP a `ALLOWED_HOSTS` en el `.env`.
- **El asistente IA responde con error:** revisa que `GROQ_API_KEY` esté en el `.env` y que haya internet.
