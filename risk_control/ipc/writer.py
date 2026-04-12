import mmap
import os
import struct
import time


class RiskIPCWriter:
    """
    Zero-Copy Lock-Free IPC Writer (Python -> Rust).

    Escribe continuamente el "Multiplicador de Riesgo Global" y el "Capital"
    en un bloque de Memoria Compartida (Shared Memory) usando el patrón Seqlock
    sin bloquear al Cerebro Rápido.

    Layout del bloque de 32 bytes:
        [0:8]   uint64  seq_start  – impar = escritura en curso, par = lectura segura
        [8:16]  double  capital    – capital disponible en USD
        [16:24] double  risk_mult  – multiplicador de riesgo global [0.0, 1.0+]
        [24:32] uint64  seq_end    – debe coincidir con seq_start para lectura válida
    """

    def __init__(self, filename: str = "/tmp/hft_risk_shm.bin", size: int = 32):
        self.filename = filename
        self.size = size
        self.seq: int = 0

        # Crear directorio padre si es necesario
        parent = os.path.dirname(filename)
        if parent:
            os.makedirs(parent, exist_ok=True)

        with open(self.filename, "wb") as f:
            f.write(b"\x00" * self.size)

        self.fd = open(self.filename, "r+b")
        self.shm = mmap.mmap(self.fd.fileno(), self.size)
        print(f"[IPC] Shared Memory creado en {self.filename} ({self.size} bytes)")

    # ------------------------------------------------------------------
    # Context manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> "RiskIPCWriter":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Core write – Seqlock correcto
    # ------------------------------------------------------------------

    def update_risk_parameters(self, capital: float, global_risk_multiplier: float) -> None:
        """
        Escribe bajo el patrón Seqlock canónico (4 fases).

        Garantía de consistencia:
          - seq_start impar  → escritura en progreso (lector descarta inmediatamente)
          - seq_start par    → escritura completa
          - seq_start == seq_end  → lectura sin desgarro (torn-read free)

        CORRECCIÓN respecto a la versión anterior:
          La v1 escribía el valor IMPAR en seq_end (offset 24) en la Fase 3,
          luego lo sobreescribía con el valor PAR en la Fase 4. Ese doble-write
          era redundante y abría una ventana extra de inconsistencia observable.
          La versión correcta sólo actualiza seq_end UNA VEZ, con el valor par
          definitivo, ANTES de liberar seq_start.
        """
        # Fase 1 — Señalar inicio de escritura: seq impar → lectores bloqueados
        self.seq += 1
        self.shm.seek(0)
        self.shm.write(struct.pack("Q", self.seq))
        self.shm.flush()  # memory fence: escritura visible por otros procesos

        # Fase 2 — Payload crítico (capital + risk_multiplier) a offsets 8-24
        self.shm.seek(8)
        self.shm.write(struct.pack("dd", capital, global_risk_multiplier))
        self.shm.flush()

        # Fase 3 — seq par: primero actualizar seq_end (offset 24), luego seq_start (offset 0)
        #   • El lector ve seq_start IMPAR mientras offset 0 no se actualice → sigue bloqueado ✓
        #   • Una vez offset 0 pase a par, el lector comprueba offset 24 = mismo par → válido ✓
        self.seq += 1
        self.shm.seek(24)
        self.shm.write(struct.pack("Q", self.seq))
        self.shm.flush()

        # Fase 4 — Liberar el lock: seq_start ahora par → lectores pueden entrar
        self.shm.seek(0)
        self.shm.write(struct.pack("Q", self.seq))
        self.shm.flush()

    def close(self) -> None:
        """Libera el file descriptor y el mmap."""
        try:
            self.shm.close()
        finally:
            self.fd.close()


# ---------------------------------------------------------------------------
# Demo / smoke-test standalone
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import platform

    path = (
        "C:\\temp\\hft_risk_shm.bin"
        if platform.system() == "Windows"
        else "/tmp/hft_risk_shm.bin"
    )

    with RiskIPCWriter(filename=path) as writer:
        print("Simulando actualizaciones de riesgo en background...")
        current_capital = 100_000.0
        vix_mult = 1.0
        try:
            while True:
                writer.update_risk_parameters(current_capital, vix_mult)
                current_capital += 10.5
                vix_mult = max(0.01, vix_mult - 0.001)
                print(f"[IPC] Cap={current_capital:.2f}  RiskMult={vix_mult:.4f}")
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n[IPC] Cerrando writer.")
