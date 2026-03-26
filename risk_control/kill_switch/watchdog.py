import time
import os
import psutil

# Monitorear a la bestia (Cerebro Rápido)
# Si usa demasiada CPU o el PnL baja bruscamente, el Kill-Switch de un fondo HFT
# corta las conexiones a la red.

class KillSwitch:
    def __init__(self, max_cpu_percent=95.0, check_interval_sec=5.0):
        self.max_cpu_percent = max_cpu_percent
        self.check_interval_sec = check_interval_sec
        self.running = True

    def run(self):
        print("🛡️ Kill-Switch Guarddog Iniciado (PID Monitor)...")
        try:
            while self.running:
                # Obtenemos CPU global como proxy del sistema colapsando
                cpu_usage = psutil.cpu_percent(interval=1.0)
                if cpu_usage > self.max_cpu_percent:
                    print(f"🔥 ALARMA: CPU al {cpu_usage}%. Desconectando red del bot...")
                    self.trigger_kill()
                else:
                    print(f"✅ Sistema Estable: CPU {cpu_usage}%")
                
                time.sleep(self.check_interval_sec)
        except KeyboardInterrupt:
            print("Kill-Switch Apagado.")

    def trigger_kill(self):
        # En un sistema real esto envía un comando de Hardware (Ej. FPGA) o mata el proceso del matcher
        print("💥 KILL-SWITCH ACTIVADO: MURIENDO PROCESOS DE TRADING")
        # Por seguridad de desarrollo no mataremos procesos reales locales.
        # os.system("taskkill /F /IM python.exe")
        self.running = False


if __name__ == "__main__":
    ks = KillSwitch()
    ks.run()
