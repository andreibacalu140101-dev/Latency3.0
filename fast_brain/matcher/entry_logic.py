import time
from typing import Any, Dict, Optional


class CircuitBreaker:
    """
    Disyuntor de Pérdidas Consecutivas (Consecutive-Loss Circuit Breaker).

    Detiene el flujo de órdenes tras N pérdidas seguidas para prevenir
    'tilt' algorítmico y drawdown compuesto incontrolado.

    Tras el cooldown automático, el contador se reinicia y el trading
    puede reanudarse sin intervención manual.
    """

    def __init__(
        self,
        max_consecutive_losses: int = 3,
        cooldown_seconds: float = 300.0,
    ) -> None:
        if max_consecutive_losses < 1:
            raise ValueError("max_consecutive_losses debe ser >= 1")
        if cooldown_seconds <= 0:
            raise ValueError("cooldown_seconds debe ser > 0")

        self.max_consecutive_losses: int = max_consecutive_losses
        self.cooldown_seconds: float = cooldown_seconds

        self._consecutive_losses: int = 0
        self._tripped_at: Optional[float] = None

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------

    @property
    def is_tripped(self) -> bool:
        """True si el disyuntor está abierto (trading bloqueado)."""
        if self._tripped_at is None:
            return False
        if time.monotonic() - self._tripped_at >= self.cooldown_seconds:
            self._reset()
            return False
        return True

    @property
    def consecutive_losses(self) -> int:
        return self._consecutive_losses

    @property
    def seconds_until_reset(self) -> float:
        """Segundos que quedan hasta el cooldown. 0.0 si no está disparado."""
        if self._tripped_at is None:
            return 0.0
        remaining = self.cooldown_seconds - (time.monotonic() - self._tripped_at)
        return max(0.0, remaining)

    # ------------------------------------------------------------------
    # Eventos de trade
    # ------------------------------------------------------------------

    def record_loss(self) -> bool:
        """
        Registra una pérdida.

        Returns:
            True si esta pérdida dispara el disyuntor (recién activado).
            False si el disyuntor ya estaba activo o no se alcanza el umbral.
        """
        self._consecutive_losses += 1
        if self._consecutive_losses >= self.max_consecutive_losses and not self.is_tripped:
            self._tripped_at = time.monotonic()
            return True  # Disparado en esta llamada
        return False

    def record_win(self) -> None:
        """Un trade ganador resetea el contador de pérdidas consecutivas."""
        self._consecutive_losses = 0
        self._tripped_at = None

    def _reset(self) -> None:
        """Reset interno al expirar el cooldown."""
        self._consecutive_losses = 0
        self._tripped_at = None


# ---------------------------------------------------------------------------


class TradeEvaluator:
    """
    Evaluador de Entrada HFT (L1 Logic).

    Resuelve la viabilidad matemática de una operación en microsegundos
    antes de alcanzar la capa de red del Order Router.
    """

    @staticmethod
    def evaluate_surprise_edge(news_data: Dict[str, Any]) -> bool:
        """
        Determina si el dato macroeconómico difiere lo suficiente del estimado
        del mercado (Forecast) para generar volatilidad explotable.

        Args:
            news_data: Diccionario con 'actual', 'forecast' y 'threshold'.
                       Ej: {'actual': 0.6, 'forecast': 0.1, 'threshold': 0.3}

        Returns:
            True si la sorpresa supera el umbral requerido.
        """
        actual: float = float(news_data.get("actual", 0.0))
        forecast: float = float(news_data.get("forecast", 0.0))
        threshold: float = float(news_data.get("threshold", 0.0))

        return abs(actual - forecast) > threshold

    @staticmethod
    def spread_guard(expected_profit_pips: float, current_spread_pips: float) -> bool:
        """
        Protección Letal contra Spread Widening.

        Si el broker "abre" la horquilla justo en la noticia intentando capturar
        nuestro capital, abortamos.

        Regla: El spread actual NO debe devorar más del 40% del beneficio esperado.

        Args:
            expected_profit_pips: Pips esperados de ganancia bruta.
            current_spread_pips:  Spread actual Ask-Bid en pips.

        Returns:
            True si el trade está aprobado, False si se rechaza.
        """
        if expected_profit_pips <= 0.0:
            return False  # Sin ganancia esperada: siempre rechazar

        friction_threshold = expected_profit_pips * 0.40
        return current_spread_pips <= friction_threshold
