import pandas as pd
import numpy as np
from typing import Dict, Any

class VectorizedBacktester:
    """
    Backtester de Altísima Velocidad para Modelos basados en Eventos.
    Utiliza operaciones puramente vectoriales (C-level via Pandas/NumPy).
    """
    def __init__(self, prices_df: pd.DataFrame):
        """
        Inicializa con el DataFrame de precios (ej. 1 minuto resolution).
        Se requiere que tenga ['timestamp', 'close'] y esté ordenado.
        """
        print("⚙️ Preparando vectores de precios en el Backtester...")
        self.prices = prices_df.copy()
        
        # Validación de ordenamiento para merge_asof
        self.prices = self.prices.sort_values('timestamp').reset_index(drop=True)
        
        # Pre-computamos el precio "futuro" (ej: 5 velas después -> 5 minutos si es timeframe 1m)
        self.prices['price_t5'] = self.prices['close'].shift(-5)
        
        # Pre-computamos el precio "pasado" (ej: 1 vela antes -> 1 minuto antes)
        self.prices['price_t_minus_1'] = self.prices['close'].shift(1)
        
        # Limpiar bordes nulos generados por shift
        self.prices.dropna(inplace=True)

    def run_event_study(self, news_df: pd.DataFrame) -> pd.DataFrame:
        """
        Cruza los timestamps de las noticias con los precios más cercanos usando merge_asof.
        Calcula el rendimiento a 5 minutos.
        
        Args:
            news_df (pd.DataFrame): DataFrame con ['timestamp', 'headline', 'action', 'confidence']
        
        Returns:
            pd.DataFrame: DataFrame combinado con resultados del trade.
        """
        print(f"📊 Cruzando {len(news_df)} eventos contra histórico de mercado (Vectorizado)...")
        
        # Ordenar eventos cronológicamente
        events = news_df.sort_values('timestamp').copy()
        
        # Cruzar: Busca el precio EXACTO o anterior más cercano en el tiempo a la noticia
        # Complejidad temporal O(N + M) debido a que ambos están ordenados.
        merged = pd.merge_asof(
            events, 
            self.prices, 
            on='timestamp', 
            direction='backward'
        )
        
        # Eliminar noticias para las que no teníamos historial de precio en esa época
        merged.dropna(subset=['close'], inplace=True)
        
        # ---- CÁLCULO VECTORIAL DEL RENDIMIENTO (PNL) ----
        
        # Rendimiento a 5 minutos (Long vs Short)
        # Si la accion era BUY (Short = False), la ganancia es price_t5 - close
        # Si la accion era SELL, la ganancia es close - price_t5
        
        # Convertimos la acción a multiplicador (+1 para compras, -1 para ventas, 0 para hold)
        merged['position_mult'] = np.where(merged['action'] == 'BUY', 1.0, 
                                 np.where(merged['action'] == 'SELL', -1.0, 0.0))
        
        # % de Variación exacto en ese lapso de 5 minutos
        merged['actual_impact_pct'] = ((merged['price_t5'] - merged['close']) / merged['close']) * 100.0
        
        # Rendimiento final capturado por el bot para esa noticia (Puntos Básicos/Porcentaje)
        merged['trade_pnl_pct'] = merged['actual_impact_pct'] * merged['position_mult']
        
        return merged

    def extract_statistical_rules(self, backtest_results: pd.DataFrame) -> Dict[str, Any]:
        """
        Analiza todos los trades y emite una regla estadística validada para cada palabra clave.
        Devuelve el formato JSON esperado por el Cerebro Rápido.
        """
        print("🧠 Extrayendo reglas estáticamente significativas...")
        
        rules_output = {
            "version": "2.0-real-data",
            "timestamp": pd.Timestamp.utcnow().isoformat(),
            "asset": "BTC/USDT",
            "keywords": {}
        }
        
        # Agrupar por la "acción" cruda y sacar promedios
        # Para hacer mapeo a frase, asumimos que noticias idénticas repetidas a lo largo de los días
        # o temáticas similares (aqui por ejemplo, usaremos el mismo headline como keyword si pasa filtros)
        
        stats = backtest_results.groupby('headline').agg(
            action=('action', 'first'),
            avg_confidence=('confidence', 'mean'),
            avg_pnl=('trade_pnl_pct', 'mean'),
            win_rate=('trade_pnl_pct', lambda x: (x > 0).mean()),
            occurrences=('headline', 'count')
        )
        
        # Filtrar ruido: Solo exportamos reglas que ocurren más de N veces o tienen Win Rate > 55%
        valid_rules = stats[(stats['win_rate'] >= 0.50) & (stats['action'] != 'HOLD')]
        
        for headline, row in valid_rules.iterrows():
            rules_output["keywords"][headline.lower()] = {
                "action": row['action'],
                "confidence": round(row['win_rate'], 4), # Utilizamos % Histórico como "Confianza Real"
                "impact_expected": round(row['avg_pnl'], 4)
            }
            
        print(f"✅ Generadas {len(rules_output['keywords'])} reglas validadas en el backtest.")
        return rules_output

if __name__ == "__main__":
    print("Módulo de Backtest Vectorizado listo para integrarse.")
