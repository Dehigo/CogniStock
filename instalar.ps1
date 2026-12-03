# Instala y levanta CogniStock en Windows 10/11 con un solo comando.
# Doble clic en instalar.bat, o en PowerShell:
#   irm https://raw.githubusercontent.com/Dehigo/CogniStock/main/instalar.ps1 | iex
# Se puede volver a ejecutar: lo que ya está instalado se salta.
# Los programas como docker o git escriben avisos normales en stderr: se revisa su código de salida.
$ErrorActionPreference = 'Continue'
$RepoUrl = 'https://github.com/Dehigo/CogniStock.git'

function Paso($texto) { Write-Host "`n==> $texto" -ForegroundColor Cyan }
function Correr($descripcion, [scriptblock]$bloque) {
  & $bloque
  if ($LASTEXITCODE -ne 0) { Write-Host "Falló: $descripcion" -ForegroundColor Red; Read-Host 'Enter para salir'; exit 1 }
}
function Recargar-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Instalar($comando, $id) {
  if (-not (Get-Command $comando -ErrorAction SilentlyContinue)) {
    Write-Host "Instalando $id..."
    winget install -e --id $id --accept-source-agreements --accept-package-agreements --silent | Out-Null
    Recargar-Path
  }
}

# 1. Programas necesarios: Git, Python, Node.js y Docker Desktop
Paso 'Revisando programas necesarios'
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
  Write-Host 'Falta winget (App Installer de Microsoft Store). Instálalo y vuelve a ejecutar.' -ForegroundColor Red; exit 1
}
Instalar 'git' 'Git.Git'
py -3.12 --version 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Instalando Python 3.12...'
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements --silent | Out-Null
  Recargar-Path
}
Instalar 'node' 'OpenJS.NodeJS.LTS'
Instalar 'docker' 'Docker.DockerDesktop'

# Docker Desktop debe estar abierto. La primera vez puede pedir reiniciar el PC (WSL).
Paso 'Esperando a Docker Desktop'
$listo = $false
docker info 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) { $listo = $true }
if (-not $listo) {
  $exe = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
  if (Test-Path $exe) { Start-Process $exe }
  for ($i = 0; $i -lt 60 -and -not $listo; $i++) {
    Start-Sleep -Seconds 3
    docker info 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $listo = $true }
  }
}
if (-not $listo) {
  Write-Host 'Docker no respondió. Abre Docker Desktop (acepta sus condiciones; si lo pide, reinicia el PC) y vuelve a ejecutar este script.' -ForegroundColor Red
  Read-Host 'Enter para salir'; exit 1
}

# 2. Código: usa esta carpeta si el script está dentro del repositorio; si no, lo descarga.
Paso 'Obteniendo el código'
$Raiz = $PSScriptRoot
if (-not $Raiz -or -not (Test-Path (Join-Path $Raiz 'Fase 2\Evidencias Proyecto'))) {
  $Raiz = Join-Path $HOME 'CogniStock'
  if (Test-Path (Join-Path $Raiz '.git')) { git -C $Raiz pull -q } else { git clone -q $RepoUrl $Raiz }
}
$Proyecto = Join-Path $Raiz 'Fase 2\Evidencias Proyecto'
$Backend = Join-Path $Proyecto 'Backend'
$Frontend = Join-Path $Proyecto 'Frontend'
Set-Location $Backend

# 3. Variables de entorno del backend (solo la primera vez)
if (-not (Test-Path '.env')) {
  Paso 'Creando Backend\.env'
  $clave = py -3.12 -c "import secrets; print(secrets.token_urlsafe(50))"
  $groq = Read-Host 'Clave de Groq para el asistente IA (Enter para omitir)'
  $lineas = Get-Content '.env.example' | ForEach-Object {
    $_ -replace '^SECRET_KEY=.*', "SECRET_KEY=$clave" `
       -replace '^DB_NAME=.*', 'DB_NAME=CogniStockDB' `
       -replace '^DB_USER=.*', 'DB_USER=cognistock_admin' `
       -replace '^DB_PASSWORD=.*', 'DB_PASSWORD=password' `
       -replace '^GROQ_API_KEY=.*', "GROQ_API_KEY=$groq"
  }
  # Sin BOM: Django no leería bien la primera línea.
  # Si el PC ya tiene un PostgreSQL propio en 5432, la base de CogniStock usa 5433.
  if (Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue) {
    $lineas = $lineas -replace '^DB_PORT=.*', 'DB_PORT=5433'
  }
  [IO.File]::WriteAllLines((Join-Path $Backend '.env'), $lineas, (New-Object Text.UTF8Encoding $false))
}

# 4. Base de datos
Paso 'Levantando PostgreSQL en Docker'
Correr 'levantar PostgreSQL (¿el puerto 5432 está ocupado?)' { docker compose up -d db }
for ($i = 0; $i -lt 30; $i++) {
  docker compose exec -T db pg_isready -U cognistock_admin 2>$null | Out-Null
  if ($LASTEXITCODE -eq 0) { break }
  Start-Sleep -Seconds 2
}

# 5. Backend
Paso 'Instalando el backend'
if (-not (Test-Path 'venv\Scripts\python.exe')) { Correr 'crear el entorno de Python' { py -3.12 -m venv venv } }
$Python = Join-Path $Backend 'venv\Scripts\python.exe'
& $Python -m pip install -q --upgrade pip
Correr 'instalar dependencias de Python' { & $Python -m pip install -q -r requirements.txt }
Correr 'migrar la base de datos' { & $Python manage.py migrate -v 0 }
Correr 'cargar los datos de demostración' { & $Python manage.py cargar_demo_grande }

# 6. Frontend
Paso 'Instalando el frontend'
Set-Location $Frontend
Correr 'instalar dependencias del frontend' { npm install --silent }

# 7. Arrancar todo, cada parte en su propia ventana
Paso 'Iniciando CogniStock'
Start-Process powershell -WorkingDirectory $Backend -ArgumentList '-NoExit', '-Command', ".\venv\Scripts\python.exe manage.py runserver"
Start-Process powershell -WorkingDirectory $Frontend -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', 'npm run dev'
Start-Sleep -Seconds 8
Start-Process 'http://localhost:5173'

Write-Host @"

CogniStock está corriendo (cierra las dos ventanas nuevas para detenerlo):
  Web (encargado y operativo):  http://localhost:5173
  Panel del administrador:      http://localhost:5173/?escritorio
  API:                          http://localhost:8000/api/
Usuarios: admin@cognistock.cl, encargado@cognistock.cl, vendedor@cognistock.cl (contraseña: password)
"@ -ForegroundColor Green
