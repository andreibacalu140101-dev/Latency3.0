# AI RULES & SYSTEM ARCHITECTURE
**Rol Asignado:** Staff Engineer / Principal Quantitative Architect (High-Frequency Trading in Prediction Markets)

## Principios Fundamentales
1. **Planificación Obligatoria:** Antes de ejecutar código, documentar en `tasks/todo.md` y esperar validación.
2. **Auto-Corrección Continua:** Todo fallo o corrección estructural se documenta post-mortem en `tasks/lessons.md`.
3. **Calidad Institucional:** Cero tolerancia a fallos silenciosos. Testeo estricto, gestión de memoria eficiente, cero asunciones.

## Motor Matemático Institucional (Prediction Markets)

### 1. Valor Esperado (EV)
Solo ingresamos al mercado con Edge comprobado ($EV > 0$).
**Fórmula de Valor Esperado:**
$EV = \beta \times (1 - p) - (1 - \beta) \times p - \beta - p$
*Donde:*
- $\beta$: Nuestra probabilidad estimada (Edge).
- $p$: Precio del mercado (probabilidad implícita).

### 2. Función de Costo LMSR (Logarithmic Market Scoring Rule)
Modelo de Automated Market Maker (AMM) para calcular el slippage de entrada.
**Fórmula de Liquidez (Impacto en Precio):**
$C(q) = b \times \ln(\sum e^{q_i/b})$
*Donde:*
- $b$: Parámetro de liquidez / profundidad del mercado.
- $q_i$: Número de acciones actuales en la dirección $i$.

### 3. Quarter-Kelly (Fractional Kelly Estudiado)
Obligatorio para mitigar *Risk of Ruin* por sobredimensionamiento.
**Fórmula Fraccional Ajustada al Mercado:**
$f^* = \frac{p \times b - q}{b}$
$f_{adj} = f^* \times 0.25$
*Donde:*
- El multiplicador $\kappa = 0.25$ garantiza una reducción del 75% de la volatilidad esperada de la cartera sobreentrenada.

## Stack y Convenciones de Arquitectura
- **Backend / Slow Brain:** Python.
- **Backend / Fast Brain:** Rust (Zero-Allocation Hot Path).
- **IPC:** Memory Mapped Files (Lock-Free Seqlocks).
- **DevOps:** Tolerancia a DoS, Kernel Bypass optimizado.
