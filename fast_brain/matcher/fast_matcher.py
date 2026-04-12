import asyncio
import websockets
import json
import time
import os
import sys

# Agregar al path para importar el riesgo
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from risk_control.kelly_calculator.kelly import PredictionMarketRiskManager

RULES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'fast_brain', 'rules.json')

class FastMatcher:
    def __init__(self):
        self.rules = {}
        self.asset = ""
        self.risk_manager = PredictionMarketRiskManager(liquidity_b=100.0)
        self.load_rules()
        
    def load_rules(self):
        """Carga en memoria el JSON ultraligero generado por el Cerebro Lento"""
        print(f"Cargando reglas desde {RULES_PATH}...")
        try:
            with open(RULES_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.rules = data.get("keywords", {})
                self.asset = data.get("asset", "UNKNOWN")
            print(f"Reglas cargadas: {len(self.rules)} patrones en RAM.")
        except FileNotFoundError:
            print("ERROR: Archivo rules.json no encontrado. Debes correr el Cerebro Lento primero.")
            sys.exit(1)

    async def connect_to_feed(self, uri="ws://localhost:8765"):
        print(f"📡 Conectando al feed de mercado en {uri}...")
        try:
            async with websockets.connect(uri) as websocket:
                print("✅ Conectado al simulador de exchange. Esperando noticias...")
                while True:
                    message = await websocket.recv()
                    # El reloj empieza a correr... (Microsegundos)
                    t0 = time.perf_counter_ns() 
                    
                    self.process_event(message, t0)
                    
        except Exception as e:
            print(f"🔴 Error de conexión al feed: {e}")
            
    def process_event(self, message_str: str, t0: int):
        try:
            event = json.loads(message_str)
            if not isinstance(event, dict):
                return  # Ignorar JSON válido pero no-objeto (null, array, scalar)
            headline = event.get('headline', '') or ''
            headline = headline.lower() if isinstance(headline, str) else ''
            event_timestamp = event.get('timestamp_ms')
            
            # Buscar coincidencia (Match) en O(1) si es dict exacto, 
            # o búsqueda rápida de subcadenas si son reglas simples.
            # Para latencia ultra-baja, en C++ usaríamos un Trie o Aho-Corasick.
            # Aquí hacemos substring search simple.
            
            for keyword, rule in self.rules.items():
                if keyword in headline:
                    t_match = time.perf_counter_ns()
                    
                    # 1. Match encontrado -> EV > 0 (Prediction Markets)
                    # Usamos el Quarter-Kelly sobre la confianza de la regla para simular el apalancamiento.
                    
                    p_market = 0.50 # Precio dummy del mercado para el demo
                    ev = self.risk_manager.calculate_ev(beta=rule['confidence'], current_price=p_market)
                    
                    if ev > 0:
                        size_to_trade = self.risk_manager.calculate_quarter_kelly(
                            current_price=p_market, 
                            current_q=10.0 # Acciones dummy presentes
                        ) * 100_000.0 # Multiplicamos factor Q-Kelly por capital dummy
                    else:
                        size_to_trade = 0.0
                    
                    if size_to_trade > 0:
                        # 2. Enviar Orden
                        self.send_order(rule['action'], size_to_trade, t0, t_match, event_timestamp)
                        return # Procesar solo el primer match para evitar envíos dobles
                    
        except json.JSONDecodeError:
            pass
            
    def send_order(self, side: str, amount: float, t0: int, t_match: int, event_timestamp: float):
        """Simula el enrutador de órdenes."""
        t_route = time.perf_counter_ns()
        
        # Simulación de latencia de Red hacia el Exchange (1 ms = 1,000,000 ns)
        # Aquí en tiempo real haríamos FIX protocol o websockets contra Binace/CME
        
        t_end = time.perf_counter_ns()
        
        # Cálculos de latencia
        internal_latency_ns = t_end - t0
        internal_latency_ms = internal_latency_ns / 1_000_000.0
        
        if event_timestamp:
            total_delay = (time.time() * 1000) - event_timestamp
        else:
            total_delay = 0
            
        print("\n" + "="*50)
        print(f"🚀 ORDEN ENVIADA AL MERCADO: [{side}] {self.asset} | Tamaño: ${amount:,.2f}")
        print(f"⏱️ Latencia Interna del Bot: {internal_latency_ms:.4f} ms")
        print(f"⏱️ Retraso total desde la fuente: {total_delay:.2f} ms")
        print("="*50 + "\n")

if __name__ == "__main__":
    bot = FastMatcher()
    try:
        asyncio.run(bot.connect_to_feed())
    except KeyboardInterrupt:
        print("Bot detenido.")
