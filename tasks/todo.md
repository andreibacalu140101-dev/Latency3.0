# Plan de Tareas: Integración de Ejecución MetaTrader 5 (Latencia HFT)

## Fase 1: Arquitectura HFT Tradicional (ZMQ + MQL5)
- [x] **Diseño del Puente:** Utilizar ZeroMQ (TCP Sockets Locales sobre red *loopback* 127.0.0.1) implementando patrón `PUSH/PULL` o `PUB/SUB`.
- [x] **Desarrollo del Expert Advisor (MQL5):** Crear `mt5_bridge.mq5` que corra en cada tick dentro de MT5.

## Fase 2: Motor Lógico de Riesgo (Forex/Índices)
- [x] Eliminar lógica LMSR (Profundidad algorítmica de AMM).
- [x] Implementar **Filtro de Spread**: Si el `Spread Promedio > EV Esperado` cancelar.
- [x] Refactorizar **Quarter-Kelly a Lotes (Lots)**.
- [x] Crear estructura de **Trailing Stop Lógico** (Simulado en memoria).

## Fase 3: Fast Matcher y Enrutamiento
- [x] Inyectar la librería `pyzmq` en el `FastMatcher`.
- [x] Construir y parsear el payload binario a enviar: `[Symbol, Action(0/1), Lots, MaxSlippage_Points]`.

## Fase 4: Analíticas End-of-Day (EOD)
- [x] Programar `mt5_analytics.py` usando el binding oficial `MetaTrader5` de Python para auditar Slippage, Ping y PnL.

## Fase 5: Lógica Avanzada de Triggers y Exits Dinámicos (Zero-Blocking)
- [x] **Módulo de Entrada (`entry_logic.py`)**: Implementado `evaluate_surprise_edge` (Sorpresa Absoluta) y `spread_guard` (Max 40% fricción).
- [x] **Gestor de Exits (`exit_logic.py`)**: Implementado `Time_Stop` (45s), `Velocity_Exhaustion` ($\Delta P / \Delta t$) y `Shadow_Trailing`.
- [x] **Diseño de Integración Asíncrona (Arquitectura)**: *¿Cómo acoplar esto al Bucle ZMQ/WebSocket sin Blocking Latency?*
  - **Single-Responsibility Threads:** El bucle de WebSockets que espera la noticia correrá en el Hilo 1 (aislado y pined a un Core de CPU). 
  - **Salida Desacoplada:** El Evaluador de Salida (`DynamicExitManager`) que consume histórico de Ticks se alojará en el Hilo 2. 
  - **Lock-Free IPC:** Cuando el Hilo 1 dispara la orden (ZMQ PUSH), levanta un *std::atomic* booleano o envía el *Ticket ID* por un `SPSC Queue` (Single Producer Single Consumer) hacia el Hilo 2. Esto garantiza que el hilo de noticias **nunca duerme ni se bloquea** esperando precios bid/ask, manteniendo la latencia de ingestión en $O(1)$ nanomilisegundos.
