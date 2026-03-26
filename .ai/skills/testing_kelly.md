# Guía de Testing: Motor Matemático (Prediction Markets)

Para validar el cerebro matemático asegúrate de abarcar:
1.  **Validación LMSR**: El coste calculado debe ser monótonamente creciente.
2.  **Límites de Probabilidad EV**: Ceros ($p=0$) y Unos ($p=1$) no deben lanzar excepciones (`ZeroDivisionError`).
3.  **Cota de Liquidez**: Parámetro de mercado delgado ($b \rightarrow 0$) vs. profundo ($b \rightarrow \infty$).
