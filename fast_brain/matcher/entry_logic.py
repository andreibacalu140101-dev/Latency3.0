class TradeEvaluator:
    """
    Evaluador de Entrada HFT (L1 Logic).
    Resuelve la viabilidad matemática de una operación en nanosegundos
    antes de alcanzar la capa de red del Order Router.
    """
    
    @staticmethod
    def evaluate_surprise_edge(news_data: dict) -> bool:
        """
        Determina si el dato macroeconómico difiere lo suficiente del estimado
        del mercado (Forecast) para generar volatilidad explotable.
        
        Args:
            news_data: Diccionario con 'actual', 'forecast' y 'threshold'.
                       Ej: {'actual': 0.6, 'forecast': 0.1, 'threshold': 0.3}
        """
        actual = news_data.get('actual', 0.0)
        forecast = news_data.get('forecast', 0.0)
        threshold = news_data.get('threshold', 0.0)
        
        return abs(actual - forecast) > threshold

    @staticmethod
    def spread_guard(expected_profit_pips: float, current_spread_pips: float) -> bool:
        """
        Protección Letal contra Spread Widening.
        Si el broker "abre" la horquilla justo en la noticia intentando capturar
        nuestro capital, abortamos.
        
        Regla: El spread actual NO debe devorar más del 40% de nuestro beneficio esperado.
        """
        # Umbral máximo de fricción permitida (Max Cost)
        friction_threshold = expected_profit_pips * 0.40
        
        if current_spread_pips > friction_threshold:
            return False # REJECT TRADE
            
        return True # APPROVED
