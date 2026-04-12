from collections import deque
import time
from typing import Deque, Tuple


class DynamicExitManager:
    """
    Gestor Combinado de Salidas HFT (Synthetic Exits in-memory).

    Mantiene 3 escudos activos: Tiempo, Agotamiento de Momentum y Trailing Mecánico.
    Ninguno expuesto al OrderBook del Broker para evadir cacería.

    Mejora de rendimiento:
        price_history usa collections.deque(maxlen=50) en lugar de list,
        lo que reduce la complejidad de la ventana deslizante de O(n) a O(1)
        para append y descarte de ticks antiguos.
    """

    def __init__(self, entry_price: float, action_type: int, point: float) -> None:
        self.entry_time: float = time.time()
        self.entry_price: float = entry_price
        self.action_type: int = action_type  # 0 = BUY, 1 = SELL
        self.point: float = point

        # Memoria del Trailing
        self.highest_profit_pips: float = 0.0
        self.trailing_locked: bool = False

        # Ventana deslizante de ticks – deque O(1) vs list O(n)
        self.price_history: Deque[Tuple[float, float]] = deque(maxlen=50)

    # ------------------------------------------------------------------
    # Shield 1 – Time-Stop
    # ------------------------------------------------------------------

    def check_time_stop(self, max_hold_seconds: float = 45.0) -> bool:
        """
        Time-Stop: Si tras X segundos el Spike no ha madurado,
        liquidamos para des-exponer el Capital al riesgo sistemático del mercado.
        """
        return (time.time() - self.entry_time) > max_hold_seconds

    # ------------------------------------------------------------------
    # Shield 2 – Velocity Exhaustion
    # ------------------------------------------------------------------

    def check_velocity_exhaustion(self, current_price: float, current_time: float) -> bool:
        """
        Detector de Agotamiento de Aceleración (ΔP / ΔT).

        Monitorea si el frenesí HFT post-noticia ha concluido para capturar
        la ganancia antes del Mean-Reversion.

        La ventana es automáticamente gestionada por deque(maxlen=50):
        no es necesario el pop(0) manual que era O(n) en la versión anterior.
        """
        self.price_history.append((current_time, current_price))

        if len(self.price_history) == 50:
            t_old, p_old = self.price_history[0]
            t_new, p_new = self.price_history[-1]

            delta_t = t_new - t_old
            if delta_t <= 0:
                return False

            # Velocidad: pips recorridos por segundo
            velocity = abs(p_new - p_old) / self.point / 10.0 / delta_t

            # Umbral empírico: precio estancado a < 0.2 pips/segundo → agotamiento
            return velocity < 0.2

        return False

    # ------------------------------------------------------------------
    # Shield 3 – Shadow Trailing Stop
    # ------------------------------------------------------------------

    def check_shadow_trailing_stop(
        self,
        current_price: float,
        activation_pips: float = 3.0,
        distance_pips: float = 1.5,
    ) -> bool:
        """
        Breakeven Dinámico HFT.

        Se activa cuando estamos 'activation_pips' en positivo.
        Permite retroceso máximo de 'distance_pips' desde el pico absoluto.
        """
        if self.action_type == 0:  # BUY
            profit_pips = (current_price - self.entry_price) / self.point / 10.0
        else:  # SELL
            profit_pips = (self.entry_price - current_price) / self.point / 10.0

        # Rastreador de cresta absoluta
        if profit_pips > self.highest_profit_pips:
            self.highest_profit_pips = profit_pips

        # Activación del trailing
        if self.highest_profit_pips >= activation_pips:
            self.trailing_locked = True

        if self.trailing_locked:
            drawdown_from_peak = self.highest_profit_pips - profit_pips
            if drawdown_from_peak >= distance_pips:
                return True  # Disparar cierre

        return False

    # ------------------------------------------------------------------
    # Convenience: check all shields at once
    # ------------------------------------------------------------------

    def should_exit(
        self,
        current_price: float,
        current_time: float,
        max_hold_seconds: float = 45.0,
        activation_pips: float = 3.0,
        distance_pips: float = 1.5,
    ) -> str | None:
        """
        Evalúa los tres escudos en orden de prioridad.

        Returns:
            "time"      si el time-stop dispara
            "velocity"  si el agotamiento de momentum dispara
            "trailing"  si el trailing stop dispara
            None        si ningún escudo dispara (posición abierta)
        """
        if self.check_time_stop(max_hold_seconds):
            return "time"
        if self.check_shadow_trailing_stop(current_price, activation_pips, distance_pips):
            return "trailing"
        if self.check_velocity_exhaustion(current_price, current_time):
            return "velocity"
        return None
