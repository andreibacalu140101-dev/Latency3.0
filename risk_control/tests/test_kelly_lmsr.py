import math
import pytest
from risk_control.kelly_calculator.kelly import PredictionMarketRiskManager

class TestQuantitativeMaths:
    
    def setup_method(self):
        self.risk = PredictionMarketRiskManager(liquidity_b=100.0, kelly_fraction=0.25)
        
    def test_expected_value_bounds(self):
        """El EV jamás debe calcularse sobre p < 0 o p > 1."""
        with pytest.raises(ValueError):
            self.risk.calculate_ev(beta=0.6, current_price=1.5)
            
        with pytest.raises(ValueError):
            self.risk.calculate_ev(beta=-0.1, current_price=0.5)
            
        # EV de un edge del 60% cuando el precio es 50% = 0.10 (Positive Edge)
        assert math.isclose(self.risk.calculate_ev(0.6, 0.5), 0.10)
        
        # EV Negativo (Trampa destructiva de saldo)
        assert self.risk.calculate_ev(0.4, 0.5) < 0.0

    def test_lmsr_monotonicity(self):
        """LMSR debe incrementar su costo total a medida que aumenta la demanda 'q'"""
        q_init = [10.0, 10.0]
        cost_base = self.risk.calculate_lmsr_cost(q_init)
        
        # Comprar más 'YES' (Indice 0)
        q_more_yes = [20.0, 10.0]
        cost_higher = self.risk.calculate_lmsr_cost(q_more_yes)
        
        assert cost_higher > cost_base

    def test_lmsr_extreme_liquidity_anti_overflow(self):
        """
        Prueba límite: ¿Explotará Exponential Math (e^x) de LMSR 
        si vendemos/compramos un trillón de acciones?
        Debería estabilizarse gracias al truco Log-Sum-Exp.
        """
        extreme_q = [1_000_000_000.0, 10.0]  # Sin log-sum-exp, math.exp(10^9 / 100) -> OverflowError
        try:
            cost = self.risk.calculate_lmsr_cost(extreme_q)
            assert cost > 0.0
        except OverflowError:
            pytest.fail("LMSR Math explotó por desbordamiento de memoria flotante.")

    def test_quarter_kelly(self):
        """Quarter Kelly debe devolver exactamente el 25% de la fracción óptica de Kelly, o Cero."""
        price = 0.50
        q = 10.0
        # b = 100
        # Formula: f* = (p*b - q) / b = (50 - 10) / 100 = 40 / 100 = 0.40
        # f_adj = 0.40 * 0.25 (Quarter-Kelly) = 0.10
        expected = 0.10
        
        f_adj = self.risk.calculate_quarter_kelly(current_price=price, current_q=q)
        assert math.isclose(f_adj, expected)
        
        # Test mercado saturado (Negativo derivado en 0.0 como piso)
        # q = 60, (50 - 60)/100 = -0.10 -> floor -> 0.0
        assert self.risk.calculate_quarter_kelly(0.50, 60.0) == 0.0
