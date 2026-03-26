.PHONY: all test build run

all: test build run

test:
	@echo "🧪 Ejecutando Pytest en Criterios Kelly y Chaos Engineering..."
	venv/bin/python -m pytest risk_control/tests/ -v
	@echo "🧪 Testeando Punteros Crudos y Borrow Checker en Rust..."
	cd fast_brain/rust_matcher && cargo test

build:
	@echo "🔨 Compilando el Binario C-Level (Rust HFT Engine)..."
	cd fast_brain/rust_matcher && cargo build --release

run:
	@echo "🟢 Levantando Infraestructura Completa (Python + IPC + Rust)..."
	venv/bin/python demo_runner.py
