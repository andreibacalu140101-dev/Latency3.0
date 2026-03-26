# Registro de Correcciones y "Lessons Learned"

## 1. Corrección Algebraica en el Criterio de Valor Esperado (EV)

**Fallo Detectado (Arquitectura Inicial):**
La función matemática propuesta en la especificación inicial del sistema dictaba la siguiente fórmula para el Valor Esperado (EV) de un mercado binario:
`EV = beta * (1 - p) - (1 - beta) * p - beta - p`

**Análisis de Impacto (Staff Engineer):**
Si expandimos la ecuación dada algebraicamente:
= `beta - beta*p - p + beta*p - beta - p`
= `-2p`

Este resultado está desvinculado de `beta` (nuestro *edge* de predicción). Un EV matemático que siempre resulta en un número estrictamente negativo (puesto que el precio `p > 0`) habría provocado que nuestra condición de trading `IF EV > 0 THEN TRADE` fuera **siempre falsa**, paralizando al 100% las ejecuciones del bot sin arrojar un error sintáctico (Silent Failure / Parálisis Operativa Categórica).

**Corrección (Implementada en `kelly.py`):**
En un Prediction Market que opera contratos binarios [0, 1] y desembolso unitario de `p`, el pago es `(1-p)` en caso afirmativo y `-p` en caso negativo.
La ecuación corregida y operante es:
`EV = beta * (1 - p) + (1 - beta) * (-p)`
Que se simplifica elegantemente a:
`EV = beta - p`

**Regla Cero para la Auto-Mejora a Futuro:**
*Nunca traducir *papers* matemáticos o directrices ejecutivas al código sin realizar una mínima expansión algebraica o comprobación analítica de la derivada. Los fallos matemáticos no lanzan Excepciones en Python, y en Producción drenan el fondo completo.*

## 2. Abuso Numérico en LMSR / Desbordamiento Exponencial

**Fallo Teórico Prevenido:**
La regla LMSR original obliga a elevar las iteraciones como $e^{q_i / b}$. Una cantidad de acciones $q_i$ excesivamente grande para un mercado denso habría colapsado la FPU (Floating Point Unit) provocando un `OverflowError: math range error`.

**Corrección (Implementada en `kelly.py`):**
Se inyectó el **Log-Sum-Exp Trick**: aislar la constante máxima exponencial $m$ fuera del logaritmo para evitar que cualquier potencia individual explote hacia `Infinity` en bits.
