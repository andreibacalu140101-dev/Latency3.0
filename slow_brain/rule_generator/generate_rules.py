import json
import os

# Simularemos un backtesting ultra rápido: Si la palabra clave X aparece en las noticias, ¿la media del mercado subió o bajó?
# En un sistema real esto usaría el db creado y NLP real (HuggingFace/Spacy)
# Aquí generaremos el archivo de reglas final para la maqueta

RULES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'fast_brain', 'rules.json')

def analyze_and_generate_rules():
    print("Iniciando capa de Análisis ('Cerebro Lento')...")
    print("1. Extrayendo millones de noticias del Data Lake...")
    # Mocking el proceso...
    print("2. Corriendo NLP engine sobre titulares históricos...")
    print("3. Ejecutando Backtester para ver reacción de precios...")
    
    # Después de todo el "análisis pesado", emitimos nuestras certezas absolutas
    rules = {
        "version": "1.0",
        "timestamp": "2026-03-14T00:00:00Z",
        "asset": "ASSET_X",
        "keywords": {
            "inflación sube": {"action": "SELL", "confidence": 0.85, "impact_expected": -1.5},
            "inflación baja": {"action": "BUY", "confidence": 0.90, "impact_expected": 2.0},
            "recorte de tasas": {"action": "BUY", "confidence": 0.95, "impact_expected": 3.5},
            "escalada de tensiones": {"action": "SELL", "confidence": 0.75, "impact_expected": -2.0},
            "récord": {"action": "BUY", "confidence": 0.60, "impact_expected": 1.0},
            "pérdidas": {"action": "SELL", "confidence": 0.80, "impact_expected": -2.5}
        }
    }
    
    # Guardamos en la carpeta del Cerebro Rápido para que la cargue en RAM
    os.makedirs(os.path.dirname(RULES_PATH), exist_ok=True)
    with open(RULES_PATH, 'w', encoding='utf-8') as f:
        json.dump(rules, f, indent=4, ensure_ascii=False)
        
    print(f"4. Reglas generadas y exportadas a {RULES_PATH}")
    print("El Cerebro Rápido ahora tiene su 'munición' lista.")

if __name__ == "__main__":
    analyze_and_generate_rules()
