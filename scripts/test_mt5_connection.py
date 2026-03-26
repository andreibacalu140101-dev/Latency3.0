import MetaTrader5 as mt5

def test_ftmo_connection():
    login = 1512823011
    password = "$LI!?!8J2@k"
    server = "FTMO-Demo"

    print("🔌 Inicializando MetaTrader 5...")
    if not mt5.initialize():
        print(f"❌ Fallo al inicializar MT5. Error: {mt5.last_error()}")
        print("💡 Asegúrate de tener la aplicación de escritorio de MetaTrader 5 abierta e instalada en Windows.")
        return

    print(f"🔐 Intentando login en ({login}) servidor {server}...")
    authorized = mt5.login(login, password=password, server=server)
    
    if authorized:
        print("✅ Login Exitoso en FTMO-Demo.")
        account_info = mt5.account_info()
        if account_info is not None:
            account_dict = account_info._asdict()
            print("\n📊 DETALLES DE LA CUENTA:")
            print(f"   -> Broker: {account_dict['company']}")
            print(f"   -> Nombre: {account_dict['name']}")
            print(f"   -> Balance: ${account_dict['balance']:,.2f}")
            print(f"   -> Equidad: ${account_dict['equity']:,.2f}")
            print(f"   -> Margen Libre: ${account_dict['margin_free']:,.2f}")
            print(f"   -> Apalancamiento: 1:{account_dict['leverage']}")
            
            terminal_info = mt5.terminal_info()
            print(f"\n🌐 TELEMETRÍA DE RED:")
            print(f"   -> Latencia al Datacenter (Ping): {terminal_info.ping_last / 1000.0:.2f} ms")
        else:
            print("⚠️ No se pudo obtener la información de la cuenta.")
    else:
        print(f"❌ Fallo al hacer login en la cuenta. Error: {mt5.last_error()}")
        
    mt5.shutdown()

if __name__ == "__main__":
    test_ftmo_connection()
