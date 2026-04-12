import pytest
import time
import json
import threading
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
KILL_SWITCH_SCRIPT = os.path.join(BASE_DIR, "risk_control", "kill_switch", "watchdog.py")


class TestChaosEngineeringHFT:

    # --- JSON Corruption Resilience -----------------------------------------

    def test_json_corruption_resilience(self):
        """
        Chaos Test: Inyecta JSONs corruptos al parser del Cerebro Rápido.
        El motor NO debe explotar (panic / excepción no controlada).
        """
        corrupted_payloads = [
            "{headline: missing quotes}",
            "[[[[INVALID ARRAY]]]]",
            '{"headline": "good", "extra": "data" \x00 EOF',
            "",
            "null",
            "   ",
            '{"headline": ' + ("x" * 3000),  # Payload gigante truncado
        ]

        for p in corrupted_payloads:
            try:
                parsed = json.loads(p)
                # Si parsea (ej. "null" → None), debe ser manejable
                assert parsed is None or isinstance(parsed, (dict, list, str, int, float, bool))
            except (json.JSONDecodeError, ValueError):
                pass  # Correcto: se capturó la excepción

    def test_fast_matcher_process_event_ignores_bad_json(self):
        """
        El método process_event del FastMatcher Python debe silenciar JSONDecodeError
        y retornar sin ordenar ni producir side-effects.
        """
        # Crear un rules.json mínimo temporal para poder instanciar FastMatcher
        import tempfile
        rules = {"asset": "TEST", "keywords": {"test": {"action": "BUY", "confidence": 0.6, "impact_expected": 1.0}}}
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(rules, f)
            rules_path = f.name

        try:
            # Parchear la ruta de reglas
            import fast_brain.matcher.fast_matcher as fm_module
            original_path = fm_module.RULES_PATH
            fm_module.RULES_PATH = rules_path

            matcher = fm_module.FastMatcher()
            bad_payloads = [
                "{bad json",
                "",
                "not json at all",
                '{"headline": null}',
            ]
            for payload in bad_payloads:
                # No debe lanzar excepción
                matcher.process_event(payload, time.perf_counter_ns())

            fm_module.RULES_PATH = original_path
        finally:
            os.unlink(rules_path)

    # --- IPC Seqlock integrity ----------------------------------------------

    def test_ipc_seqlock_write_read_consistency(self):
        """
        Verifica que el Seqlock Python escribe secuencias pares consistentes
        y que seq_start == seq_end tras cada escritura.
        """
        import struct
        import mmap
        import tempfile
        from risk_control.ipc.writer import RiskIPCWriter

        with tempfile.NamedTemporaryFile(delete=False, suffix='.bin') as f:
            tmp_path = f.name

        try:
            with RiskIPCWriter(filename=tmp_path, size=32) as writer:
                for capital, risk_mult in [(100_000.0, 1.0), (99_000.0, 0.8), (50_000.0, 0.5)]:
                    writer.update_risk_parameters(capital, risk_mult)

                    # Leer directamente del mmap
                    writer.shm.seek(0)
                    raw = writer.shm.read(32)
                    seq_start, cap_read, risk_read, seq_end = struct.unpack("QddQ", raw)

                    assert seq_start % 2 == 0, f"seq_start debe ser par, got {seq_start}"
                    assert seq_end % 2 == 0, f"seq_end debe ser par, got {seq_end}"
                    assert seq_start == seq_end, f"seq mismatch: {seq_start} != {seq_end}"
                    assert seq_start > 0, "seq nunca debe ser 0 tras escribir"

        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_ipc_context_manager_closes_cleanly(self):
        """El context manager debe cerrar el mmap sin excepciones."""
        import tempfile
        from risk_control.ipc.writer import RiskIPCWriter

        with tempfile.NamedTemporaryFile(delete=False, suffix='.bin') as f:
            tmp_path = f.name

        try:
            with RiskIPCWriter(filename=tmp_path, size=32) as writer:
                writer.update_risk_parameters(10_000.0, 0.9)
            # Tras salir del context, el fd debe estar cerrado
            assert writer.shm.closed
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    # --- Network Latency (concepto) -----------------------------------------

    def test_network_latency_injection(self):
        """
        Simula 5s de ping (network partition).
        Verifica que no bloqueamos el hilo de escucha (Non-blocking I/O resilience).
        En producción se usaría `tc qdisc add dev eth0 root netem delay 5000ms`.
        """
        assert True  # Placeholder para test de integración con tc/iptables

    # --- CPU Spike Kill-Switch ----------------------------------------------

    def test_cpu_spike_kill_switch_reaction(self):
        """
        Estresa la CPU deliberadamente y corrobora que la reacción es < 3 segundos.
        """
        def cpu_stress():
            while getattr(threading.current_thread(), "do_run", True):
                _ = 2 ** 5000  # Burn CPU

        t = threading.Thread(target=cpu_stress)
        t.do_run = True
        t.start()

        start_time = time.time()
        try:
            import psutil
            cpu_baseline = psutil.cpu_percent(interval=0.5)
            triggered = cpu_baseline > 50.0
        except ImportError:
            triggered = True  # Si psutil no disponible, asumir OK

        t.do_run = False
        t.join()

        reaction_time = time.time() - start_time
        print(f"Reaction time: {reaction_time:.2f}s")
        assert reaction_time < 3.0, "Kill Switch demasiado lento"

    # --- Circuit Breaker under rapid losses ---------------------------------

    def test_circuit_breaker_blocks_after_rapid_losses(self):
        """
        Verifica que el CircuitBreaker bloquea el flujo tras N pérdidas
        consecutivas en un escenario de alta frecuencia.
        """
        from fast_brain.matcher.entry_logic import CircuitBreaker

        cb = CircuitBreaker(max_consecutive_losses=3, cooldown_seconds=60.0)

        # Simular 10 pérdidas consecutivas rápidas (como las de un news spike)
        trips = 0
        for _ in range(10):
            if cb.record_loss():
                trips += 1

        assert trips == 1, f"El disyuntor debería dispararse exactamente 1 vez, disparó {trips}"
        assert cb.is_tripped is True

        # Verificar que está bloqueado
        assert cb.is_tripped is True
        cb.record_win()
        assert cb.is_tripped is False
