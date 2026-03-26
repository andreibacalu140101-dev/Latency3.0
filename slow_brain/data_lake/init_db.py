import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import random
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'historical_data.db')

def setup_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Tabla de noticias
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS news (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME,
        headline TEXT,
        source TEXT
    )
    ''')
    
    # Tabla de precios (milisegundos)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS prices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME,
        asset TEXT,
        price REAL
    )
    ''')
    
    conn.commit()
    return conn

def populate_mock_data(conn):
    cursor = conn.cursor()
    
    # Si ya hay datos, salir
    cursor.execute("SELECT COUNT(*) FROM news")
    if cursor.fetchone()[0] > 0:
        print("Data Lake ya contiene datos.")
        return

    print("Generando datos mock para el Data Lake...")
    
    base_time = datetime.now() - timedelta(days=30)
    
    headlines_bullish = [
        "Inflación baja sorpresivamente al 2%",
        "Reserva Federal anuncia recorte de tasas",
        "Resultados récord para el sector tecnológico",
        "Acuerdo comercial histórico firmado hoy"
    ]
    
    headlines_bearish = [
        "Inflación sube 0.5% este mes",
        "Escalada de tensiones geopolíticas en Medio Oriente",
        "Desempleo alcanza cifras preocupantes",
        "Crisis bancaria: banco principal reporta pérdidas"
    ]
    
    news_data = []
    prices_data = []
    
    current_price = 100.0
    
    for i in range(100):
        # Cada noticia ocurre en un momento
        news_time = base_time + timedelta(hours=i*6)
        
        is_bullish = random.choice([True, False])
        headline = random.choice(headlines_bullish if is_bullish else headlines_bearish)
        
        news_data.append((news_time, headline, 'ReutersMock'))
        
        # Precio exacto en ese milisegundo anterior a la noticia
        prices_data.append((news_time - timedelta(milliseconds=50), 'ASSET_X', current_price))
        
        # El precio reacciona (Sube si es bullish, baja si es bearish)
        impact = random.uniform(0.5, 2.0)
        if is_bullish:
            current_price += impact
        else:
            current_price -= impact
            
        # Precio posterior a la noticia (1 segundo despues)
        prices_data.append((news_time + timedelta(seconds=1), 'ASSET_X', current_price))

    cursor.executemany("INSERT INTO news (timestamp, headline, source) VALUES (?, ?, ?)", news_data)
    cursor.executemany("INSERT INTO prices (timestamp, asset, price) VALUES (?, ?, ?)", prices_data)
    
    conn.commit()
    print(f"Insertadas {len(news_data)} noticias y {len(prices_data)} ticks de precio.")

if __name__ == "__main__":
    conn = setup_db()
    populate_mock_data(conn)
    conn.close()
    print("Data Lake inicializado correctamente en sqlite.")
