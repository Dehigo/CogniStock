#!/usr/bin/env bash
# Inicia CogniStock completo para presentar: base de datos, backend, frontend y app de escritorio.
#   bash run.sh              inicia todo (reutiliza lo que ya esté corriendo de CogniStock)
#   bash run.sh --reiniciar  además carga desde cero un año de datos de demostración (~1 minuto)
#   bash run.sh --detener    detiene el backend y el frontend de CogniStock
# Requiere haber ejecutado instalar.sh una vez. Ctrl+C cierra lo que este script inició.
# Nunca toca procesos de otros proyectos: si un puerto lo usa otro programa, avisa y se detiene.
set -e

RAIZ="$(cd "$(dirname "$0")" && pwd)"
PROYECTO="$RAIZ/Fase 2/Evidencias Proyecto"
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"

verde() { echo -e "\e[32m$1\e[0m"; }
rojo() { echo -e "\e[31m$1\e[0m"; }

# Proceso que escucha en un puerto (solo los del usuario; los de Docker no aparecen).
pid_en() { ss -ltnp "sport = :$1" 2>/dev/null | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2; }
en_uso() { ss -ltn "sport = :$1" 2>/dev/null | grep -q LISTEN; }
# Verdadero si el proceso que usa el puerto trabaja dentro de esta carpeta de CogniStock.
es_cognistock() {
  local pid; pid=$(pid_en "$1")
  [ -n "$pid" ] && [[ "$(readlink "/proc/$pid/cwd")" == "$PROYECTO"* ]]
}
ocupado_por_otro() {
  local pid; pid=$(pid_en "$1")
  rojo "El puerto $1 lo usa otro programa, no CogniStock:"
  [ -n "$pid" ] && echo "  pid $pid · $(readlink "/proc/$pid/cwd") · $(tr '\0' ' ' < "/proc/$pid/cmdline" | cut -c1-100)"
  echo "No se tocó nada. Ciérralo si puedes y vuelve a ejecutar run.sh."
  exit 1
}
esperar() {
  for i in $(seq 1 40); do curl -s -o /dev/null "$1" && return 0; sleep 1; done
  rojo "No respondió $1. Revisa $2"; exit 1
}

if [ "$1" = "--detener" ]; then
  for puerto in 8000 5173; do
    if es_cognistock $puerto; then kill "$(pid_en $puerto)" && echo "Detenido CogniStock en el puerto $puerto."; fi
  done
  exit 0
fi

# Al salir cierra todo lo que inició este script (su grupo de procesos); lo reutilizado sigue corriendo.
trap 'trap - EXIT INT TERM; echo; echo "CogniStock detenido."; kill 0' EXIT INT TERM

# 1. Base de datos (Docker)
echo "==> Base de datos"
cd "$PROYECTO/Backend"
PUERTO_DB=$(grep -E '^DB_PORT=' .env | cut -d= -f2); PUERTO_DB=${PUERTO_DB:-5432}
if en_uso "$PUERTO_DB"; then
  echo "Ya está corriendo en el puerto $PUERTO_DB."
else
  if docker info >/dev/null 2>&1; then DOCKER="docker"; else DOCKER="sudo docker"; fi
  $DOCKER compose up -d db
  sleep 3
fi

# 2. Backend
echo "==> Backend"
if es_cognistock 8000; then
  echo "Ya está corriendo (se reutiliza)."
elif en_uso 8000; then
  ocupado_por_otro 8000
else
  venv/bin/python manage.py runserver > "$RAIZ/backend.log" 2>&1 &
fi
esperar http://localhost:8000/api/health/ "$RAIZ/backend.log"

if [ "$1" = "--reiniciar" ]; then
  echo "==> Datos de demostración desde cero"
  venv/bin/python manage.py cargar_demo_grande --reiniciar
fi

# 3. Frontend
echo "==> Frontend"
cd "$PROYECTO/Frontend"
if es_cognistock 5173; then
  echo "Ya está corriendo (se reutiliza)."
elif en_uso 5173; then
  ocupado_por_otro 5173
else
  npm run dev > "$RAIZ/frontend.log" 2>&1 &
fi
esperar http://localhost:5173/ "$RAIZ/frontend.log"

# 4. App de escritorio (NW.js). La primera vez descarga NW.js (~100 MB).
echo "==> App de escritorio"
cd "$PROYECTO/Desktop"
if [ ! -x node_modules/.bin/nw ]; then
  npm install || { npm approve-scripts nw 2>/dev/null; npm install; }
fi
npm start > "$RAIZ/escritorio.log" 2>&1 &

# 5. Web del encargado en el navegador
command -v xdg-open >/dev/null && setsid xdg-open "http://localhost:5173" >/dev/null 2>&1 || true

verde "
CogniStock está listo para presentar:
  App de escritorio (administrador): admin@cognistock.cl
  Web en el navegador:               http://localhost:5173 · encargado@cognistock.cl
  Contraseña de los 3 usuarios:      password
Ctrl+C cierra lo que este script inició."
wait
