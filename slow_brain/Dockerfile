# Se requiere Python pesado con C-bindings para PyArrow, Pandas y Torch
FROM python:3.10-slim-bullseye

WORKDIR /app

# Instalar dependencias del SO necesarias para Machine Learning
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements primero
COPY requirements.txt .

# Instalar los pesados de IA y Pandas sin cache de pip (Ahorra espacio)
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el cerebo lento
COPY data_lake/ ./data_lake/
COPY nlp_engine/ ./nlp_engine/
COPY backtester/ ./backtester/
COPY rule_generator/ ./rule_generator/

# Script que corre el pipeline completo
# El contenedor estará corriendo como un Cron-Job o proceso regular 
# que actualiza el rules.json periódicamente en volumen compartido.
CMD ["python", "-u", "rule_generator/generate_rules_real.py"]
