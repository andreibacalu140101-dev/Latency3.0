import ccxt
import pandas as pd
import time
from datetime import datetime
import os
from typing import Optional, List

# Ruta para guardar el archivo parquet
DATA_PATH = os.path.join(os.path.dirname(__file__), 'btc_usdt_1m.parquet')

def fetch_historical_ohlcv(symbol: str = 'BTC/USDT', timeframe: str = '1m', days_back: int = 14) -> pd.DataFrame:
    """
    Descarga datos OHLCV históricos desde Binance de forma paginada para evadir límites.
    
    Args:
        symbol (str): El par de trading a descargar.
        timeframe (str): Resolución (ej. '1m', '5m', '1h').
        days_back (int): Cuántos días históricos recuperar desde hoy.
        
    Returns:
        pd.DataFrame: DataFrame con columnas optimizadas y timestamps.
    """
    print(f"📥 Iniciando descarga de {symbol} ({timeframe}) por los últimos {days_back} días...")
    
    exchange = ccxt.binance({
        'enableRateLimit': True,
    })
    
    # Calcular marcas de tiempo (ms)
    now_ms = exchange.milliseconds()
    start_ms = now_ms - (days_back * 24 * 60 * 60 * 1000)
    
    all_ohlcv: List[list] = []
    
    # Binance devuelve hasta 1000 velas máximo por request de fetch_ohlcv
    current_ms = start_ms
    limit = 1000 
    
    while current_ms < now_ms:
        try:
            # Fetch data
            data = exchange.fetch_ohlcv(symbol, timeframe, since=current_ms, limit=limit)
            if not data:
                break
            
            all_ohlcv.extend(data)
            
            # Actualizar el cursor temporal (última vela timestamp + 1 milisegundo)
            current_ms = data[-1][0] + 1
            
            # Feedback al usuario
            last_date = datetime.fromtimestamp(data[-1][0]/1000.0)
            print(f"✅ Descargado hasta: {last_date} ({len(all_ohlcv)} velas en memoria)")
            
            # Respetar rate limit (ya manejado internamente por ccxt pero por precaución)
            time.sleep(exchange.rateLimit / 1000)
            
        except Exception as e:
            print(f"⚠️ Error en la descarga: {e}. Reintentando en 5 seg...")
            time.sleep(5)
            
    # Crear DataFrame
    df = pd.DataFrame(all_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    
    # Optimizar Tipos de Datos para manejo masivo en memoria
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    df['open'] = df['open'].astype('float32')
    df['high'] = df['high'].astype('float32')
    df['low'] = df['low'].astype('float32')
    df['close'] = df['close'].astype('float32')
    df['volume'] = df['volume'].astype('float32')
    
    # Asegurar que está ordenado y sin duplicados
    df.drop_duplicates(subset=['timestamp'], inplace=True)
    df.sort_values('timestamp', inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    return df

def update_data_lake():
    """Descarga los datos y los guarda en formato Parquet (altamente optimizado)."""
    df = fetch_historical_ohlcv('BTC/USDT', '1m', days_back=30)
    
    print(f"\n💾 Guardando {len(df)} registros en formato Parquet...")
    
    # Utilizar pyarrow para comprimir y guardar ultra rápido
    df.to_parquet(DATA_PATH, engine='pyarrow', index=False)
    
    print(f"🚀 Data Lake actualizado con éxito: {DATA_PATH}")
    print(df.head())
    print("...")
    print(df.tail())

if __name__ == "__main__":
    update_data_lake()
