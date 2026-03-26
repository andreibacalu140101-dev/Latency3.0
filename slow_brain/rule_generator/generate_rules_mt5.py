import sys
import os
import pandas as pd
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nlp_engine.finbert_analyzer import FinbertAnalyzer
from backtester.vectorized_backtester import FastVectorizedBacktester
import json

def generate_mt5_demo_rules(symbol="EURUSD"):
    print(f"🚀 Iniciando Pipeline de Entrenamiento con MT5 para {symbol}...")
    
    # 1. Rutas
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mt5_data_path = os.path.join(base_dir, "data_lake", f"{symbol}_1m_mt5.parquet")
    
    if not os.path.exists(mt5_data_path):
        print(f"❌ No se encontró el dataset Parquet de MT5: {mt5_data_path}")
        print("💡 Por favor ejecuta 'python slow_brain/data_lake/fetch_mt5_data.py' primero con el terminal MT5 abierto.")
        return

    # 2. Dataset Ficticio de Noticias 
    # (En la vida real se paga a Bloomberg/Eikon, aquí simulamos noticias de EURUSD/Forex)
    print("📝 Generando/Cargando Dataset de Noticias (Demo)...")
    fake_news = [
         {"timestamp": datetime.now() - pd.Timedelta(days=2), "headline": "ECB raises interest rates aggressively"},
         {"timestamp": datetime.now() - pd.Timedelta(days=5), "headline": "US Inflation drops surprisingly causing dollar dump"},
         {"timestamp": datetime.now() - pd.Timedelta(days=10), "headline": "Eurozone economy enters brief recession"},
         {"timestamp": datetime.now() - pd.Timedelta(days=1), "headline": "Federal Reserve signals pause in rate hikes soon"},
    ]
    news_df = pd.DataFrame(fake_news)

    # 3. NLP Analysis
    print("🧠 Procesando Sentimiento FinBERT (AI)...")
    analyzer = FinbertAnalyzer()
    news_df['sentiment'], news_df['confidence'] = zip(*news_df['headline'].apply(analyzer.analyze_headline))

    # 4. Backtesting Vectorizado
    backtester = FastVectorizedBacktester(mt5_data_path)
    bkt_results = backtester.run_backtest(news_df, time_horizon_minutes=15) # Forex a vaces requiere más tiempo 15m

    # 5. Exportar Reglas
    rules_dict = {
        "asset": symbol,
        "keywords": {}
    }
    
    for _, row in bkt_results.iterrows():
        # Extracción simple de la palabra clave más rara/larga para generar la regla
        words = [w for w in row['headline'].split() if len(w) > 5]
        if not words:
            continue
            
        keyword = words[0].lower() # Ej: "aggressively" o "recession"
        
        if row['confidence'] > 0.60:
            rules_dict["keywords"][keyword] = {
                # Invertido: Si la noticia es buena para USD, vendemos EURUSD. 
                # (Lógica dummy Forex para demostración)
                "action": "BUY" if row['sentiment'] == "Positive" else "SELL",
                "confidence": round(row['confidence'], 4),
                "impact_expected": round(row['trade_pnl_pct'] if not pd.isna(row['trade_pnl_pct']) else 0.005, 4)
            }

    # Guardamos en la memoria compartida del Cerebro Rápido
    out_path = os.path.join(os.path.dirname(base_dir), "fast_brain", "rules.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    
    with open(out_path, 'w') as f:
        json.dump(rules_dict, f, indent=4)
        
    print(f"🎯 Reglas MT5 exportadas al Cerebro Rápido: {out_path}")

if __name__ == "__main__":
    generate_mt5_demo_rules("EURUSD")
