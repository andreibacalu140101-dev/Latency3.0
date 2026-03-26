import pandas as pd
import numpy as np

class QuantitativeMetrics:
    """
    Calculadora Vectorizada de Métricas de Riesgo para HFT.
    Métricas de clase mundial (Sharpe y Drawdown) requeridas por Portfolio Managers.
    """
    
    @staticmethod
    def calculate_sharpe_ratio(returns_series: pd.Series, risk_free_rate: float = 0.05) -> float:
        """
        Sharpe Ratio = (R_portfolio - R_risk_free) / StdDev_portfolio
        Siendo anualizado: Multiplicar por sqrt(252 trading days)
        """
        if len(returns_series) < 2:
            return 0.0
            
        # Retornos promedios por "evento" en este caso. PnL Pct 
        # (Depende de la resolución si es diario, asumimos la serie diaria/evento)
        mean_return = returns_series.mean()
        std_dev = returns_series.std()
        
        if std_dev == 0.0:
            return 0.0
            
        # Factor hipotético anualizador para trades de noticia
        # Asumiendo ~500 noticias operables de media criticidad por año
        sharpe = (mean_return - (risk_free_rate/500)) / std_dev
        return round(float(sharpe * np.sqrt(500)), 4)
        
    @staticmethod
    def calculate_max_drawdown(cumulative_returns_series: pd.Series) -> float:
        """
        Mide la caída máxima desde un pico histórico al fondo.
        Es la variable #1 que los Risk Managers auditan ("¿Cuánto puedo perder en la peor racha?").
        """
        # Calcular el máximo histórico hasta el punto 't'
        rolling_max = cumulative_returns_series.cummax()
        
        # Calcular el drawdown como caída porcentual desde el máximo
        drawdown = (cumulative_returns_series - rolling_max) / rolling_max
        
        # Obtener la peor caída (el mínimo, asumiendo caídas negativas)
        max_drawdown = drawdown.min()
        return round(float(max_drawdown), 4)

if __name__ == "__main__":
    # Test C-Level Performance Vectorizada
    np.random.seed(42)
    # Simulamos el track record de un año del bot con ganancias estocásticas (+)
    fake_returns = pd.Series(np.random.normal(0.005, 0.02, 500)) 
    
    # Capital evolutivo
    capital = 100000.0 * (1.0 + fake_returns).cumprod()
    
    sharpe = QuantitativeMetrics.calculate_sharpe_ratio(fake_returns)
    dd = QuantitativeMetrics.calculate_max_drawdown(capital)
    
    print("=== MÉTRICAS DEL FONDO ===")
    print(f"💰 Capital Final: ${capital.iloc[-1]:,.2f}")
    print(f"📈 Sharpe Ratio (Anualizado): {sharpe}")
    print(f"📉 Maximum Drawdown: {dd*100:.2f}%")
