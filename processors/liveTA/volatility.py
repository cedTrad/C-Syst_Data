# ============================================================================
# LIVE_VOLATILITY.PY - VOLATILITY AVEC SÉPARATION RÉFÉRENCE/COURANT
# ============================================================================

from collections import deque
from typing import Optional, Tuple
import math


def calculate_true_range(high: float, low: float, prev_close: float) -> float:
    """Calcule True Range pour une barre. Fonction pure."""
    tr1 = high - low
    tr2 = abs(high - prev_close) 
    tr3 = abs(low - prev_close)
    return max(tr1, tr2, tr3)


class StreamingATR:
    """ATR avec valeurs de référence + valeur courante"""
    
    def __init__(self, period: int = 14):
        self.period = period
        self.reference_tr = deque(maxlen=period-1)  # TR de référence
        self.current_tr = None  # TR courant
        self.prev_close = None  # Close précédent pour TR
        self.reference_atr = None  # ATR des références
        self.value = None
    
    def add_reference(self, high: float, low: float, close: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        if self.prev_close is not None:
            tr = calculate_true_range(high, low, self.prev_close)
            
            if self.current_tr is not None:
                # L'ancien TR courant devient référence
                self.reference_tr.append(self.current_tr)
            
            self.current_tr = tr
            self._calculate_reference_atr()
        
        self.prev_close = close
        self._calculate_current()
    
    def update_current(self, high: float, low: float, close: float) -> Optional[float]:
        """Met à jour avec les valeurs courantes (période en cours)"""
        if self.prev_close is not None:
            self.current_tr = calculate_true_range(high, low, self.prev_close)
            return self._calculate_current()
        return None
    
    def _calculate_reference_atr(self):
        """Calcule ATR de référence (méthode de Wilder)"""
        if len(self.reference_tr) > 0:
            if self.reference_atr is None:
                self.reference_atr = sum(self.reference_tr) / len(self.reference_tr)
            else:
                # Méthode de Wilder pour ATR
                self.reference_atr = ((self.reference_atr * (self.period - 1)) + self.current_tr) / self.period
    
    def _calculate_current(self) -> Optional[float]:
        """Calcule ATR en incluant TR courant"""
        if self.current_tr is None:
            return None
        
        all_tr = list(self.reference_tr) + [self.current_tr]
        
        if len(all_tr) >= self.period:
            if self.reference_atr is None:
                # Première fois - moyenne simple
                self.value = sum(all_tr[-self.period:]) / self.period
            else:
                # Méthode de Wilder avec TR courant
                self.value = ((self.reference_atr * (self.period - 1)) + self.current_tr) / self.period
            
            return self.value
        return None
    
    def get(self) -> Optional[float]:
        return self.value
    
    def reset(self):
        self.reference_tr.clear()
        self.current_tr = None
        self.prev_close = None
        self.reference_atr = None
        self.value = None


class StreamingNATR:
    """NATR = (ATR / Close) * 100 - avec séparation référence/courant"""
    
    def __init__(self, period: int = 14):
        self.atr = StreamingATR(period)
        self.current_close = 0.0
    
    def add_reference(self, high: float, low: float, close: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        self.atr.add_reference(high, low, close)
        self.current_close = close
    
    def update_current(self, high: float, low: float, close: float) -> Optional[float]:
        """Met à jour avec les valeurs courantes (période en cours)"""
        atr_value = self.atr.update_current(high, low, close)
        self.current_close = close
        
        if atr_value is not None and close != 0:
            return (atr_value / close) * 100.0
        return None
    
    def get(self) -> Optional[float]:
        atr_value = self.atr.get()
        if atr_value is not None and self.current_close != 0:
            return (atr_value / self.current_close) * 100.0
        return None


def calculate_std_dev(prices: list, sma: float) -> float:
    """Calcule écart-type"""
    if not prices:
        return 0.0
    
    variance = sum((price - sma) ** 2 for price in prices) / len(prices)
    return math.sqrt(variance)


def calculate_bollinger_bands(sma: float, std_dev: float, 
                            multiplier: float = 2.0) -> Tuple[float, float, float]:
    """Calcule les bandes de Bollinger"""
    middle_band = sma
    upper_band = sma + (multiplier * std_dev)
    lower_band = sma - (multiplier * std_dev)
    
    return middle_band, upper_band, lower_band


class StreamingBollingerBands:
    """Bollinger Bands avec valeurs de référence + valeur courante"""
    
    def __init__(self, period: int = 20, std_dev: float = 2.0):
        self.period = period
        self.std_dev_multiplier = std_dev
        self.reference_prices = deque(maxlen=period-1)  # Prix de référence
        self.current_price = None  # Prix courant
        self.middle = None
        self.upper = None
        self.lower = None
    
    def add_reference(self, price: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        if self.current_price is not None:
            # L'ancien prix courant devient référence
            self.reference_prices.append(self.current_price)
        self.current_price = price
        self._calculate()
    
    def update_current(self, price: float) -> Optional[Tuple[float, float, float]]:
        """Met à jour avec la valeur courante (période en cours)"""
        self.current_price = price
        return self._calculate()
    
    def _calculate(self) -> Optional[Tuple[float, float, float]]:
        """Calcule Bollinger Bands avec références + courant"""
        if self.current_price is None:
            return None
        
        all_prices = list(self.reference_prices) + [self.current_price]
        
        if len(all_prices) < self.period:
            return None
        
        # Utilise les derniers 'period' prix
        recent_prices = all_prices[-self.period:]
        sma = sum(recent_prices) / self.period
        std_dev = calculate_std_dev(recent_prices, sma)
        
        self.middle, self.upper, self.lower = calculate_bollinger_bands(
            sma, std_dev, self.std_dev_multiplier
        )
        
        return self.middle, self.upper, self.lower
    
    def get(self) -> Optional[Tuple[float, float, float]]:
        if self.middle is not None:
            return self.middle, self.upper, self.lower
        return None
    
    def reset(self):
        self.reference_prices.clear()
        self.current_price = None
        self.middle = self.upper = self.lower = None
        
    
    
    





