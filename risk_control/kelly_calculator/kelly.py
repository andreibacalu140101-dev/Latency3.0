import math
from typing import List, Optional, Tuple


class PredictionMarketRiskManager:
    """
    Motor Matemático Institucional para Prediction Markets.

    Implementa LMSR, Expected Value con Edge Real y Fractional Quarter-Kelly.
    """

    def __init__(self, liquidity_b: float = 100.0, kelly_fraction: float = 0.25) -> None:
        """
        Args:
            liquidity_b:    Profundidad del mercado según el modelo LMSR. Debe ser > 0.
            kelly_fraction: Multiplicador de mitigación de varianza.
                            0.25 = Quarter-Kelly (recomendado para HFT).
                            Rango esperado: (0, 1].
        """
        if liquidity_b <= 0:
            raise ValueError("La liquidez 'b' del mercado debe ser > 0")
        if not (0.0 < kelly_fraction <= 1.0):
            raise ValueError("kelly_fraction debe estar en el rango (0, 1]")

        self.b: float = liquidity_b
        self.kappa: float = kelly_fraction

    # ------------------------------------------------------------------
    # Expected Value
    # ------------------------------------------------------------------

    def calculate_ev(self, beta: float, current_price: float) -> float:
        """
        Calcula el Valor Esperado (EV) real del trade midiendo el Edge propio.

        ALGEBRAIC CORRECTION (Staff Engineer Note):
        La directriz sugería: EV = beta*(1-p) - (1-beta)*p - beta - p
        Esa fórmula se reduce algebraicamente a -2p, lo que carece de sentido.
        El retorno de un contrato binario que paga $1 por ganar y $0 por perder,
        costando 'p':

            EV = beta * (1 - p) + (1 - beta) * (-p)
               = beta - beta*p - p + beta*p
               = beta - p

        Args:
            beta:          Probabilidad estimada interna (Edge real). Rango [0, 1].
            current_price: Precio implícito actual del mercado.  Rango [0, 1].

        Returns:
            EV escalar. Si ev <= 0, NO operar.
        """
        if not (0.0 <= beta <= 1.0) or not (0.0 <= current_price <= 1.0):
            raise ValueError(
                "beta y current_price deben estar en el dominio [0, 1]; "
                f"recibidos: beta={beta}, current_price={current_price}"
            )
        return beta - current_price

    # ------------------------------------------------------------------
    # LMSR
    # ------------------------------------------------------------------

    def calculate_lmsr_cost(self, q_shares: List[float]) -> float:
        """
        Calcula el costo total del mercado bajo la Logarithmic Market Scoring Rule.

            C(q) = b * ln( Σ e^(q_i / b) )

        Evita Overflow/Underflow mediante el truco Log-Sum-Exp.

        Args:
            q_shares: Acciones en cada dirección, p. ej. [q_yes, q_no].

        Returns:
            Valor de la función de costo C(q).
        """
        if not q_shares:
            return 0.0

        # Log-Sum-Exp: ln(e^x + e^y) = m + ln(e^(x-m) + e^(y-m)),  m = max
        scaled = [q / self.b for q in q_shares]
        m = max(scaled)
        sum_exp = sum(math.exp(x - m) for x in scaled)
        return self.b * (m + math.log(sum_exp))

    def calculate_slippage(
        self,
        current_shares: List[float],
        order_qty: float,
        target_index: int = 0,
    ) -> float:
        """
        Calcula el costo marginal ("average fill") para entrar en una posición.

            slippage = C(q + Δq) - C(q)

        Args:
            current_shares: Acciones actuales, p. ej. [q_yes, q_no].
            order_qty:      Cantidad adicional a comprar.
            target_index:   0 para YES, 1 para NO.

        Returns:
            Costo real a pagar (siempre ≥ 0 para order_qty ≥ 0).
        """
        if order_qty < 0:
            raise ValueError("order_qty debe ser >= 0")
        if not (0 <= target_index < len(current_shares)):
            raise IndexError(f"target_index={target_index} fuera de rango para q_shares de tamaño {len(current_shares)}")

        cost_before = self.calculate_lmsr_cost(current_shares)
        new_shares = list(current_shares)
        new_shares[target_index] += order_qty
        return self.calculate_lmsr_cost(new_shares) - cost_before

    # ------------------------------------------------------------------
    # Quarter-Kelly
    # ------------------------------------------------------------------

    def calculate_quarter_kelly(self, current_price: float, current_q: float) -> float:
        """
        Fractional Kelly parametrizado para AMMs / Prediction Markets.

            f*    = (p * b - q) / b
            f_adj = f* × kappa

        Args:
            current_price: Precio del token (probabilidad implícita) en [0, 1].
            current_q:     Inventario o acciones actuales en ese lado del mercado.

        Returns:
            Fracción ajustada a arriesgar ∈ [0, ∞). Nunca negativa (piso en 0.0).
        """
        f_star = (current_price * self.b - current_q) / self.b
        return max(0.0, f_star * self.kappa)

    # ------------------------------------------------------------------
    # Convenience: EV-gated Kelly
    # ------------------------------------------------------------------

    def evaluate_and_size(
        self,
        beta: float,
        current_price: float,
        current_q: float,
        capital: float,
    ) -> Tuple[float, float, Optional[float]]:
        """
        Combina la comprobación de EV y el cálculo de tamaño en una sola llamada.

        Args:
            beta:          Probabilidad estimada interna.
            current_price: Precio de mercado implícito.
            current_q:     Inventario actual en el lado del mercado.
            capital:       Capital disponible en USD.

        Returns:
            (ev, kelly_fraction, position_size_usd)
            position_size_usd es None si ev <= 0 (no operar).
        """
        ev = self.calculate_ev(beta, current_price)
        if ev <= 0.0:
            return ev, 0.0, None

        kelly_frac = self.calculate_quarter_kelly(current_price, current_q)
        position_usd = capital * kelly_frac if kelly_frac > 0.0 else None
        return ev, kelly_frac, position_usd


# ---------------------------------------------------------------------------
# Smoke test standalone
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    risk = PredictionMarketRiskManager(liquidity_b=100.0)

    ev = risk.calculate_ev(beta=0.60, current_price=0.50)
    print(f"EV (edge 60%, precio 50c): {ev:.2f}")  # 0.10

    shares = [50.0, 50.0]
    slippage = risk.calculate_slippage(shares, order_qty=10.0, target_index=0)
    print(f"Costo de comprar 10 YES: {slippage:.4f}")

    qk = risk.calculate_quarter_kelly(current_price=0.50, current_q=10.0)
    print(f"Quarter-Kelly fraccionario: {qk:.4f}")  # 0.10

    ev2, frac, size = risk.evaluate_and_size(0.65, 0.50, 10.0, 100_000.0)
    print(f"evaluate_and_size → EV={ev2:.2f}, frac={frac:.4f}, size=${size:,.2f}")
