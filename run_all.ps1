# ==============================================================================
# HFT Prediction Markets - Orquestador Maestro de Integración Continua (Windows)
# Uso: .\run_all.ps1
# ==============================================================================
$ErrorActionPreference = "Stop" # Fail-Fast global equivalente a set -e

function Write-ColorMessage {
    param([string]$Message, [string]$Color)
    Write-Host $Message -ForegroundColor $Color
}

Write-ColorMessage "🚀 Iniciando Pipeline de HFT QA (Principal Engineer Level)..." "Yellow"

# 1. VERIFICACIÓN DE LINTING Y FORMATO (PYTHON)
Write-ColorMessage "`n[1/4] Ejecutando Linting y Auditoría de Código (Python)..." "Yellow"
if (Get-Command flake8 -ErrorAction SilentlyContinue) {
    try {
        flake8 slow_brain risk_control
        Write-ColorMessage "✅ Linting superado." "Green"
    } catch {
        Write-ColorMessage "❌ Fallo en el Linting. Corrige el código según PEP8 antes de continuar." "Red"
        exit 1
    }
} else {
    Write-ColorMessage "⚠️ Flake8 no instalado. Omitiendo la comprobación de código duro." "Yellow"
}

# 2. PRUEBAS UNITARIAS MATEMÁTICAS CUANTITATIVAS
Write-ColorMessage "`n[2/4] Ejecutando Test Cuantitativos y Batería de Criterios (Pytest)..." "Yellow"
try {
    # Ejecuta el módulo de Pytest usando el entorno virtual de forma segura
    & .\venv\Scripts\python.exe -m pytest risk_control\tests\ -v
    if ($LASTEXITCODE -ne 0) { throw "Pytest falló" }
    Write-ColorMessage "✅ Test Matemáticos e IPC aprobados matemáticamente." "Green"
} catch {
    Write-ColorMessage "❌ Fallaron las pruebas de Matemáticas Cuantitativas. Abortando Pipeline de Despliegue." "Red"
    exit 1
}

# 3. COMPILACIÓN DE C-LEVEL (RUST)
Write-ColorMessage "`n[3/4] Compilando el Motor de Latencia (Cerebro Rápido) en modo Release..." "Yellow"
Push-Location "fast_brain\rust_matcher"
if (Get-Command cargo -ErrorAction SilentlyContinue) {
    try {
        cargo test
        if ($LASTEXITCODE -ne 0) { throw "Cargo test falló" }
        cargo build --release
        if ($LASTEXITCODE -ne 0) { throw "Cargo build falló" }
        Write-ColorMessage "✅ Motor Zero-Copy Rust Compilado y Auditado." "Green"
    } catch {
        Write-ColorMessage "❌ Fallaron las aserciones de Rust o de compilación." "Red"
        exit 1
    }
} else {
    Write-ColorMessage "⚠️ Cargo/Rust no está instalado en este sistema. Omitiendo la reconstrucción C-level." "Red"
}
Pop-Location

# 4. LANZAMIENTO DEL ENTORNO LOCAL
Write-ColorMessage "`n[4/4] Levantando Arquitectura de Maqueta..." "Yellow"
if (Test-Path "demo_runner.py") {
    Write-ColorMessage "🟢 Iniciando orquestación de python (demo_runner.py)..." "Green"
    & .\venv\Scripts\python.exe demo_runner.py
} else {
    Write-ColorMessage "⚠️ No se encontró 'demo_runner.py'. Asegúrate de estar en el directorio raíz." "Red"
}
