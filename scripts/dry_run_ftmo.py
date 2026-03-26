import MetaTrader5 as mt5
import time

def execute_dry_run():
    login = 1512824121
    password = "@lZm?W71X"
    server = "FTMO-Demo"
    symbol = "EURUSD"

    print("🔌 Iniciando conexión segura a FTMO...")
    if not mt5.initialize(login=login, password=password, server=server):
        print(f"❌ Fallo al inicializar MT5. Error: {mt5.last_error()}")
        return

    # Verificar Símbolo
    if not mt5.symbol_select(symbol, True):
        print(f"❌ El símbolo {symbol} no está disponible.")
        mt5.shutdown()
        return

    symbol_info = mt5.symbol_info(symbol)
    if not symbol_info.visible:
        print("⚠️ Añadiendo EURUSD al MarketWatch...")
        if not mt5.symbol_select(symbol, True):
            print("❌ mt5.symbol_select() falló")
            mt5.shutdown()
            return

    # Extraer Precios y Spread
    ask = mt5.symbol_info_tick(symbol).ask
    bid = mt5.symbol_info_tick(symbol).bid
    point = mt5.symbol_info(symbol).point
    spread_pips = (ask - bid) / point / 10.0 # Convertir puntos a pips (depende del broker, FTMO usa 5 decimales)

    print(f"📊 Mercado Actual ({symbol}):")
    print(f"   -> Ask: {ask:.5f} | Bid: {bid:.5f}")
    print(f"   -> Spread en vivo: {spread_pips:.2f} pips")

    # PREPARAR DRY RUN (Orden Limit segura a 100 Pips del precio)
    buy_price = ask - (1000 * point) # 100 pips abajo
    lot_size = 0.01

    request = {
        "action": mt5.TRADE_ACTION_PENDING,
        "symbol": symbol,
        "volume": lot_size,
        "type": mt5.ORDER_TYPE_BUY_LIMIT,
        "price": buy_price,
        "sl": 0.0,
        "tp": 0.0,
        "deviation": 20, # Slippage máx.
        "magic": 999111,
        "comment": "HFT Dry Run",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC, # Según la política de FTMO
    }

    print(f"\n🚀 Inyectando Payload [BUY LIMIT] at {buy_price:.5f}...")
    
    # ⏱️ Medición HFT de Latencia HTTP (Python) a MT5 a FTMO Datacenter
    t0 = time.perf_counter_ns()
    
    result = mt5.order_send(request)
    
    t1 = time.perf_counter_ns()
    latency_ms = (t1 - t0) / 1_000_000.0

    if result.retcode != mt5.TRADE_RETCODE_DONE:
        print(f"❌ Orden Rechazada por el Broker FTMO.")
        print(f"   -> Código de Error: {result.retcode}")
        print(f"   -> Razón: {result.comment}")
        # A veces FTMO rechaza ORDER_FILLING_IOC para orders Limitadas. 
        # Si falla el intento, no importa, el ping cuenta la latencia de red de rechazo igual.
    else:
        print(f"✅ ORDEN ACEPTADA POR FTMO: ID {result.order}")
        
    print(f"⏱️ Latencia Real Round-Trip (API Python -> Broker FTMO -> API Python): {latency_ms:.4f} ms")

    # Eliminar inmediatamente la orden por seguridad si pasó.
    if result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"🗑️ Eliminando orden Limit ID {result.order} para limpiar el Dry Run...")
        close_request = {
            "action": mt5.TRADE_ACTION_REMOVE,
            "order": result.order,
        }
        res_del = mt5.order_send(close_request)
        if res_del.retcode == mt5.TRADE_RETCODE_DONE:
             print("✅ Orden eliminada exitosamente del B-Book.")

    mt5.shutdown()

if __name__ == "__main__":
    execute_dry_run()
