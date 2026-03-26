import mmap
import os
import struct
import time

class RiskIPCWriter:
    """
    Zero-Copy Lock-Free IPC Writer (Python -> Rust).
    Escribe continuamente el "Multiplicador de Riesgo Global" y el "Capital" 
    en un bloque de Memoria Compartida (Shared Memory) sin bloquear al Cerebro Rápido.
    """
    def __init__(self, filename: str = "/tmp/hft_risk_shm.bin", size: int = 32):
        self.filename = filename
        self.size = size
        self.seq = 0
        
        # Pre-alocar archivo si no existe
        if not os.path.exists(os.path.dirname(filename)):
            os.makedirs(os.path.dirname(filename), exist_ok=True)
            
        with open(self.filename, "wb") as f:
            f.write(b'\x00' * self.size)
            
        # Abrir mmap file
        self.fd = open(self.filename, "r+b")
        self.shm = mmap.mmap(self.fd.fileno(), self.size)
        print(f"🧠 [Lento] Shared Memory IPC creado en {self.filename} ({self.size} bytes)")

    def update_risk_parameters(self, capital: float, global_risk_multiplier: float):
        """
        Escribe bajo el patrón Seqlock (Seq Start, Data, Seq End).
        Garantiza consistencia Lock-Free y evita lecturas rasgadas (Torn Reads) en el Rust Reader.
        """
        # Fase 1: Anunciar inicio de escritura haciéndolo Impar
        self.seq += 1 
        self.shm.seek(0)
        self.shm.write(struct.pack("Q", self.seq))
        
        # Fase 2: Escribir Data Crítica
        self.shm.seek(8)
        self.shm.write(struct.pack("dd", capital, global_risk_multiplier))
        
        # Fase 3: Confirmar Secuencia de final
        self.shm.seek(24)
        self.shm.write(struct.pack("Q", self.seq))
        
        # Fase 4: Cerrar Lock haciéndolo Par nuevamente
        self.seq += 1
        self.shm.seek(0)
        self.shm.write(struct.pack("Q", self.seq))
        
        self.shm.seek(24)
        self.shm.write(struct.pack("Q", self.seq))
        
    def close(self):
        self.shm.close()
        self.fd.close()

if __name__ == "__main__":
    import platform
    path = "/tmp/hft_risk_shm.bin" if platform.system() != 'Windows' else "C:\\temp\\hft_risk_shm.bin"
    writer = RiskIPCWriter(filename=path)
    
    print("Simulando actualizaciones de riesgo en background...")
    try:
        current_capital = 100000.0
        vix_mult = 1.0
        while True:
            # Simulamos que Python está recalculando el Kelly o leyendo el VIX...
            writer.update_risk_parameters(current_capital, vix_mult)
            current_capital += 10.5 # PnL fake
            vix_mult -= 0.001       # Volatilidad fake changing
            
            print(f"Python escribió: Cap {current_capital:.2f} | Riesgo Mult {vix_mult:.4f}")
            time.sleep(1)
    except KeyboardInterrupt:
        writer.close()
