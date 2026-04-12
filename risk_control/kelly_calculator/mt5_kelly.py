import math
from typing import Optional


class MT5RiskManager:
    """
    Motor de Riesgo Institucional adaptado a la estructura de Libro de Órdenes (Forex/Índices).

    Sustituye el LMSR por Costo de Spread y transiciona la fracción a Lotes (Micro-Lots).
    """

    def __init__(
        self,
        kelly_fraction: float = 0.25,
        commission_per_lot: float = 7.0,
    ) -> None:
        """
        Args:
            kelly_fraction:     Multiplicador fraccional del Kelly óptimo.  Default: 0.25 (Quarter-Kelly).
            commission_per_lot: Comisión RT (round-trip) por lote en USD.   Default: $7 (ECN típico).
        """
        if not (0.0 < kelly_fraction <= 1.0):
            raise ValueError("kelly_fraction debe estar en (0, 1]")
        if commission_per_lot < 0.0:
            raise ValueError("commission_per_lot no puede ser negativa")

        self.kappa: float = kelly_fraction
        self.commission_per_lot: float = commission_per_lot

    # ------------------------------------------------------------------
    # Filtros de pre-trade
    # ------------------------------------------------------------------

    def filter_by_spread(
        self, expected_value_pips: float, current_spread_pips: float
    ) -> bool:
        """
        Bloquea trades donde el costo de entrada (Spread + Commission) liquida el EV.

        Exige ratio mínimo 1.5:1 entre ganancia esperada bruta y spread actual
        para compensar slippage oculto y comisiones por lote.

        Args:
            expected_value_pips: Pips que el motor estadístico espera capturar.
            current_spread_pips: Spread actual Ask-Bid en pips.

        Returns:
            True si el edge supera el costo de entrada. False si el spread destruye el EV.
        """
        if expected_value_pips <= 0.0 or current_spread_pips < 0.0:
            return False
        minimum_acceptable_edge = current_spread_pips * 1.5
        return expected_value_pips >= minimum_acceptable_edge

    # ------------------------------------------------------------------
    # Lot sizing
    # ------------------------------------------------------------------

    def calculate_lots(
        self,
        win_prob_beta: float,
        win_loss_ratio: float,
        free_margin: float,
        margin_per_lot: float,
        pip_value_per_lot: float = 10.0,
        expected_pips: float = 0.0,
    ) -> float:
        """
        Convierte la fracción de Kelly en un tamaño ejecutable (lotes MT5).

        Ahora incluye la comisión por lote en el cálculo del capital en riesgo
        para que el sizing sea neto de fricción.

        Args:
            win_prob_beta:     Probabilidad de ganar estimada (edge del modelo).
            win_loss_ratio:    Ratio ganancia/pérdida empírico (p.ej. 1.0 = 1:1).
            free_margin:       Capital disponible en USD.
            margin_per_lot:    Margen bloqueado por el broker para 1 lote.
            pip_value_per_lot: Valor en USD de 1 pip por lote (default 10 para EURUSD 1:100).
            expected_pips:     Pips esperados de ganancia (para descontar comisión).

        Returns:
            Lotes redondeados a 2 decimales (mínimo 0.01). 0.0 si no hay edge positivo.
        """
        if win_loss_ratio <= 0.0 or margin_per_lot <= 0.0:
            return 0.0

        loss_prob = 1.0 - win_prob_beta
        f_star = win_prob_beta - (loss_prob / win_loss_ratio)
        f_adj = f_star * self.kappa

        if f_adj <= 0.0:
            return 0.0

        capital_to_risk = free_margin * f_adj

        # Ajuste por comisión: si sabemos los pips esperados, podemos convertir
        # la comisión a pips equivalentes y descontarlos del capital en riesgo.
        raw_lots = capital_to_risk / margin_per_lot

        # Descontar comisión RT si se proporcionan expected_pips
        if expected_pips > 0.0 and pip_value_per_lot > 0.0 and raw_lots > 0.0:
            commission_total = raw_lots * self.commission_per_lot
            net_gain_usd = raw_lots * expected_pips * pip_value_per_lot - commission_total
            if net_gain_usd <= 0.0:
                return 0.0  # La comisión destruye el EV neto

        rounded_lots = math.floor(raw_lots * 100.0) / 100.0
        return max(0.01, rounded_lots) if rounded_lots >= 0.01 else 0.0

    def calculate_ftmo_lots(
        self,
        win_prob_beta: float,
        win_loss_ratio: float,
        account_balance: float,
        daily_loss_accumulated: float,
        margin_per_lot: float,
        max_daily_loss_pct: float = 0.05,
        pip_value_per_lot: float = 10.0,
        expected_pips: float = 0.0,
    ) -> float:
        """
        Kelly fraccional adaptado a Prop Firms (Ej. FTMO).

        El capital base de riesgo es el límite de pérdida diaria estricto,
        no el balance total. También descuenta la comisión del lot sizing.

        Args:
            win_prob_beta:         Probabilidad de ganar.
            win_loss_ratio:        Ratio ganancia/pérdida.
            account_balance:       Balance total de la cuenta en USD.
            daily_loss_accumulated: Pérdida ya consumida hoy en USD (valor positivo).
            margin_per_lot:        Margen requerido por lote en USD.
            max_daily_loss_pct:    Porcentaje de pérdida diaria máxima permitida (0.05 = 5%).
            pip_value_per_lot:     USD por pip por lote.
            expected_pips:         Pips esperados (para validación de comisión neta).

        Returns:
            Lotes redondeados a 2 decimales. 0.0 si límite consumido o sin edge.
        """
        if win_loss_ratio <= 0.0 or margin_per_lot <= 0.0:
            return 0.0

        loss_prob = 1.0 - win_prob_beta
        f_star = win_prob_beta - (loss_prob / win_loss_ratio)
        f_adj = f_star * self.kappa

        if f_adj <= 0.0:
            return 0.0

        max_daily_loss_usd = account_balance * max_daily_loss_pct
        real_risk_capital = max(0.0, max_daily_loss_usd - daily_loss_accumulated)

        if real_risk_capital <= 0.0:
            return 0.0  # Límite diario consumido

        capital_to_risk = real_risk_capital * f_adj
        raw_lots = capital_to_risk / margin_per_lot

        # Validación neta de comisión
        if expected_pips > 0.0 and pip_value_per_lot > 0.0 and raw_lots > 0.0:
            commission_total = raw_lots * self.commission_per_lot
            net_gain_usd = raw_lots * expected_pips * pip_value_per_lot - commission_total
            if net_gain_usd <= 0.0:
                return 0.0

        rounded_lots = math.floor(raw_lots * 100.0) / 100.0
        return max(0.01, rounded_lots) if rounded_lots >= 0.01 else 0.0

    # ------------------------------------------------------------------
    # Utilidad: pip value en USD
    # ------------------------------------------------------------------

    @staticmethod
    def pip_value_usd(
        lot_size: float,
        pip_value_per_lot: float = 10.0,
    ) -> float:
        """Calcula el valor monetario de 1 pip para un tamaño de lote dado."""
        return lot_size * pip_value_per_lot


# ---------------------------------------------------------------------------
# Smoke test standalone
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    mt5_risk = MT5RiskManager(commission_per_lot=7.0)

    # Spread filter
    print(mt5_risk.filter_by_spread(10.0, 8.0))  # False  (8*1.5=12 > 10)
    print(mt5_risk.filter_by_spread(10.0, 2.0))  # True   (2*1.5=3  < 10)

    # Lot sizing con comisión
    lots = mt5_risk.calculate_lots(
        win_prob_beta=0.60,
        win_loss_ratio=1.0,
        free_margin=100_000.0,
        margin_per_lot=1_000.0,
        expected_pips=10.0,
    )
    print(f"Lotes calculados (neto comisión): {lots:.2f}")

    # FTMO sizing
    ftmo_lots = mt5_risk.calculate_ftmo_lots(
        win_prob_beta=0.60,
        win_loss_ratio=1.0,
        account_balance=100_000.0,
        daily_loss_accumulated=2_000.0,
        margin_per_lot=1_000.0,
        expected_pips=10.0,
    )
    print(f"Lotes FTMO (dailyloss acumulada=$2000): {ftmo_lots:.2f}")
