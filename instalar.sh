#!/usr/bin/env bash
# Instala y levanta CogniStock en Linux (Ubuntu/Debian) con un solo comando:
#   bash instalar.sh
# Sin descargar nada antes:
#   curl -fsSL https://raw.githubusercontent.com/Dehigo/CogniStock/main/instalar.sh | bash
# Se puede volver a ejecutar: lo que ya está instalado se salta.
set -e

REPO_URL="https://github.com/Dehigo/CogniStock.git"
paso() { echo; echo "==> $1"; }

# 1. Programas necesarios: git, Python, Docker y Node.js
paso "Revisando programas necesarios"
if command -v apt-get >/dev/null; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq git curl python3 python3-venv python3-pip >/dev/null
  if ! command -v docker >/dev/null; then
    sudo apt-get install -y -qq docker.io >/dev/null
    sudo apt-get install -y -qq docker-compose-v2 >/dev/null 2>&1 || sudo apt-get install -y -qq docker-compose-plugin >/dev/null 2>&1 || sudo apt-get install -y -qq docker-compose >/dev/null
    sudo systemctl enable --now docker
  fi
else
  echo "Este script instala con apt (Ubuntu/Debian). En otra distribución instala git, python3, docker y node 22, y vuelve a ejecutarlo."
fi

export NVM_DIR="$HOME/.nvm"
if ! command -v node >/dev/null || [ "$(node -v | cut -d. -f1 | tr -d v)" -lt 20 ]; then
  [ -s "$NVM_DIR/nvm.sh" ] || curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
  . "$NVM_DIR/nvm.sh"
  nvm install 22 >/dev/null
fi
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"

# Docker sin sudo si el usuario ya está en el grupo docker; si no, con sudo.
if docker info >/dev/null 2>&1; then DOCKER="docker"; else DOCKER="sudo docker"; fi
if $DOCKER compose version >/dev/null 2>&1; then COMPOSE="$DOCKER compose"; else COMPOSE="sudo docker-compose"; fi

# 2. Código: usa esta carpeta si el script está dentro del repositorio; si no, lo descarga.
paso "Obteniendo el código"
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"
if [ ! -d "$RAIZ/Fase 2/Evidencias Proyecto" ]; then
  RAIZ="$HOME/CogniStock"
  [ -d "$RAIZ/.git" ] && git -C "$RAIZ" pull -q || git clone -q "$REPO_URL" "$RAIZ"
fi
PROYECTO="$RAIZ/Fase 2/Evidencias Proyecto"
cd "$PROYECTO/Backend"

# 3. Variables de entorno del backend (solo la primera vez)
if [ ! -f .env ]; then
  paso "Creando Backend/.env"
  CLAVE=$(python3 -c "import secrets; print(secrets.token_urlsafe(50))")
  read -r -p "Clave de Groq para el asistente IA (Enter para omitir): " GROQ < /dev/tty || GROQ=""
  sed -e "s|^SECRET_KEY=.*|SECRET_KEY=$CLAVE|" \
      -e "s|^DB_NAME=.*|DB_NAME=CogniStockDB|" \
      -e "s|^DB_USER=.*|DB_USER=cognistock_admin|" \
      -e "s|^DB_PASSWORD=.*|DB_PASSWORD=password|" \
      -e "s|^GROQ_API_KEY=.*|GROQ_API_KEY=$GROQ|" .env.example > .env
  # Si el PC ya tiene un PostgreSQL propio en 5432, la base de CogniStock usa 5433.
  if ss -ltn 2>/dev/null | grep -q ':5432 '; then sed -i "s|^DB_PORT=.*|DB_PORT=5433|" .env; fi
fi

# 4. Base de datos
paso "Levantando PostgreSQL en Docker"
$COMPOSE up -d db
for i in $(seq 1 30); do
  $COMPOSE exec -T db pg_isready -U cognistock_admin >/dev/null 2>&1 && break
  sleep 2
done

# 5. Backend
paso "Instalando el backend"
[ -d venv/bin ] || python3 -m venv venv
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q -r requirements.txt
venv/bin/python manage.py migrate -v 0
venv/bin/python manage.py cargar_demo_grande

# 6. Frontend
paso "Instalando el frontend"
cd "$PROYECTO/Frontend"
npm install --silent

# 7. Arrancar todo
paso "Iniciando CogniStock"
cd "$PROYECTO/Backend"
venv/bin/python manage.py runserver > "$RAIZ/backend.log" 2>&1 &
BACKEND=$!
cd "$PROYECTO/Frontend"
npm run dev > "$RAIZ/frontend.log" 2>&1 &
FRONTEND=$!
trap 'kill $BACKEND $FRONTEND 2>/dev/null; echo; echo "CogniStock detenido."' EXIT
sleep 6
command -v xdg-open >/dev/null && xdg-open "http://localhost:5173" >/dev/null 2>&1 || true

cat <<EOF

CogniStock está corriendo:
  Web (encargado y operativo):  http://localhost:5173
  Panel del administrador:      http://localhost:5173/?escritorio
  API:                          http://localhost:8000/api/
Usuarios: admin@cognistock.cl, encargado@cognistock.cl, vendedor@cognistock.cl (contraseña: password)
Registros en backend.log y frontend.log. Ctrl+C para detener.
EOF
wait
