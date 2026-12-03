#!/usr/bin/env bash
# Inicia CogniStock completo para presentar: base de datos, backend, frontend y app de escritorio.
#   bash run.sh
# Requiere haber ejecutado antes instalar.sh una vez. Ctrl+C detiene todo.
set -e

RAIZ="$(cd "$(dirname "$0")" && pwd)"
PROYECTO="$RAIZ/Fase 2/Evidencias Proyecto"
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"

en_uso() { ss -ltn 2>/dev/null | grep -q ":$1 "; }
esperar() { for i in $(seq 1 40); do curl -s -o /dev/null "$1" && return 0; sleep 1; done; echo "No respondió $1"; exit 1; }

# 1. Base de datos (Docker; con sudo si el usuario no está en el grupo docker)
echo "==> Base de datos"
cd "$PROYECTO/Backend"
PUERTO_DB=$(grep -E '^DB_PORT=' .env | cut -d= -f2)
if en_uso "${PUERTO_DB:-5432}"; then
  echo "Ya estaba corriendo en el puerto ${PUERTO_DB:-5432}."
else
  if docker info >/dev/null 2>&1; then DOCKER="docker"; else DOCKER="sudo docker"; fi
  $DOCKER compose up -d db
  sleep 3
fi

trap 'trap - EXIT INT TERM; echo; echo "CogniStock detenido."; kill 0' EXIT INT TERM

# 2. Backend (si ya está corriendo, se usa el que está)
echo "==> Backend"
if en_uso 8000; then
  echo "Ya estaba corriendo en el puerto 8000."
else
  venv/bin/python manage.py runserver > "$RAIZ/backend.log" 2>&1 &

fi
esperar http://localhost:8000/api/health/

# 3. Frontend
echo "==> Frontend"
cd "$PROYECTO/Frontend"
if en_uso 5173; then
  echo "Ya estaba corriendo en el puerto 5173."
else
  npm run dev > "$RAIZ/frontend.log" 2>&1 &

fi
esperar http://localhost:5173/

# 4. App de escritorio (NW.js). La primera vez descarga NW.js.
echo "==> App de escritorio"
cd "$PROYECTO/Desktop"
if [ ! -x node_modules/.bin/nw ]; then
  npm install || { npm approve-scripts nw 2>/dev/null; npm install; }
fi
npm start > "$RAIZ/escritorio.log" 2>&1 &

cat <<EOF

CogniStock está listo:
  App de escritorio (administrador): se abre sola · admin@cognistock.cl
  Web (encargado y operativo):       http://localhost:5173 · encargado@cognistock.cl
  Contraseña de los 3 usuarios:      password
Registros en backend.log, frontend.log y escritorio.log. Ctrl+C para detener todo.
EOF
wait
