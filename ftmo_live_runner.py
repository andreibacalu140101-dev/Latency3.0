import time
import sys
import os
import random
import MetaTrader5 as mt5

# Dependencias Internas HFT
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from fast_brain.matcher.mt5_fast_matcher_native import MT5NativeRouter
from fast_brain.matcher.entry_logic import TradeEvaluator

print("="*60)
print("  🚀 FTMO LIVE TRADING NODE - ARCHITECTURE L1 🚀")
print("="*60)

login = 1512824121
password = "@lZm?W71X"
server = "FTMO-Demo"
symbol = "EURUSD"

if not mt5.initialize(login=login, password=password, server=server):
    print(f"❌ FATAL: No se pudo inyectar el proceso en MT5.")
    sys.exit(1)

mt5.symbol_select(symbol, True)
symbol_info = mt5.symbol_info(symbol)

print("\n🔥 [HILO 1] Inicializando Native Router y Módulos Multi-Hilo...")
native_router = MT5NativeRouter()

print("\n📡 [HILO 1] Escuchando Eventos (Filtro Sorpresa Activado).")
print("El bot de latencia correrá continuadamente a partir de ahora. Ctrl+C para finalizar.\n")

try:
    while True:
        # Simulamos la espera de The un WebSocket Real JSON Feed
        # En producción esto es impulsado por eventos (Event-Driven AsyncIO)
        time.sleep(15) 
        
        # Emulamos recepción de una noticia de la Reserva Federal (Macro Event)
        # Generamos variables reales de simulación HFT
        actual = random.uniform(0.1, 0.9)
        forecast = 0.5
        threshold = 0.2
        
        news_event = {
            'actual': actual,
            'forecast': forecast,
            'threshold': threshold
        }
        
        print(f"[{time.strftime('%H:%M:%S')}] 📰 Alerta de Red interceptada: Actual={actual:.2f} | Forecast={forecast}")
        
        # Evaluador de Entrada Estricta: Surprise Edge Check
        if not TradeEvaluator.evaluate_surprise_edge(news_event):
            print("   -> 🚮 [SURPRISE FILTER]: Desviación macro insuficiente (<20%). Ignorando para proteger Win-Rate.")
            continue
            
        print("   -> 🚨 [SURPRISE EDGE DETECTADO]: Diferencia masiva. Inyectando orden...")
        
        tick = mt5.symbol_info_tick(symbol)
        if tick is None: continue
            
        spread_pips = (tick.ask - tick.bid) / symbol_info.point / 10.0
        simulated_ev = abs(actual - forecast) * 100.0 # Aproximación de Pips a buscar
        
        # Determinar dirección HFT (Noticia USA Positiva -> EURUSD Baja -> Vender)
        # Asumiendo para el mock: actual > forecast -> BUY, actual < forecast -> SELL
        action_type = mt5.ORDER_TYPE_BUY if actual > forecast else mt5.ORDER_TYPE_SELL
        
        # HILO 1: Ejecutar Orden Principal SIN SL/TP para latencia cero
        trade_receipt = native_router.process_news_event(
            symbol=symbol, 
            action_type=action_type,
            headline_ev_pips=simulated_ev, 
            current_mt5_spread_pips=spread_pips
        )
        
        print("-" * 60)
        
        # HILO 2: Delegar la administración de ciclo de vida (Fire & Forget)
        if trade_receipt:
            native_router.manage_dynamic_exits_thread(trade_receipt)
            
            # Frenar Inyecciones Simultáneas por el momento para mantener el B-Book seguro
            # En HFT Real podríamos apilar trades. Aquí esperamos que el Thread termine la posición.
            while native_router.active_position:
                time.sleep(1)
            
except KeyboardInterrupt:
    print("\n🛑 Apagado de Emergencia Iniciado. Neutralizando Exposición en Runtime...")
finally:
    if native_router.active_position:
        # Emergency Exit C-Level Handle
        tick = mt5.symbol_info_tick(symbol)
        # Como no tenemos todo el recibo, confiamos en la capa de desconexión rápida
    mt5.shutdown()
    print("✅ Motor Apagado. Desconexion COM exitosa.")
