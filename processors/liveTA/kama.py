# ============================================================================
# LIVE_KAMA.PY - KAMA AVEC SÉPARATION RÉFÉRENCE/COURANT
# ============================================================================

from typing import Optional
from collections import deque


def calculate_efficiency_ratio(prices: list) -> float:
    """Calcule Efficiency Ratio de Kaufman. Fonction pure."""
    if len(prices) < 2:
        return 0.0
    
    change = abs(prices[-1] - prices[0])
    volatility = sum(abs(prices[i] - prices[i-1]) for i in range(1, len(prices)))
    
    if volatility != 0:
        return change / volatility
    return 0.0


def calculate_kama_step(current_price: float, prev_kama: Optional[float], 
                       efficiency_ratio: float, fast_period: int = 2, 
                       slow_period: int = 30) -> float:
    """Calcule un pas de KAMA selon Kaufman. Fonction pure."""
    if prev_kama is None:
        return current_price
    
    fast_sc = 2.0 / (fast_period + 1.0)
    slow_sc = 2.0 / (slow_period + 1.0)
    sc = (efficiency_ratio * (fast_sc - slow_sc) + slow_sc) ** 2
    
    return prev_kama + sc * (current_price - prev_kama)


class StreamingKAMA:
    """KAMA avec valeurs de référence + valeur courante"""
    
    def __init__(self, period: int = 30, fast_period: int = 2, slow_period: int = 30):
        self.period = period
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.reference_prices = deque(maxlen=period)  # Prix de référence
        self.current_price = None  # Prix courant
        self.reference_kama = None  # KAMA des références
        self.value = None  # KAMA incluant courant
    
    def add_reference(self, price: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        if self.current_price is not None:
            # L'ancien prix courant devient référence
            self.reference_prices.append(self.current_price)
            
            # Recalcule KAMA de référence
            if len(self.reference_prices) >= self.period:
                all_ref_prices = list(self.reference_prices)
                er = calculate_efficiency_ratio(all_ref_prices[-self.period:])
                self.reference_kama = calculate_kama_step(
                    self.current_price, self.reference_kama, er, 
                    self.fast_period, self.slow_period
                )
        
        self.current_price = price
        self._calculate_current()
    
    def update_current(self, price: float) -> Optional[float]:
        """Met à jour avec la valeur courante (période en cours)"""
        self.current_price = price
        return self._calculate_current()
    
    def _calculate_current(self) -> Optional[float]:
        """Calcule KAMA en incluant la valeur courante"""
        if self.current_price is None:
            return None
        
        # Combine références + courant
        all_prices = list(self.reference_prices) + [self.current_price]
        
        if len(all_prices) < self.period:
            return None
        
        # Utilise les derniers 'period' prix
        recent_prices = all_prices[-self.period:]
        er = calculate_efficiency_ratio(recent_prices)
        
        self.value = calculate_kama_step(
            self.current_price, self.reference_kama, er,
            self.fast_period, self.slow_period
        )
        
        return self.value
    
    def get(self) -> Optional[float]:
        return self.value
    
    def reset(self):
        self.reference_prices.clear()
        self.current_price = None
        self.reference_kama = None
        self.value = None