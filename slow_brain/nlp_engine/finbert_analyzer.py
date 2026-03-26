from transformers import pipeline
from typing import Dict, List, Tuple
import torch

class FinBERTAnalyzer:
    """
    Analizador de Sentimiento Financiero avanzado utilizando FinBERT.
    Clasifica titulares de noticias en Bullish (Positivo), Bearish (Negativo) o Neutral.
    """
    def __init__(self, model_name: str = "ProsusAI/finbert"):
        print(f"🧠 Inicializando Motor NLP ({model_name})...")
        # Forzamos uso de GPU si está disponible para mayor velocidad
        self.device = 0 if torch.cuda.is_available() else -1
        
        # Pipeline especializado en Text Classification para finanzas
        self.nlp = pipeline("sentiment-analysis", model=model_name, device=self.device)
        print("✅ Motor FinBERT cargado y listo en memoria.")
        
    def analyze_headline(self, headline: str) -> Dict[str, float]:
        """
        Analiza un titular individual y devuelve una estructura estandarizada.
        
        Args:
            headline (str): Texto de la noticia financiera.
            
        Returns:
            Dict[str, float]: {'action': 'BUY'|'SELL'|'HOLD', 'confidence': float}
        """
        # Ejecutar inferencia
        result = self.nlp(headline)[0]
        label = result['label']
        score = float(result['score'])
        
        # Mapeo de FinBERT a acciones de Trading
        action_map = {
            'positive': 'BUY',   # Bullish
            'negative': 'SELL',  # Bearish
            'neutral': 'HOLD'    # Sin tendencia clara
        }
        
        return {
            'action': action_map.get(label.lower(), 'HOLD'),
            'confidence': score,
            'label_raw': label
        }
        
    def analyze_batch(self, headlines: List[str]) -> List[Dict[str, float]]:
        """
        Realiza inferencia en lote para máxima velocidad (ej. procesar histórico).
        
        Args:
            headlines (List[str]): Lista de titulares.
            
        Returns:
            List[Dict[str, float]]: Resultados secuenciales estandarizados.
        """
        results = self.nlp(headlines)
        
        action_map = {
            'positive': 'BUY',
            'negative': 'SELL',
            'neutral': 'HOLD'
        }
        
        output = []
        for r in results:
            label = r['label']
            score = float(r['score'])
            output.append({
                'action': action_map.get(label.lower(), 'HOLD'),
                'confidence': score,
                'label_raw': label
            })
            
        return output

if __name__ == "__main__":
    analyzer = FinBERTAnalyzer()
    
    test_headlines = [
        "Binance has successfully integrated the Bitcoin Lightning Network.",
        "SEC sues major crypto exchange over unregistered securities.",
        "Fed holds interest rates steady during latest FOMC meeting."
    ]
    
    for h in test_headlines:
        res = analyzer.analyze_headline(h)
        print(f"Noticia: {h}")
        print(f"-> Predicción: {res['action']} (Confianza: {res['confidence']:.2f})\n")
