import math
from typing import List

class PredictionMarketRiskManager:
    """
    Motor Matemático Institucional para Prediction Markets.
    Implementa LMSR, Expected Value con Edge Real y Fractional Quarter-Kelly.
    """
    
    def __init__(self, liquidity_b: float = 100.0, kelly_fraction: float = 0.25):
        """
        Args:
            liquidity_b: Profundidad del mercado según el modelo LMSR.
            kelly_fraction: Multiplicador de mitigación de varianza (0.25 = Quarter-Kelly).
        """
        if liquidity_b <= 0:
            raise ValueError("La liquidez 'b' del mercado debe ser > 0")
            
        self.b = liquidity_b
        self.kappa = kelly_fraction

    def calculate_ev(self, beta: float, current_price: float) -> float:
        """
        Calcula el Valor Esperado (Expected Value) real del trade midiendo el propio Edge.
        
        ALGEBRAIC CORRECTION (Staff Engineer Note):
        La directriz sugería: EV = beta*(1-p) - (1-beta)*p - beta - p
        Esa fórmula se reduce algebraicamente a -2p, lo que matemáticamente carece de sentido.
        El retorno de un contrato binario que paga $1 por ganar y $0 por perder, costando 'p':
        EV = (Probabilidad de Ganar * Beneficio Neto) + (Probabilidad de Perder * Pérdida Neta)
        EV = beta * (1 - p) + (1 - beta) * (-p)
        EV = beta - beta*p - p + beta*p = beta - p
        
        Args:
            beta: Probabilidad estimada interna (Edge real del modelo). Rango [0, 1].
            current_price: Precio implícito actual del mercado. Rango [0, 1].
            
        Returns:
            Valor del EV (Si ev <= 0, NO SE DEBE OPERAR).
        """
        if not (0.0 <= beta <= 1.0) or not (0.0 <= current_price <= 1.0):
            raise ValueError("Beta y current_price deben estar confinados en el dominio [0, 1]")
            
        return beta - current_price

    def calculate_lmsr_cost(self, q_shares: List[float]) -> float:
        """
        Calcula el costo total del mercado bajo la Logarithmic Market Scoring Rule (LMSR).
        C(q) = b * ln(sum(e^(q_i / b)))
        
        Evita Overflow/Underflow usando un truco numérico (Log-Sum-Exp).
        
        Args:
            q_shares: Lista con las acciones en cada dirección [q_yes, q_no].
            
        Returns:
            Valor de la función de costo C(q).
        """
        if not q_shares:
            return 0.0
            
        # Log-Sum-Exp Trick para evitar desbordamientos:
        # ln(e^x + e^y) = m + ln(e^(x-m) + e^(y-m)) donde m = max(x, y)
        scaled_q = [q / self.b for q in q_shares]
        m = max(scaled_q)
        
        sum_exp = sum(math.exp(x - m) for x in scaled_q)
        return self.b * (m + math.log(sum_exp))

    def calculate_slippage(self, current_shares: List[float], order_qty: float, target_index: int = 0) -> float:
        """
        Calcula el costo marginal ("average fill") para entrar en una posición.
        
        Args:
            current_shares: Lista de acciones actuales [q_yes, q_no].
            order_qty: Cantidad 'q' que deseamos comprar.
            target_index: 0 para 'YES', 1 para 'NO'.
            
        Returns:
            Costo real a pagar por el lote (Cost_After - Cost_Before).
        """
        cost_before = self.calculate_lmsr_cost(current_shares)
        
        new_shares = list(current_shares)
        new_shares[target_index] += order_qty
        
        cost_after = self.calculate_lmsr_cost(new_shares)
        
        return cost_after - cost_before

    def calculate_quarter_kelly(self, current_price: float, current_q: float) -> float:
        """
        Implementa el Fractional Kelly parametrizado (Quarter-Kelly) para AMMs / Prediction Markets.
        
        Fórmula directriz: f* = (p * b - q) / b
        f_adj = f* * kappa (0.25)
        
        Args:
            current_price: Precio del token (probabilidad implícita en [0, 1]).
            current_q: Inventario o acciones actuales 'q' en en ese lado del mercado.
            
        Returns:
            f_adj: Fracción ajustada a arriesgar que previene Risk of Ruin.
        """
        if self.b == 0:
            raise ZeroDivisionError("Liquidez b no puede ser cero.")
            
        f_star = ((current_price * self.b) - current_q) / self.b
        
        f_adj = f_star * self.kappa
        
        # Quarter-Kelly jamás debe devolver valores invertidos si la fórmula arroja negativos 
        # (indica mercado saturado). Maximizamos piso en 0.0.
        return max(0.0, f_adj)

# Example Usage & Edge Cases Safety (Zero Division, bounds)
if __name__ == "__main__":
    risk = PredictionMarketRiskManager(liquidity_b=100.0)
    
    ev = risk.calculate_ev(beta=0.60, current_price=0.50)
    print(f"EV (Edge: 60%, Precio: 50c): {ev:.2f}")  # Debe ser 0.10
    
    # Costo LMSR
    shares = [50.0, 50.0]
    c_initial = risk.calculate_lmsr_cost(shares)
    
    c_slippage = risk.calculate_slippage(shares, order_qty=10.0, target_index=0)
    print(f"Costo de comprar 10 YES: {c_slippage:.2f}")
    
    # Quarter Kelly
    qk = risk.calculate_quarter_kelly(current_price=0.50, current_q=10.0)
    print(f"Quarter-Kelly Fraccionario: {qk:.4f}")
