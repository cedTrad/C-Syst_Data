from typing import Optional, Tuple
from collections import deque

from .volatility import StreamingATR


class StreamingSMA:
    
    def __init__(self, period: int):
        self.period = period
        self.reference_values = deque(maxlen=period-1)  # Valeurs fermées
        self.current_value = None  # Valeur en cours
        self.value = None
    
    def add_reference(self, price: float) -> None:

        if self.current_value is not None:
            self.reference_values.append(self.current_value)
        self.current_value = price
        self._calculate()
    
    def update_current(self, price: float) -> Optional[float]:
        self.current_value = price
        return self._calculate()
    
    def _calculate(self) -> Optional[float]:
        if self.current_value is None:
            return None
        
        all_values = list(self.reference_values) + [self.current_value]
        
        if len(all_values) >= self.period:
            self.value = sum(all_values[-self.period:]) / self.period
            return self.value
        return None
    
    def get(self) -> Optional[float]:
        return self.value
    
    def reset(self):
        self.reference_values.clear()
        self.current_value = None
        self.value = None


class StreamingEMA:
    
    def __init__(self, period: int):
        self.period = period
        self.multiplier = 2.0 / (period + 1)
        self.reference_ema = None  # EMA des valeurs de référence
        self.value = None  # EMA incluant valeur courante
    
    def add_reference(self, price: float) -> None:
        if self.reference_ema is None:
            self.reference_ema = price
        else:
            self.reference_ema = (price * self.multiplier) + (self.reference_ema * (1 - self.multiplier))
        self._calculate_current(price)
    
    def update_current(self, price: float) -> Optional[float]:
        return self._calculate_current(price)
    
    def _calculate_current(self, current_price: float) -> Optional[float]:
        if self.reference_ema is None:
            self.value = current_price
        else:
            self.value = (current_price * self.multiplier) + (self.reference_ema * (1 - self.multiplier))
        return self.value
    
    def get(self) -> Optional[float]:
        return self.value
    
    def reset(self):
        self.reference_ema = None
        self.value = None


class StreamingMACD:
    
    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        self.ema_fast = StreamingEMA(fast)
        self.ema_slow = StreamingEMA(slow)
        self.signal_ema = StreamingEMA(signal)
        self.macd_line = 0.0
        self.signal_line = 0.0
        self.histogram = 0.0
    
    def add_reference(self, price: float) -> None:
        self.ema_fast.add_reference(price)
        self.ema_slow.add_reference(price)
        
        # Calcul MACD line
        fast_val = self.ema_fast.get()
        slow_val = self.ema_slow.get()
        
        if fast_val is not None and slow_val is not None:
            macd_line = fast_val - slow_val
            self.signal_ema.add_reference(macd_line)
            self._update_values(macd_line)
    
    def update_current(self, price: float) -> Optional[Tuple[float, float, float]]:
        fast_val = self.ema_fast.update_current(price)
        slow_val = self.ema_slow.update_current(price)
        
        if fast_val is None or slow_val is None:
            return None
        
        macd_line = fast_val - slow_val
        signal_val = self.signal_ema.update_current(macd_line)
        
        if signal_val is not None:
            self._update_values(macd_line)
            return self.macd_line, self.signal_line, self.histogram
        return None
    
    def _update_values(self, macd_line: float):
        self.macd_line = macd_line
        self.signal_line = self.signal_ema.get()
        if self.signal_line is not None:
            self.histogram = self.macd_line - self.signal_line
    
    def get(self) -> Optional[Tuple[float, float, float]]:
        if self.signal_line is not None:
            return self.macd_line, self.signal_line, self.histogram
        return None
    
    def reset(self):
        self.ema_fast.reset()
        self.ema_slow.reset()
        self.signal_ema.reset()
        








def calculate_macd_v(ema_fast: float, ema_slow: float, atr: float) -> float:
    if atr == 0:
        return 0.0
    return ((ema_fast - ema_slow) / atr) * 100


def calculate_ppo(ema_fast: float, ema_slow: float) -> float:
    if ema_slow == 0:
        return 0.0
    return ((ema_fast - ema_slow) / ema_slow) * 100


class StreamingMACDV:
    
    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9, atr_period: int = 26):
        self.ema_fast = StreamingEMA(fast)
        self.ema_slow = StreamingEMA(slow)
        self.signal_ema = StreamingEMA(signal)
        self.atr = StreamingATR(atr_period)
        self.macd_line = 0.0
        self.signal_line = 0.0
        self.histogram = 0.0
    
    def add_reference(self, high: float, low: float, close: float) -> None:
        self.ema_fast.add_reference(close)
        self.ema_slow.add_reference(close)
        self.atr.add_reference(high, low, close)
        
        # Calcul MACD-V line
        fast_val = self.ema_fast.get()
        slow_val = self.ema_slow.get()
        atr_val = self.atr.get()
        
        if fast_val is not None and slow_val is not None and atr_val is not None:
            macd_line = calculate_macd_v(fast_val, slow_val, atr_val)
            self.signal_ema.add_reference(macd_line)
            self._update_values(macd_line)
    
    def update_current(self, high: float, low: float, close: float) -> Optional[Tuple[float, float, float]]:
        fast_val = self.ema_fast.update_current(close)
        slow_val = self.ema_slow.update_current(close)
        atr_val = self.atr.update_current(high, low, close)
        
        if fast_val is None or slow_val is None or atr_val is None:
            return None
        
        macd_line = calculate_macd_v(fast_val, slow_val, atr_val)
        signal_val = self.signal_ema.update_current(macd_line)
        
        if signal_val is not None:
            self._update_values(macd_line)
            return self.macd_line, self.signal_line, self.histogram
        return None
    
    def _update_values(self, macd_line: float):
        self.macd_line = macd_line
        self.signal_line = self.signal_ema.get()
        if self.signal_line is not None:
            self.histogram = self.macd_line - self.signal_line
    
    def get(self) -> Optional[Tuple[float, float, float]]:
        if self.signal_line is not None:
            return self.macd_line, self.signal_line, self.histogram
        return None
    
    def reset(self):
        self.ema_fast.reset()
        self.ema_slow.reset()
        self.signal_ema.reset()
        self.atr.reset()


class StreamingPPO:
    
    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        self.ema_fast = StreamingEMA(fast)
        self.ema_slow = StreamingEMA(slow)
        self.signal_ema = StreamingEMA(signal)
        self.macd_line = 0.0
        self.signal_line = 0.0
        self.histogram = 0.0
    
    def add_reference(self, price: float) -> None:
        self.ema_fast.add_reference(price)
        self.ema_slow.add_reference(price)
        
        # Calcul PPO line
        fast_val = self.ema_fast.get()
        slow_val = self.ema_slow.get()
        
        if fast_val is not None and slow_val is not None:
            macd_line = calculate_ppo(fast_val, slow_val)
            self.signal_ema.add_reference(macd_line)
            self._update_values(macd_line)
    
    def update_current(self, price: float) -> Optional[Tuple[float, float, float]]:
        fast_val = self.ema_fast.update_current(price)
        slow_val = self.ema_slow.update_current(price)
        
        if fast_val is None or slow_val is None:
            return None
        
        macd_line = calculate_ppo(fast_val, slow_val)
        signal_val = self.signal_ema.update_current(macd_line)
        
        if signal_val is not None:
            self._update_values(macd_line)
            return self.macd_line, self.signal_line, self.histogram
        return None
    
    def _update_values(self, macd_line: float):
        self.macd_line = macd_line
        self.signal_line = self.signal_ema.get()
        if self.signal_line is not None:
            self.histogram = self.macd_line - self.signal_line
    
    def get(self) -> Optional[Tuple[float, float, float]]:
        if self.signal_line is not None:
            return self.macd_line, self.signal_line, self.histogram
        return None
    
    def reset(self):
        self.ema_fast.reset()
        self.ema_slow.reset()
        self.signal_ema.reset()