#!/usr/bin/env bash
# ==============================================================================
# HFT Prediction Markets - Orquestador Maestro de Integración Continua (CI)
# ==============================================================================
set -e # Strict Mode: Finalizar inmediatamente si cualquier comando falla (Fail-Fast)

# Colores para Logs
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}🚀 Iniciando Pipeline de HFT QA (Principal Engineer Level)...${NC}"

# 1. VERIFICACIÓN DE LINTING Y FORMATO (PYTHON)
echo -e "\n${YELLOW}[1/4] Ejecutando Linting y Auditoría de Código (Python)...${NC}"
if command -v flake8 &> /dev/null; then
    flake8 slow_brain risk_control || { echo -e "${RED}❌ Fallo en el Linting. Corrige el código según PEP8 antes de continuar.${NC}"; exit 1; }
    echo -e "${GREEN}✅ Linting superado.${NC}"
else
    echo -e "${YELLOW}⚠️ Flake8 no instalado. Omitiendo la comprobación de código duro.${NC}"
fi

# 2. PRUEBAS UNITARIAS MATEMÁTICAS CUANTITATIVAS
echo -e "\n${YELLOW}[2/4] Ejecutando Test Cuantitativos y Batería de Criterios (Pytest)...${NC}"
# Comprobamos que el Framework (LMSR, Quarter-Kelly) y Chaos Engineering pasen.
pytest risk_control/tests/ -v || { echo -e "${RED}❌ Fallaron las pruebas de Matemáticas Cuantitativas. Abortando Pipeline de Despliegue.${NC}"; exit 1; }
echo -e "${GREEN}✅ Test Matemáticos e IPC aprobados matemáticamente.${NC}"

# 3. COMPILACIÓN DE C-LEVEL (RUST)
echo -e "\n${YELLOW}[3/4] Compilando el Motor de Latencia (Cerebro Rápido) en modo Release...${NC}"
cd fast_brain/rust_matcher
if command -v cargo &> /dev/null; then
    cargo test || { echo -e "${RED}❌ Fallaron las aserciones de memoria en Rust. Peligro de Ruina.${NC}"; exit 1; }
    cargo build --release || { echo -e "${RED}❌ Fallo de compilación estricta de Rust.${NC}"; exit 1; }
    echo -e "${GREEN}✅ Motor Zero-Copy Rust Compilado y Auditado.${NC}"
else
    echo -e "${RED}⚠️ Cargo/Rust no está instalado en este sistema. El pipeline ignorará la reconstrucción del binario HFT y utilizará el local/existente si es aplicable.${NC}"
fi
cd ../../

# 4. LANZAMIENTO DEL ENTORNO LOCAL
echo -e "\n${YELLOW}[4/4] Levantando Arquitectura de Maqueta...${NC}"
if [ -f "demo_runner.py" ]; then
    echo -e "${GREEN}🟢 Iniciando orquestación de python (demo_runner.py)...${NC}"
    # Ejecutamos el runner con PTY o salida estándar directa
    python demo_runner.py
else
    echo -e "${RED}⚠️ No se encontró 'demo_runner.py'. Asegúrate de estar en el directorio raíz.${NC}"
fi
