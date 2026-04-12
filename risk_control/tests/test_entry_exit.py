"""
Tests para entry_logic.py y exit_logic.py.
Cubre TradeEvaluator, CircuitBreaker y DynamicExitManager.
"""
import time
import math
import pytest

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from fast_brain.matcher.entry_logic import TradeEvaluator, CircuitBreaker
from fast_brain.matcher.exit_logic import DynamicExitManager


# ===========================================================================
# TradeEvaluator
# ===========================================================================

class TestTradeEvaluator:

    def test_surprise_edge_above_threshold(self):
        news = {"actual": 0.8, "forecast": 0.3, "threshold": 0.3}
        assert TradeEvaluator.evaluate_surprise_edge(news) is True

    def test_surprise_edge_below_threshold(self):
        news = {"actual": 0.4, "forecast": 0.3, "threshold": 0.3}
        assert TradeEvaluator.evaluate_surprise_edge(news) is False

    def test_surprise_edge_exactly_at_threshold(self):
        """Exactamente en el umbral: abs(0.6 - 0.3) == 0.3, NO supera (>), rechazar."""
        news = {"actual": 0.6, "forecast": 0.3, "threshold": 0.3}
        assert TradeEvaluator.evaluate_surprise_edge(news) is False

    def test_surprise_edge_missing_keys_defaults_to_zero(self):
        """Claves ausentes usan 0.0 como default; si threshold=0 cualquier diferencia pasa."""
        news = {"actual": 0.1}
        assert TradeEvaluator.evaluate_surprise_edge(news) is True  # |0.1-0| > 0

    def test_surprise_edge_negative_surprise(self):
        """Sorpresa negativa (actual < forecast) también debe ser detectada."""
        news = {"actual": 0.1, "forecast": 0.8, "threshold": 0.3}
        assert TradeEvaluator.evaluate_surprise_edge(news) is True  # |-0.7| > 0.3

    def test_spread_guard_approves_tight_spread(self):
        """Spread 1 pip con EV 10 pips → fricción 0.10 < 4.0 → aprobado."""
        assert TradeEvaluator.spread_guard(10.0, 1.0) is True

    def test_spread_guard_rejects_wide_spread(self):
        """Spread 5 pip con EV 10 pips → fricción 5 > 4 (40%) → rechazado."""
        assert TradeEvaluator.spread_guard(10.0, 5.0) is False

    def test_spread_guard_exactly_at_limit(self):
        """Spread exactamente al 40% del EV → NO supera el umbral → aprobado."""
        # 4 pips spread, EV 10 pips → 4 <= 4.0 → True
        assert TradeEvaluator.spread_guard(10.0, 4.0) is True

    def test_spread_guard_zero_expected_profit_rejects(self):
        """Sin ganancia esperada siempre rechazar."""
        assert TradeEvaluator.spread_guard(0.0, 1.0) is False

    def test_spread_guard_negative_expected_profit_rejects(self):
        assert TradeEvaluator.spread_guard(-5.0, 1.0) is False


# ===========================================================================
# CircuitBreaker
# ===========================================================================

class TestCircuitBreaker:

    def test_not_tripped_initially(self):
        cb = CircuitBreaker(max_consecutive_losses=3)
        assert cb.is_tripped is False
        assert cb.consecutive_losses == 0

    def test_trips_after_max_losses(self):
        cb = CircuitBreaker(max_consecutive_losses=3)
        cb.record_loss()
        cb.record_loss()
        assert cb.is_tripped is False
        tripped = cb.record_loss()
        assert tripped is True
        assert cb.is_tripped is True

    def test_win_resets_loss_counter(self):
        cb = CircuitBreaker(max_consecutive_losses=3)
        cb.record_loss()
        cb.record_loss()
        cb.record_win()
        assert cb.consecutive_losses == 0
        assert cb.is_tripped is False

    def test_win_clears_trip(self):
        cb = CircuitBreaker(max_consecutive_losses=2)
        cb.record_loss()
        cb.record_loss()
        assert cb.is_tripped is True
        cb.record_win()
        assert cb.is_tripped is False

    def test_record_loss_returns_false_when_already_tripped(self):
        cb = CircuitBreaker(max_consecutive_losses=2)
        cb.record_loss()
        cb.record_loss()
        assert cb.is_tripped is True
        # Una pérdida adicional no dispara de nuevo (ya está disparado)
        result = cb.record_loss()
        assert result is False

    def test_cooldown_resets_automatically(self):
        cb = CircuitBreaker(max_consecutive_losses=2, cooldown_seconds=0.05)
        cb.record_loss()
        cb.record_loss()
        assert cb.is_tripped is True
        time.sleep(0.1)
        assert cb.is_tripped is False  # cooldown expirado
        assert cb.consecutive_losses == 0

    def test_seconds_until_reset_zero_when_not_tripped(self):
        cb = CircuitBreaker()
        assert cb.seconds_until_reset == 0.0

    def test_seconds_until_reset_positive_when_tripped(self):
        cb = CircuitBreaker(max_consecutive_losses=1, cooldown_seconds=60.0)
        cb.record_loss()
        remaining = cb.seconds_until_reset
        assert 0.0 < remaining <= 60.0

    def test_invalid_max_losses_raises(self):
        with pytest.raises(ValueError):
            CircuitBreaker(max_consecutive_losses=0)

    def test_invalid_cooldown_raises(self):
        with pytest.raises(ValueError):
            CircuitBreaker(cooldown_seconds=0.0)


# ===========================================================================
# DynamicExitManager
# ===========================================================================

class TestDynamicExitManager:

    POINT = 0.00001  # EURUSD pip size

    def _make_manager(self, action_type=0, entry_price=1.10000):
        return DynamicExitManager(
            entry_price=entry_price,
            action_type=action_type,
            point=self.POINT,
        )

    # --- Time-Stop ----------------------------------------------------------

    def test_time_stop_not_triggered_initially(self):
        em = self._make_manager()
        assert em.check_time_stop(max_hold_seconds=45.0) is False

    def test_time_stop_triggers_after_deadline(self):
        em = self._make_manager()
        # Simular que el trade lleva más de 0 segundos
        em.entry_time = time.time() - 50.0  # 50 segundos atrás
        assert em.check_time_stop(max_hold_seconds=45.0) is True

    # --- Shadow Trailing Stop -----------------------------------------------

    def test_trailing_not_active_before_activation_pips(self):
        em = self._make_manager(action_type=0, entry_price=1.10000)
        # Solo 1 pip de ganancia, activation_pips=3 → no debe activar
        assert em.check_shadow_trailing_stop(
            current_price=1.10010, activation_pips=3.0, distance_pips=1.5
        ) is False
        assert em.trailing_locked is False

    def test_trailing_activates_and_stops(self):
        em = self._make_manager(action_type=0, entry_price=1.10000)
        # Subida de 5 pips → activa trailing (activation_pips=3)
        em.check_shadow_trailing_stop(1.10050, activation_pips=3.0, distance_pips=1.5)
        assert em.trailing_locked is True
        assert em.highest_profit_pips > 0.0

        # Retroceso de 2 pips desde el pico (distance_pips=1.5) → cierre
        triggered = em.check_shadow_trailing_stop(1.10030, activation_pips=3.0, distance_pips=1.5)
        assert triggered is True

    def test_trailing_sell_direction(self):
        em = self._make_manager(action_type=1, entry_price=1.10000)
        # Bajada de 5 pips para SELL
        em.check_shadow_trailing_stop(1.09950, activation_pips=3.0, distance_pips=1.5)
        assert em.trailing_locked is True

        # Rebote de 2 pips → cierre
        triggered = em.check_shadow_trailing_stop(1.09970, activation_pips=3.0, distance_pips=1.5)
        assert triggered is True

    # --- Velocity Exhaustion ------------------------------------------------

    def test_velocity_not_triggered_with_few_ticks(self):
        em = self._make_manager()
        t = time.time()
        for i in range(49):
            triggered = em.check_velocity_exhaustion(1.10000 + i * self.POINT, t + i * 0.1)
        assert triggered is False  # Solo 49 ticks, necesitamos 50

    def test_velocity_triggers_on_stagnant_price(self):
        em = self._make_manager()
        t = time.time()
        # 50 ticks con precio estacionario durante 100 segundos → velocidad ≈ 0
        for i in range(50):
            triggered = em.check_velocity_exhaustion(1.10000, t + i * 2.0)
        assert triggered is True  # velocidad < 0.2 pips/s

    def test_velocity_not_triggered_on_fast_price(self):
        em = self._make_manager()
        t = time.time()
        # 50 ticks con precio moviéndose rápidamente (1 pip cada 0.01 segundos)
        for i in range(50):
            triggered = em.check_velocity_exhaustion(
                1.10000 + i * 10 * self.POINT,  # 10 pips cada tick
                t + i * 0.01,
            )
        assert triggered is False

    def test_deque_maxlen_prevents_memory_leak(self):
        """El deque nunca debe superar 50 elementos."""
        em = self._make_manager()
        t = time.time()
        for i in range(200):
            em.check_velocity_exhaustion(1.10000, t + i * 0.1)
        assert len(em.price_history) <= 50

    # --- should_exit convenience --------------------------------------------

    def test_should_exit_time(self):
        em = self._make_manager()
        em.entry_time = time.time() - 50.0
        result = em.should_exit(1.10000, time.time())
        assert result == "time"

    def test_should_exit_none_when_no_triggers(self):
        em = self._make_manager()
        result = em.should_exit(1.10000, time.time())
        assert result is None
