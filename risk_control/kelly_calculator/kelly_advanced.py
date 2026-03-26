import math

class KellyFractionalRisk:
    """
    Cálculo de Criterio de Kelly Fraccional (Fractional Kelly) Ajustado por Volatilidad.
    Utilizado en HFT para dimensionar posiciones de forma agresiva pero matemáticamente segura.
    """
    def __init__(self, initial_capital: float = 100000.0, kelly_fraction: float = 0.5, max_leverage: float = 2.0):
        self.capital = initial_capital
        # Usualmente los fondos Quant operan "Half-Kelly" (0.5) o "Quarter-Kelly" (0.25) 
        # para reducir la varianza y el Maximum Drawdown a costa de crecimiento sub-óptimo teórico.
        self.fraction = kelly_fraction 
        self.max_leverage = max_leverage
        
    def calculate_position(self, 
                          win_probability: float, 
                          win_loss_ratio: float, 
                          current_vix: float = 15.0, 
                          atr_pct: float = 0.01) -> float:
        """
        Calcula el capital a arriesgar (Notional Size).
        
        Args:
            win_probability: Confianza del modelo NLP (0 a 1).
            win_loss_ratio: Relación Ganancia/Pérdida promedio del backtest.
            current_vix: Nivel de volatilidad del mercado (VIX). Normal = 15-20. >30 = Pánico.
            atr_pct: Average True Range (Volatilidad reciente del par, ej: 1% diario).
            
        Returns:
            Tamaño exacto de la posición.
        """
        if win_probability <= 0 or win_loss_ratio <= 0:
            return 0.0
            
        # Fórmula de Kelly estándar: f* = W - ((1 - W) / R)
        kelly_percentage = win_probability - ((1.0 - win_probability) / win_loss_ratio)
        
        # Filtro 1: Si Kelly dicta <= 0, la ventaja matemática dicta NO OPERAR.
        if kelly_percentage <= 0.0:
            return 0.0
            
        # Filtro 2: Fractional Kelly (Penalizamos agresividad estática)
        fractional_kelly = kelly_percentage * self.fraction
        
        # Filtro 3: Ajuste Dinámico por Volatilidad (Risk Parity / Volatility Targeting)
        # A mayor VIX o ATR, REDUCIMOS el tamaño (Inversamente proporcional)
        # Normalizamos VIX base 15.0 (Si VIX es 30, reducimos la posición a la mitad).
        volatility_penalty = 15.0 / max(current_vix, 15.0) 
        
        # Además penalizamos por la volatilidad microestructural (ATR)
        # Si un activo se mueve 5% en un minuto en vez de 0.5%, arriesgamos menos nominal.
        atr_penalty = 0.01 / max(atr_pct, 0.001)
        
        final_percentage = fractional_kelly * volatility_penalty * (math.sqrt(atr_penalty))
        
        # Limitamos la exposición al Max Apalancamiento permitido por mandato del fondo
        final_percentage = min(final_percentage, self.max_leverage)
        
        return round(self.capital * final_percentage, 2)

    def update_capital(self, pnl: float):
        self.capital += pnl
        
if __name__ == "__main__":
    risk = KellyFractionalRisk(initial_capital=100_000, kelly_fraction=0.5) # Half-Kelly
    
    # Escenario Normal
    pos_normal = risk.calculate_position(win_probability=0.55, win_loss_ratio=1.5, current_vix=15.0)
    print(f"Posición Mercado Normal: ${pos_normal:,.2f}")
    
    # Escenario de Pánico (VIX = 40)
    pos_panic = risk.calculate_position(win_probability=0.55, win_loss_ratio=1.5, current_vix=40.0)
    print(f"Posición Mercado con Pánico (VIX 40): ${pos_panic:,.2f}")
