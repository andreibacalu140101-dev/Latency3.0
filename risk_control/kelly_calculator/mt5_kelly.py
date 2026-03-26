import math

class MT5RiskManager:
    """
    Motor de Riesgo Institucional adaptado a la estructura tradicional de Libro de Órdenes (Forex/Índices).
    Sustituye el LMSR por Costo de Spread y transiciona la fracción a Lotes (Micro-Lots).
    """

    def __init__(self, kelly_fraction: float = 0.25):
        self.kappa = kelly_fraction  # Quarter-Kelly estricto

    def filter_by_spread(self, expected_value_pips: float, current_spread_pips: float) -> bool:
        """
        Bloquea trades de HFT donde el costo de entrada (Spread + Commission) liquida todo el EV.
        
        Args:
            expected_value_pips: Pips que nuestro motor estadístico espera capturar en esta noticia.
            current_spread_pips: Slippage frontal real medido en este instante (Ask - Bid).
            
        Returns:
            True si el edge es mayor al costo real. False si el spread arruina el EV.
        """
        # Exigimos al menos un ratio 1.5 a 1 entre ganancia esperada bruta frente al spread 
        # para compensar el slippage oculto y comisiones por lote.
        minimum_acceptable_edge = current_spread_pips * 1.5 
        return expected_value_pips >= minimum_acceptable_edge

    def calculate_lots(self, 
                       win_prob_beta: float, 
                       win_loss_ratio: float, 
                       free_margin: float, 
                       margin_per_lot: float) -> float:
        """
        Convierte la pureza matemática del Kelly Fraccional en un tamaño de bloque 
        ejecutable por el Exchange (Lotes, Minilotes o Microlotes).
        
        Args:
            win_prob_beta: Nuestro Edge (probabilidad de que la noticia de el resultado esperado).
            win_loss_ratio: Ratio Riesgo/Beneficio empírico de la estrategia (ej 1.0).
            free_margin: Capital disponible en bruto de la cuenta en USD.
            margin_per_lot: Margen requerido bloqueado por el Broker para abrir 1 lote (ej 1000 USD).
            
        Returns:
            Lotes redondeados a 2 decimales para MT5. Retorna 0.0 si el riesgo es nulo o negativo.
        """
        if win_loss_ratio <= 0.0 or margin_per_lot <= 0.0:
            return 0.0

        # Fórmula de Kelly estándar (Probabilidades puras)
        # f* = p - (q / b) --> win_prob - ((1 - win_prob) / ratio)
        loss_prob = 1.0 - win_prob_beta
        f_star = win_prob_beta - (loss_prob / win_loss_ratio)

        # Quarter-Kelly Adjustment
        f_adj = f_star * self.kappa

        # Tope de piso
        if f_adj <= 0.0:
            return 0.0

        # Cálculo de Exposición Monetaria (Kelly % * Capital)
        capital_to_risk = free_margin * f_adj
        
        # Conversión a Lotes dependiente de Apalancamiento / Requisitos Específicos
        raw_lots = capital_to_risk / margin_per_lot
        
        # Brokers MT5 operan divisibles hasta Microlotes (0.01)
        rounded_lots = math.floor(raw_lots * 100.0) / 100.0
        
        return max(0.01, rounded_lots) if rounded_lots >= 0.01 else 0.0

    def calculate_ftmo_lots(self, 
                            win_prob_beta: float, 
                            win_loss_ratio: float, 
                            account_balance: float, 
                            daily_loss_accumulated: float,
                            margin_per_lot: float,
                            max_daily_loss_pct: float = 0.05) -> float:
        """
        Kelly fraccional adaptado a Prop Firms (Ej. FTMO).
        El capital base de riesgo ya no es el balance de $100k, sino el límite de pérdida
        diaria estricto (Max Daily Loss).
        """
        if win_loss_ratio <= 0.0 or margin_per_lot <= 0.0:
            return 0.0

        loss_prob = 1.0 - win_prob_beta
        f_star = win_prob_beta - (loss_prob / win_loss_ratio)
        f_adj = f_star * self.kappa # Quarter-Kelly

        if f_adj <= 0.0:
            return 0.0

        # Límite Máximo de Pérdida Diaria (FTMO Cap)
        max_daily_loss_usd = account_balance * max_daily_loss_pct
        
        # Capital Real de Riesgo (Lo que nos queda para quemar hoy)
        real_risk_capital = max(0.0, max_daily_loss_usd - daily_loss_accumulated)
        
        if real_risk_capital <= 0.0:
            return 0.0 # Regla rota, no operar

        # El Kelly dictamina qué fracción de nuestro 'Cojín Diario' arriesgamos
        capital_to_risk = real_risk_capital * f_adj
        
        raw_lots = capital_to_risk / margin_per_lot
        rounded_lots = math.floor(raw_lots * 100.0) / 100.0
        
        return max(0.01, rounded_lots) if rounded_lots >= 0.01 else 0.0

# Example Usage
if __name__ == "__main__":
    mt5_risk = MT5RiskManager()
    
    # Supongamos un NFP (Non-Farm Payroll) con volatilidad. Esperamos sacar 10 pips.
    # El broker en ese momento ensancha el spread a 8 pips. 
    trade_valid = mt5_risk.filter_by_spread(expected_value_pips=10.0, current_spread_pips=8.0)
    print(f"¿Aprobar Trade con EV=10 y Spread=8?: {trade_valid} (Requiere EV >= 1.5*Spread => 12 pips)")
    
    # El spread baja a 2 pips
    trade_valid = mt5_risk.filter_by_spread(expected_value_pips=10.0, current_spread_pips=2.0)
    print(f"¿Aprobar Trade con EV=10 y Spread=2?: {trade_valid}")
    
    # 100k Account, 1:100 Leverage, 1 Lot EURUSD requires ~1000 Margin. Quarter Kelly applied.
    lots = mt5_risk.calculate_lots(win_prob_beta=0.60, win_loss_ratio=1.0, free_margin=100000.0, margin_per_lot=1000.0)
    print(f"Orden Enviada (Lotes Calculados): {lots:.2f} Lots")
