import MetaTrader5 as mt5
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from datetime import datetime, timedelta
import os

class MT5DataFetcher:
    """
    Descarga datos históricos desde cualquier Broker conectado a MetaTrader 5 localmente.
    Convierte M1 (1 Minuto) u OHLCV a formato Parquet para el Cerebro Lento.
    Ideal para Cuentas Demo de Forex, Metales o Índices (EURUSD, XAUUSD, US30).
    """
    def __init__(self):
        # Inicializa la conexión con el Terminal MT5 abierto en la PC
        if not mt5.initialize():
            print(f"❌ Fallo al inicializar MT5. Asegúrate de tener el terminal abierto. Error: {mt5.last_error()}")
            quit()
        print(f"✅ Conectado a MetaTrader 5: {mt5.terminal_info().company}")

    def fetch_m1_history(self, symbol: str, days_back: int = 30, output_dir: str = "."):
        """
        Descarga barras de 1 minuto del símbolo requerido.
        """
        # Verificamos si el símbolo existe en el broker
        if not mt5.symbol_select(symbol, True):
            print(f"❌ El símbolo {symbol} no está disponible en este Broker.")
            mt5.shutdown()
            quit()

        print(f"📥 Descargando {days_back} días de historial M1 para {symbol}...")
        
        utc_to = datetime.now()
        utc_from = utc_to - timedelta(days=days_back)
        
        # OBTENCIÓN DE DATOS C-LEVEL M1 (MT5 TIMEFRAME_M1)
        rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, utc_from, utc_to)
        
        if rates is None or len(rates) == 0:
            print(f"⚠️ No se encontraron datos para {symbol}. ¿Mercado cerrado o sin historial?")
            mt5.shutdown()
            return None

        # Convertir a DataFrame Rápido
        df = pd.DataFrame(rates)
        
        # MT5 entrega el tiempo en segundos (timestamp UNIX)
        df['timestamp'] = pd.to_datetime(df['time'], unit='s')
        
        # Renombrar columnas al estándar de nuestro Backtester (Open, High, Low, Close, Volume)
        df = df[['timestamp', 'open', 'high', 'low', 'close', 'tick_volume']]
        df = df.rename(columns={'tick_volume': 'volume'})
        
        # Guardar en Parquet (C-Level Zero Copy format para la DB)
        os.makedirs(output_dir, exist_ok=True)
        filename = os.path.join(output_dir, f"{symbol.replace('/', '')}_1m_mt5.parquet")
        
        table = pa.Table.from_pandas(df)
        pq.write_table(table, filename, compression='snappy')
        
        print(f"💾 Guardados {len(df)} registros M1 en: {filename}")
        mt5.shutdown()
        
        return filename

if __name__ == "__main__":
    fetcher = MT5DataFetcher()
    # EURUSD suele estar siempre disponible en todos los brokers. 
    # Cambia por "BTCUSD" o "BTCUSD.p" según el sufijo exacto de tu broker demo.
    symbol_to_fetch = "EURUSD" 
    
    # Busca 30 días pasados
    fetcher.fetch_m1_history(
        symbol=symbol_to_fetch, 
        days_back=30, 
        output_dir=os.path.dirname(os.path.abspath(__file__))
    )
