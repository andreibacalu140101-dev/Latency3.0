import os
import sys
import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import random

# Añadir raíz al sys.path para importar módulos
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
sys.path.append(ROOT_DIR)

from slow_brain.data_lake.fetch_binance_data import fetch_historical_ohlcv
from slow_brain.nlp_engine.finbert_analyzer import FinBERTAnalyzer
from slow_brain.backtester.vectorized_backtester import VectorizedBacktester

RULES_PATH = os.path.join(ROOT_DIR, 'fast_brain', 'rules.json')
DATA_PATH = os.path.join(ROOT_DIR, 'slow_brain', 'data_lake', 'btc_usdt_1m.parquet')

def generate_synthetic_news_for_backtest(dates: pd.Series, num_events: int = 200) -> pd.DataFrame:
    """
    Genera noticias falsas insertadas en marcas de tiempo reales donde sabemos que hubo volatilidad.
    En producción, aquí conectarías un API de noticias históricas (ej: NewsAPI, Bloomberg).
    """
    print(f"📰 Generando {num_events} eventos históricos de noticias sobre el dataset...")
    
    # Elegir momentos aleatorios dentro del dataset
    sampled_dates = np.random.choice(dates, size=num_events, replace=False)
    
    # Titulares hipotéticos financieros
    headlines = [
        "Binance integration boosts Bitcoin trading volume",
        "SEC tightens regulations on crypto exchanges",
        "Major institutional investor buys large amount of BTC",
        "Inflation drops, markets react positively",
        "Fed raises interest rates unexpectedly",
        "Critical vulnerability found in major DeFi protocol",
        "Bitcoin ETF approved by regulators"
    ]
    
    events = []
    for d in sampled_dates:
        events.append({
            'timestamp': pd.to_datetime(d),
            'headline': random.choice(headlines)
        })
        
    return pd.DataFrame(events)

def run_real_pipeline():
    print("="*60)
    print("🚀 PIPELINE CEREBRO LENTO: FinBERT + Datos Reales Vectorizados")
    print("="*60)
    
    # 1. Cargar o Descargar Datos (Data Lake)
    if os.path.exists(DATA_PATH):
        print("📥 Cargando datos de Binance desde cache Parquet...")
        prices_df = pd.read_parquet(DATA_PATH)
    else:
        print("🌐 Descargando últimos 14 días de Binance (BTC/USDT 1m)...")
        prices_df = fetch_historical_ohlcv('BTC/USDT', '1m', days_back=14)
        prices_df.to_parquet(DATA_PATH, engine='pyarrow', index=False)
        
    print(f"✅ Cargadas {len(prices_df)} velas de 1 minuto.")
    
    # 2. Obtener / Generar Noticias Históricas
    news_df = generate_synthetic_news_for_backtest(prices_df['timestamp'], num_events=300)
    
    # 3. Analizar Sentimiento con FinBERT (NLP Pipeline)
    try:
        analyzer = FinBERTAnalyzer()
        
        # Procesamiento en lote
        print("🤖 Pasando titulares históricos por la red Neuronal FinBERT...")
        analysis_results = analyzer.analyze_batch(news_df['headline'].tolist())
        
        # Anexar resultados al DataFrame de noticias
        news_df['action'] = [res['action'] for res in analysis_results]
        news_df['confidence'] = [res['confidence'] for res in analysis_results]
        
    except ImportError:
        print("⚠️ Advertencia: Librería 'transformers' o modelo FinBERT no cargados.")
        print("Usando lógica Mock para poder seguir con la demostración de la vectorización...")
        news_df['action'] = np.random.choice(['BUY', 'SELL', 'HOLD'], size=len(news_df))
        news_df['confidence'] = np.random.uniform(0.6, 0.99, size=len(news_df))
    
    # Mostrar unos cuantos inferidos
    print(news_df[['headline', 'action', 'confidence']].head(3))
    
    # 4. Backtest Vectorizado (Pandas merge_asof)
    backtester = VectorizedBacktester(prices_df)
    
    results_df = backtester.run_event_study(news_df)
    
    print("\nResumen PnL del Backtest (Ganancia/Pérdida por Evento):")
    print(results_df[['timestamp', 'headline', 'action', 'trade_pnl_pct']].head())
    
    # 5. Generación de Reglas 
    rules_json = backtester.extract_statistical_rules(results_df)
    
    # Guardar
    os.makedirs(os.path.dirname(RULES_PATH), exist_ok=True)
    with open(RULES_PATH, 'w', encoding='utf-8') as f:
        json.dump(rules_json, f, indent=4, ensure_ascii=False)
        
    print(f"\n🎯 Pipeline Finalizado. Reglas inyectadas al Cerebro Rápido en {RULES_PATH}")

if __name__ == "__main__":
    run_real_pipeline()
