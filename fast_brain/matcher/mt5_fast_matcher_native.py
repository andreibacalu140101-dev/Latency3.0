import time
import os
import sys
import threading
from datetime import datetime, time as datetime_time
import MetaTrader5 as mt5

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from risk_control.kelly_calculator.mt5_kelly import MT5RiskManager
from fast_brain.matcher.entry_logic import TradeEvaluator
from fast_brain.matcher.exit_logic import DynamicExitManager

class MT5NativeRouter:
    """
    Capa de Ejecución de Alta Frecuencia (Native Python).
    Integración Asíncrona HFT con DynamicExitManager.
    """
    
    def __init__(self):
        self.risk_manager = MT5RiskManager(kelly_fraction=0.25)
        self.active_position = False
        self.magic_number = 777777
        print("🔗 [MT5 Native Bridge] Router HFT inicializado vía Interfaz COM Windows.")

    def process_news_event(self, symbol: str, action_type: int, headline_ev_pips: float, current_mt5_spread_pips: float):
        """
        Evalúa el Spread y el EV usando la nueva Lógica de Entrada direccional.
        """
        # 1. Pre-Trade Guard (Account Limits & Trade Rules)
        account_info = mt5.account_info()
        if not account_info: return None
        
        if not account_info.trade_allowed:
            print("🚨 CRÍTICO: El Broker ha deshabilitado el trading en esta cuenta (Posible Breach).")
            print("🛑 Initiating Kill Switch para evitar Spam de API...")
            os._exit(1)

        # 2. Symbol Watchdog
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info.trade_mode == mt5.SYMBOL_TRADE_MODE_DISABLED:
            print(f"⚠️ [SYMBOL WATCHDOG] {symbol} con Trading Pausado/Deshabilitado en este tick. Ignorando.")
            return None

        # 3. Filtro Riguroso Institucional
        point = symbol_info.point
        if not TradeEvaluator.spread_guard(headline_ev_pips, current_mt5_spread_pips):
            print(f"🚫 [REJECT - SPREAD GUARD] Spread excesivo devora más del 40% del EV esperado.")
            return None

        # 4. Cálculo de Pérdida Diaria Acumulada (Para Prop Firms)
        today_start = datetime.combine(datetime.now(), datetime_time.min)
        deals = mt5.history_deals_get(today_start, datetime.now())
        daily_loss_accumulated = 0.0
        
        if deals:
            for deal in deals:
                if deal.entry == mt5.DEAL_ENTRY_OUT:
                    realized_pnl = deal.profit + deal.commission + deal.fee
                    # Solo sumamos al acumulado si de verdad perdimos (Drawdown account)
                    if realized_pnl < 0:
                        daily_loss_accumulated += abs(realized_pnl)
            
        lots = self.risk_manager.calculate_ftmo_lots(
            win_prob_beta=0.75, 
            win_loss_ratio=1.0, 
            account_balance=account_info.balance, 
            daily_loss_accumulated=daily_loss_accumulated,
            margin_per_lot=1000.0,
            max_daily_loss_pct=0.05
        )
        
        if lots <= 0.0: return None
            
        tick = mt5.symbol_info_tick(symbol)
        price = tick.ask if action_type == mt5.ORDER_TYPE_BUY else tick.bid
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lots,
            "type": action_type,
            "price": price,
            "sl": 0.0,
            "tp": 0.0,
            "deviation": 20, 
            "magic": self.magic_number,
            "comment": "HFT Dynamic Entry",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        start_ns = time.perf_counter_ns()
        result = mt5.order_send(request)
        end_ns = time.perf_counter_ns()
        
        exec_latency_ms = (end_ns - start_ns) / 1_000_000.0
        
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            print(f"🚀 [ORDEN EJECUTADA] Acción: BUY | {lots:.2f} Lotes | Precio: {price}")
            print(f"⏱️ Latencia COM/Red hasta B-Book: {exec_latency_ms:.2f} ms")
            self.active_position = True
            
            return {
                "symbol": symbol,
                "volume": lots,
                "action_type": action_type,
                "entry_price": price,
                "order_ticket": result.order,
                "point": point
            }
        else:
            print(f"❌ Orden denegada. Código: {result.retcode if result else 'UNKNOWN'} - {result.comment if result else ''}")
            return None

    def manage_dynamic_exits_thread(self, trade_info: dict):
        """
        Delega el Watchdog Sintético a un hilo secundario (Non-Blocking).
        """
        def watchdog_loop():
            symbol = trade_info["symbol"]
            volume = trade_info["volume"]
            action_type = trade_info["action_type"]
            entry_price = trade_info["entry_price"]
            order_ticket = trade_info["order_ticket"]
            point = trade_info["point"]
            
            exit_manager = DynamicExitManager(entry_price, action_type, point)
            print(f"\n👁️ [THREAD 2] Iniciando Dynamic Exit Watchdog (Time-Stop, Velocity, Trailing).")
            
            try:
                while self.active_position:
                    time.sleep(0.01) # Muestreo Agresivo HFT (10ms)
                    tick = mt5.symbol_info_tick(symbol)
                    if not tick: continue
                    
                    current_price = tick.bid if action_type == mt5.ORDER_TYPE_BUY else tick.ask
                    current_time_ms = time.time()
                    
                    # 1. EVALUAR TIME-STOP (45s Max)
                    if exit_manager.check_time_stop(max_hold_seconds=45.0):
                        print("⏳ [TIME-STOP] 45 Segundos excedidos. El salto decayó. Cerrando...")
                        self._close_position(symbol, volume, action_type, current_price, order_ticket)
                        break
                        
                    # 2. EVALUAR VELOCITY EXHAUSTION (Decaimiento dP/dt)
                    if exit_manager.check_velocity_exhaustion(current_price, current_time_ms):
                        print("📉 [VELOCITY EXHAUSTION] Estancamiento direccional detectado (<0.2 pips/s). Cerrando...")
                        self._close_position(symbol, volume, action_type, current_price, order_ticket)
                        break
                        
                    # 3. EVALUAR SHADOW TRAILING STOP (Lock Profits)
                    if exit_manager.check_shadow_trailing_stop(current_price):
                        print("🎯 [SHADOW TRAILING] Retroceso desde cumbre identificado. Asegurando beneficios...")
                        self._close_position(symbol, volume, action_type, current_price, order_ticket)
                        break
                        
            except KeyboardInterrupt:
                pass
            except Exception as e:
                print(f"❌ Error en Thread Watchdog: {e}")

        # Iniciar el Daemon Thread para no bloquear el flujo
        t = threading.Thread(target=watchdog_loop, daemon=True)
        t.start()

    def _close_position(self, symbol: str, volume: float, original_action: int, price: float, position_id: int):
        close_action = mt5.ORDER_TYPE_SELL if original_action == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": close_action,
            "position": position_id,
            "price": price,
            "deviation": 20,
            "magic": self.magic_number,
            "comment": "HFT Dynamic Exit",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            print("✅ Salida Avanzada Ejecutada con éxito.")
            self.active_position = False
        else:
            print(f"❌ Error al cerrar posición sintéticamente: {res.comment if res else 'Unknown'}")
