import math
from collections import deque
from typing import Optional, Tuple



def calculate_returns(current_price: float, prev_price: float) -> Tuple[float, float]:
    """Calcule returns simple et logarithmique. Fonction pure."""
    if prev_price == 0:
        return 0.0, 0.0
    
    simple_return = (current_price - prev_price) / prev_price
    
    if prev_price > 0 and current_price > 0:
        log_return = math.log(current_price / prev_price)
    else:
        log_return = 0.0
    
    return simple_return, log_return


class StreamingReturns:
    """Returns avec valeurs de référence + valeur courante"""
    
    def __init__(self):
        self.reference_price = None  # Dernier prix de référence
        self.current_price = None    # Prix courant
        self.simple_return = 0.0
        self.log_return = 0.0
    
    def add_reference(self, price: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        if self.current_price is not None:
            self.reference_price = self.current_price
        self.current_price = price
        self._calculate()
    
    def update_current(self, price: float) -> Optional[Tuple[float, float]]:
        """Met à jour avec la valeur courante (période en cours)"""
        self.current_price = price
        return self._calculate()
    
    def _calculate(self) -> Optional[Tuple[float, float]]:
        """Calcule returns entre référence et courant"""
        if self.reference_price is None or self.current_price is None:
            return None
        
        self.simple_return, self.log_return = calculate_returns(
            self.current_price, self.reference_price
        )
        
        return self.simple_return, self.log_return
    
    def get(self) -> Tuple[float, float]:
        return self.simple_return, self.log_return
    
    def reset(self):
        self.reference_price = None
        self.current_price = None
        self.simple_return = 0.0
        self.log_return = 0.0
        



class StreamingRSI:
    """RSI avec valeurs de référence + valeur courante"""
    
    def __init__(self, period: int = 14):
        self.period = period
        self.prev_close = None
        
        # Stockage des gains/pertes de référence
        self.reference_gains = deque(maxlen=period-1)
        self.reference_losses = deque(maxlen=period-1)
        
        # Gain/perte courants
        self.current_gain = 0.0
        self.current_loss = 0.0
        
        # Moyennes de Wilder pour référence
        self.reference_avg_gain = None
        self.reference_avg_loss = None
        
        self.value = None
    
    def add_reference(self, close: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        if self.prev_close is not None:
            change = close - self.prev_close
            gain = max(change, 0.0)
            loss = max(-change, 0.0)
            
            if self.current_gain is not None and self.current_loss is not None:
                # L'ancien gain/perte courant devient référence
                self.reference_gains.append(self.current_gain)
                self.reference_losses.append(self.current_loss)
            
            self.current_gain = gain
            self.current_loss = loss
            self._calculate_reference_averages()
        
        self.prev_close = close
        self._calculate_current()
    
    def update_current(self, close: float) -> Optional[float]:
        """Met à jour avec la valeur courante (période en cours)"""
        if self.prev_close is not None:
            change = close - self.prev_close
            self.current_gain = max(change, 0.0)
            self.current_loss = max(-change, 0.0)
            return self._calculate_current()
        return None
    
    def _calculate_reference_averages(self):
        """Calcule les moyennes de Wilder pour les références"""
        if len(self.reference_gains) > 0:
            if self.reference_avg_gain is None:
                # Première fois - moyenne simple
                self.reference_avg_gain = sum(self.reference_gains) / len(self.reference_gains)
                self.reference_avg_loss = sum(self.reference_losses) / len(self.reference_losses)
            else:
                # Méthode de Wilder (EMA-like)
                self.reference_avg_gain = ((self.reference_avg_gain * (self.period - 1)) + self.current_gain) / self.period
                self.reference_avg_loss = ((self.reference_avg_loss * (self.period - 1)) + self.current_loss) / self.period
    
    def _calculate_current(self) -> Optional[float]:
        """Calcule RSI en incluant gain/perte courants"""
        if self.current_gain is None or self.current_loss is None:
            return None
        
        all_gains = list(self.reference_gains) + [self.current_gain]
        all_losses = list(self.reference_losses) + [self.current_loss]
        
        if len(all_gains) < self.period:
            return None
        
        # Calcul RSI
        if self.reference_avg_gain is None:
            # Première fois - moyenne simple
            avg_gain = sum(all_gains[-self.period:]) / self.period
            avg_loss = sum(all_losses[-self.period:]) / self.period
        else:
            # Méthode de Wilder avec valeurs courantes
            avg_gain = ((self.reference_avg_gain * (self.period - 1)) + self.current_gain) / self.period
            avg_loss = ((self.reference_avg_loss * (self.period - 1)) + self.current_loss) / self.period
        
        if avg_loss == 0:
            self.value = 100.0
        else:
            rs = avg_gain / avg_loss
            self.value = 100.0 - (100.0 / (1.0 + rs))
        
        return self.value
    
    def get(self) -> Optional[float]:
        return self.value
    
    def reset(self):
        self.prev_close = None
        self.reference_gains.clear()
        self.reference_losses.clear()
        self.current_gain = 0.0
        self.current_loss = 0.0
        self.reference_avg_gain = None
        self.reference_avg_loss = None
        self.value = None