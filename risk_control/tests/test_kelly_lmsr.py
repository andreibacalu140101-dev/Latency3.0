import math
import pytest
from risk_control.kelly_calculator.kelly import PredictionMarketRiskManager
from risk_control.kelly_calculator.mt5_kelly import MT5RiskManager


# ===========================================================================
# PredictionMarketRiskManager
# ===========================================================================

class TestQuantitativeMaths:

    def setup_method(self):
        self.risk = PredictionMarketRiskManager(liquidity_b=100.0, kelly_fraction=0.25)

    # --- Constructor validation -------------------------------------------

    def test_invalid_liquidity_b_raises(self):
        with pytest.raises(ValueError):
            PredictionMarketRiskManager(liquidity_b=0.0)
        with pytest.raises(ValueError):
            PredictionMarketRiskManager(liquidity_b=-50.0)

    def test_invalid_kelly_fraction_raises(self):
        with pytest.raises(ValueError):
            PredictionMarketRiskManager(kelly_fraction=0.0)
        with pytest.raises(ValueError):
            PredictionMarketRiskManager(kelly_fraction=1.5)

    # --- calculate_ev -------------------------------------------------------

    def test_expected_value_bounds(self):
        """EV jamás debe calcularse sobre p < 0 o p > 1."""
        with pytest.raises(ValueError):
            self.risk.calculate_ev(beta=0.6, current_price=1.5)
        with pytest.raises(ValueError):
            self.risk.calculate_ev(beta=-0.1, current_price=0.5)

        assert math.isclose(self.risk.calculate_ev(0.6, 0.5), 0.10)
        assert self.risk.calculate_ev(0.4, 0.5) < 0.0

    def test_ev_zero_edge(self):
        """EV == 0 cuando beta == current_price (mercado perfectamente eficiente)."""
        assert math.isclose(self.risk.calculate_ev(0.5, 0.5), 0.0)

    def test_ev_extreme_values(self):
        """EV correcto en los extremos del dominio."""
        assert math.isclose(self.risk.calculate_ev(1.0, 0.0), 1.0)
        assert math.isclose(self.risk.calculate_ev(0.0, 1.0), -1.0)

    # --- calculate_lmsr_cost ------------------------------------------------

    def test_lmsr_monotonicity(self):
        """LMSR debe incrementar su costo a medida que aumenta la demanda."""
        cost_base = self.risk.calculate_lmsr_cost([10.0, 10.0])
        cost_higher = self.risk.calculate_lmsr_cost([20.0, 10.0])
        assert cost_higher > cost_base

    def test_lmsr_empty_returns_zero(self):
        assert self.risk.calculate_lmsr_cost([]) == 0.0

    def test_lmsr_extreme_liquidity_anti_overflow(self):
        """
        Sin Log-Sum-Exp, math.exp(10^9 / 100) lanzaría OverflowError.
        Debe estabilizarse correctamente.
        """
        extreme_q = [1_000_000_000.0, 10.0]
        try:
            cost = self.risk.calculate_lmsr_cost(extreme_q)
            assert cost > 0.0
        except OverflowError:
            pytest.fail("LMSR Math explotó por desbordamiento.")

    def test_lmsr_symmetry(self):
        """Mercado balanceado [q, q] debe tener costo > 0."""
        assert self.risk.calculate_lmsr_cost([100.0, 100.0]) > 0.0

    # --- calculate_slippage -------------------------------------------------

    def test_slippage_positive_order(self):
        """Comprar un lote positivo siempre debe tener costo > 0."""
        slippage = self.risk.calculate_slippage([50.0, 50.0], order_qty=10.0)
        assert slippage > 0.0

    def test_slippage_zero_order(self):
        """Comprar 0 no tiene costo."""
        slippage = self.risk.calculate_slippage([50.0, 50.0], order_qty=0.0)
        assert math.isclose(slippage, 0.0)

    def test_slippage_invalid_index_raises(self):
        with pytest.raises(IndexError):
            self.risk.calculate_slippage([50.0, 50.0], order_qty=5.0, target_index=5)

    def test_slippage_negative_order_raises(self):
        with pytest.raises(ValueError):
            self.risk.calculate_slippage([50.0, 50.0], order_qty=-1.0)

    # --- calculate_quarter_kelly --------------------------------------------

    def test_quarter_kelly(self):
        """f_adj debe ser exactamente el 25% de f*."""
        # f* = (0.50 * 100 - 10) / 100 = 0.40
        # f_adj = 0.40 * 0.25 = 0.10
        f_adj = self.risk.calculate_quarter_kelly(current_price=0.50, current_q=10.0)
        assert math.isclose(f_adj, 0.10)

    def test_quarter_kelly_saturated_market(self):
        """Mercado saturado (q > p*b) debe devolver 0.0."""
        assert self.risk.calculate_quarter_kelly(0.50, 60.0) == 0.0

    def test_quarter_kelly_full_fraction(self):
        """Con q=0 y precio=0.5, f* = 0.5, f_adj = 0.125."""
        f_adj = self.risk.calculate_quarter_kelly(current_price=0.50, current_q=0.0)
        assert math.isclose(f_adj, 0.125)  # 0.5 * 0.25

    # --- evaluate_and_size --------------------------------------------------

    def test_evaluate_and_size_positive_ev(self):
        ev, frac, size = self.risk.evaluate_and_size(0.65, 0.50, 10.0, 100_000.0)
        assert ev > 0.0
        assert frac > 0.0
        assert size is not None and size > 0.0

    def test_evaluate_and_size_negative_ev(self):
        ev, frac, size = self.risk.evaluate_and_size(0.40, 0.50, 10.0, 100_000.0)
        assert ev < 0.0
        assert frac == 0.0
        assert size is None

    def test_evaluate_and_size_zero_ev(self):
        ev, frac, size = self.risk.evaluate_and_size(0.50, 0.50, 10.0, 100_000.0)
        assert math.isclose(ev, 0.0)
        assert size is None


# ===========================================================================
# MT5RiskManager
# ===========================================================================

class TestMT5RiskManager:

    def setup_method(self):
        self.rm = MT5RiskManager(kelly_fraction=0.25, commission_per_lot=7.0)

    def test_invalid_kelly_fraction_raises(self):
        with pytest.raises(ValueError):
            MT5RiskManager(kelly_fraction=0.0)

    def test_invalid_commission_raises(self):
        with pytest.raises(ValueError):
            MT5RiskManager(commission_per_lot=-1.0)

    def test_filter_by_spread_rejects_wide(self):
        """Spread 8 pip vs EV 10 pip → ratio 1.25 < 1.5 → rechazar."""
        assert self.rm.filter_by_spread(10.0, 8.0) is False

    def test_filter_by_spread_approves_tight(self):
        """Spread 2 pip vs EV 10 pip → ratio 5.0 > 1.5 → aprobar."""
        assert self.rm.filter_by_spread(10.0, 2.0) is True

    def test_filter_by_spread_zero_ev_rejects(self):
        assert self.rm.filter_by_spread(0.0, 2.0) is False

    def test_filter_by_spread_negative_ev_rejects(self):
        assert self.rm.filter_by_spread(-5.0, 2.0) is False

    def test_calculate_lots_basic(self):
        """Quarter-Kelly en cuenta de $100k con ratio 1:1."""
        lots = self.rm.calculate_lots(
            win_prob_beta=0.60,
            win_loss_ratio=1.0,
            free_margin=100_000.0,
            margin_per_lot=1_000.0,
        )
        assert lots >= 0.01

    def test_calculate_lots_zero_edge(self):
        """Kelly negativo → 0 lotes."""
        lots = self.rm.calculate_lots(
            win_prob_beta=0.40,
            win_loss_ratio=1.0,
            free_margin=100_000.0,
            margin_per_lot=1_000.0,
        )
        assert lots == 0.0

    def test_calculate_ftmo_lots_daily_limit_exhausted(self):
        """Límite diario ya consumido → 0 lotes."""
        lots = self.rm.calculate_ftmo_lots(
            win_prob_beta=0.70,
            win_loss_ratio=1.5,
            account_balance=100_000.0,
            daily_loss_accumulated=5_001.0,  # Supera el 5%
            margin_per_lot=1_000.0,
        )
        assert lots == 0.0

    def test_calculate_ftmo_lots_with_budget_remaining(self):
        """Con margen diario disponible, debe calcular lotes positivos."""
        lots = self.rm.calculate_ftmo_lots(
            win_prob_beta=0.65,
            win_loss_ratio=1.2,
            account_balance=100_000.0,
            daily_loss_accumulated=1_000.0,
            margin_per_lot=1_000.0,
        )
        assert lots >= 0.01

    def test_pip_value_usd(self):
        assert math.isclose(MT5RiskManager.pip_value_usd(2.0, 10.0), 20.0)
