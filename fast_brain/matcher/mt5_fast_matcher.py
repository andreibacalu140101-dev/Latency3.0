import zmq
import time
import json
import os
import sys

# Ajuste temporal de PIP
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from risk_control.kelly_calculator.mt5_kelly import MT5RiskManager

class MT5ZmqRouter:
    """
    Capa de Ejecución de Alta Frecuencia para MetaTrader 5 basada en ZeroMQ.
    Se salta el GIL de Python y el Binding COM enviando secuencias binarias a un puerto TCP 
    donde el EA MQL5 (C++) está escuchando.
    """
    
    def __init__(self, zmq_port: int = 5555):
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.PUSH)
        
        # IP Local para IPC Ultrarrápido
        self.url = f"tcp://127.0.0.1:{zmq_port}"
        self.socket.connect(self.url)
        print(f"🔗 [MT5 ZMQ Bridge] Conectado PUSH Socket Hacia -> {self.url}")
        
        self.risk_manager = MT5RiskManager(kelly_fraction=0.25)
        
        # Estado dinámico para el Trailing Lógico (Asumiendo 1 activo para simpleza)
        self.active_position = False
        self.trailing_peak_price = 0.0

    def process_news_event(self, symbol: str, headline_ev_pips: float, current_mt5_spread_pips: float):
        """
        Evalúa el Spread y el EV para enviar el RAW Order de Latencia Hacia MT5.
        """
        # Fase 1: Evaluación Cuantitativa Limitada
        if not self.risk_manager.filter_by_spread(headline_ev_pips, current_mt5_spread_pips):
            print(f"🚫 [REJECT] Spread {current_mt5_spread_pips} destruye el Edge esperado {headline_ev_pips}.")
            return

        # Fase 2: Cuantificación MT5 Exacta (Lotes)
        # Asumimos que el Mmap IPC de memoria nos dijo que tenemos $100,000 libres.
        lots = self.risk_manager.calculate_lots(
            win_prob_beta=0.75, # Beta Dummy Asumiendo un Match 75% NLP
            win_loss_ratio=1.0, 
            free_margin=100000.0, 
            margin_per_lot=1000.0 # Margen Requerido por el broker en un lote de divisas standard
        )
        
        if lots <= 0.0:
            return
            
        action = 0 # 0 = BUY, 1 = SELL (Dependería del sentimiento de FinBERT)
        # Construyendo Payload
        # Formato: "SYMBOL|ACTION|LOTS"
        payload = f"{symbol}|{action}|{lots:.2f}"
        
        # Enviar vía ZeroMQ - Latencia esperada ~40 microsegundos
        start_ns = time.perf_counter_ns()
        self.socket.send_string(payload)
        end_ns = time.perf_counter_ns()
        
        print(f"🚀 [ORDEN RUTADA A MT5] {payload} | ZMQ Latency: {(end_ns - start_ns) / 1000.0:.2f} µs")

        self.active_position = True

    def run_logical_trailing_stop(self, current_price: float):
        """
        En lugar de usar un SL/TP expuesto en el Broker, controlamos en memoria si devolvemos ganancias
        para cerrar (PUSH de la orden inversa hacia ZMQ).
        """
        if not self.active_position: return
        
        # Lógica de cierre (Dummy simplificada)
        print("Manejando cierre asíncrono y oculto para el broker...")
        # self.socket.send_string("EURUSD|1|...") # Invierte la posición inicial


if __name__ == "__main__":
    router = MT5ZmqRouter()
    # Simulamos que ingresa un NLP trigger de nuestro Data Lake
    router.process_news_event(symbol="EURUSD", headline_ev_pips=15.0, current_mt5_spread_pips=2.5)
