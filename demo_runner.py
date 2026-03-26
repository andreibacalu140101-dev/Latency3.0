import subprocess
import time
import sys
import os

print("="*60)
print("  🚀 DEMOSTRACIÓN SISTEMA HFT (3 CAPAS) INICIANDO 🚀")
print("="*60)

base_dir = os.path.dirname(__file__)

# 1. Configurar DB (Cerebro Lento - Setup)
print("\n[CAPA 1: CEREBRO LENTO]")
print("1.1. Inicializando Data Lake...")
subprocess.run([sys.executable, os.path.join(base_dir, 'slow_brain', 'data_lake', 'init_db.py')])

# 2. Generar Reglas NLP (Cerebro Lento - Processing)
print("\n1.2. Módulo NLP: Analizando noticias y generando reglas de predicción...")
subprocess.run([sys.executable, os.path.join(base_dir, 'slow_brain', 'rule_generator', 'generate_rules.py')])
time.sleep(1)

# 3. Lanzar Exchange/News Feed Simulado (Proceso Secundario)
print("\n[CAPA 2 & 3: CEREBRO RÁPIDO Y CONTROL DE RIESGO]")
print("Lanzando servidor de WebSockets (Exchange)...")
exchange_process = subprocess.Popen([sys.executable, os.path.join(base_dir, 'fast_brain', 'feed_listener', 'simulated_exchange.py')])
time.sleep(2) # Dar tiempo al server para levantar

# 4. Lanzar el Matcher Ultrarrápido (Conectado al feed y la DB de riesgos en memoria)
print("Iniciando Matcher (Cargando JSON a memoria RAM y conectando al feed)...")
matcher_process = subprocess.Popen([sys.executable, os.path.join(base_dir, 'fast_brain', 'matcher', 'fast_matcher.py')])

# 5. Opcional: Kill-Switch guardián en otro proceso (lo saltaré aquí para no inundar consola)
# ks_process = subprocess.Popen([sys.executable, os.path.join(base_dir, 'risk_control', 'kill_switch', 'watchdog.py')])

print("\n(Demo en ejecución. Pulsa Ctrl+C para detener y ver latencias...)")

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\nDeteniendo sistema...")
    exchange_process.terminate()
    matcher_process.terminate()
    print("Demo Finalizada Exitosamente.")
