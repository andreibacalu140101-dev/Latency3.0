import asyncio
import websockets
import json
import random

# Simularemos un proveedor de noticias (ej: Bloomberg, Polymarket, Reuters)
# que envía eventos en tiempo real.

news_events = [
    {"source": "Reuters", "headline": "Inflación sube 0.5% este mes", "timestamp_ms": None},
    {"source": "Bloomberg", "headline": "Resultados récord para el sector tecnológico", "timestamp_ms": None},
    {"source": "DirectFeed", "headline": "Reserva Federal anuncia recorte de tasas", "timestamp_ms": None},
    {"source": "Polymarket", "headline": "Crisis bancaria: banco principal reporta pérdidas", "timestamp_ms": None},
    {"source": "NoiseFeed", "headline": "El clima de hoy es soleado", "timestamp_ms": None}
]

async def news_server(websocket):
    print(f"[{asyncio.get_event_loop().time()}] Cliente conectado al simulador de noticias.")
    try:
        while True:
            # Esperar un tiempo aleatorio entre noticias (2 a 8 segundos)
            await asyncio.sleep(random.uniform(2.0, 8.0))
            
            # Elegir una noticia al azar
            news = random.choice(news_events).copy()
            # Marca de tiempo exacta en que se "emite" la noticia desde la fuente
            news['timestamp_ms'] = asyncio.get_event_loop().time() * 1000 
            
            message = json.dumps(news)
            print(f"Emmiting Event: {message}")
            await websocket.send(message)
    except websockets.exceptions.ConnectionClosed:
        print("Cliente desconectado.")

async def main():
    print("Iniciando News Feed Simulator en ws://localhost:8765")
    async with websockets.serve(news_server, "localhost", 8765):
        await asyncio.Future()  # run forever

if __name__ == "__main__":
    asyncio.run(main())
