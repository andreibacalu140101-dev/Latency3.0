import time

class DynamicExitManager:
    """
    Gestor Combinado de Salidas HFT (Synthetic Exits in-memory).
    Mantiene 3 escudos activos: Tiempo, Agotamiento de Momentum y Trailing Mecánico.
    Ninguno expuesto al OrderBook del Broker para evadir cacería.
    """
    def __init__(self, entry_price: float, action_type: int, point: float):
        self.entry_time = time.time()
        self.entry_price = entry_price
        self.action_type = action_type # 0 = BUY, 1 = SELL
        self.point = point
        
        # Memoria del Trailing
        self.highest_profit_pips = 0.0
        self.trailing_locked = False
        
        # Memoria de Derivada (Tick Velocity)
        self.price_history = [] 

    def check_time_stop(self, max_hold_seconds: float = 45.0) -> bool:
        """
        Time-Stop: Si tras X segundos el Spike no ha madurado,
        liquidamos para des-exponer el Capital al riesgo sistemático del mercado.
        """
        return (time.time() - self.entry_time) > max_hold_seconds

    def check_velocity_exhaustion(self, current_price: float, current_time: float) -> bool:
        """
        Detector de Agotamiento de Aceleración (Delta P / Delta T).
        Monitorea si el frenesí HFT de la noticia post-10s ha concluido 
        para robar ganancia antes del Mean-Reversion.
        """
        self.price_history.append((current_time, current_price))
        
        # Ventana deslizante (Sliding Window de 50 Ticks)
        if len(self.price_history) > 50:
            self.price_history.pop(0)
            
        if len(self.price_history) == 50:
            t_old, p_old = self.price_history[0]
            t_new, p_new = self.price_history[-1]
            
            delta_t = t_new - t_old
            if delta_t <= 0: return False
            
            # Velocidad: (Pips recorridos) / (Segundos)
            velocity = abs(p_new - p_old) / self.point / 10.0 / delta_t
            
            # Umbral empírico: Si el precio se estanca moviéndose a < 0.2 pips/segundo
            if velocity < 0.2: 
                return True
                
        return False

    def check_shadow_trailing_stop(self, current_price: float, activation_pips: float = 3.0, distance_pips: float = 1.5) -> bool:
        """
        Breakeven Dinámico HFT.
        Se enciende solo cuando estamos 'activation_pips' en positivo. 
        Permite retroceso máximo de 'distance_pips' desde el pico máximo absoluto.
        """
        if self.action_type == 0: # BUY
            profit_pips = (current_price - self.entry_price) / self.point / 10.0
        else: # SELL
            profit_pips = (self.entry_price - current_price) / self.point / 10.0
            
        # Rastreador de Cresta
        if profit_pips > self.highest_profit_pips:
            self.highest_profit_pips = profit_pips
            
        # Locking mechanisms
        if self.highest_profit_pips >= activation_pips:
            self.trailing_locked = True
            
        if self.trailing_locked:
            drawdown_from_peak = self.highest_profit_pips - profit_pips
            if drawdown_from_peak >= distance_pips:
                return True # Trigger Cierre
                
        return False
