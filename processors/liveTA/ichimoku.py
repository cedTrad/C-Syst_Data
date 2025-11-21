# ============================================================================
# ICHIMOKU.PY - ICHIMOKU AVEC SÉPARATION RÉFÉRENCE/COURANT
# ============================================================================

from collections import deque
from typing import Optional, Tuple


def calculate_midpoint(high_values: list, low_values: list) -> float:
    """Calcule le point médian (highest high + lowest low) / 2"""
    if not high_values or not low_values:
        return 0.0
    return (max(high_values) + min(low_values)) / 2.0


class StreamingIchimoku:
    """
    Ichimoku Kinko Hyo - Formules exactes:
    
    Tenkan-sen = (9-period high + 9-period low) / 2
    Kijun-sen = (26-period high + 26-period low) / 2
    Senkou Span A = (Tenkan-sen + Kijun-sen) / 2, shifted +26
    Senkou Span B = (52-period high + 52-period low) / 2, shifted +26
    Chikou Span = Close, shifted -26
    """
    
    def __init__(self, 
                 tenkan_period: int = 9,
                 kijun_period: int = 26, 
                 senkou_b_period: int = 52,
                 displacement: int = 26):
        self.tenkan_period = tenkan_period
        self.kijun_period = kijun_period
        self.senkou_b_period = senkou_b_period
        self.displacement = displacement
        
        # Buffers pour highs/lows de référence
        max_period = max(tenkan_period, kijun_period, senkou_b_period)
        self.reference_highs = deque(maxlen=max_period - 1)
        self.reference_lows = deque(maxlen=max_period - 1)
        
        # Valeurs courantes
        self.current_high = None
        self.current_low = None
        self.current_close = None
        
        # Buffers pour Senkou Spans (projection future +displacement)
        self.senkou_a_buffer = deque(maxlen=displacement)
        self.senkou_b_buffer = deque(maxlen=displacement)
        
        # Buffer pour Chikou (close history pour décalage -displacement)
        self.close_history = deque(maxlen=displacement)
        
        # Valeurs calculées (tuple)
        self.value = None
    
    def add_reference(self, high: float, low: float, close: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        if self.current_high is not None:
            self.reference_highs.append(self.current_high)
            self.reference_lows.append(self.current_low)
            self.close_history.append(self.current_close)  # ✅ Stocker close pour Chikou
        
        self.current_high = high
        self.current_low = low
        self.current_close = close
        
        self._calculate()
    
    def update_current(self, high: float, low: float, close: float) -> Optional[Tuple[float, float, float, float, float]]:
        """Met à jour avec les valeurs courantes (période en cours)"""
        self.current_high = high
        self.current_low = low
        self.current_close = close
        
        return self._calculate()
    
    def _calculate(self) -> Optional[Tuple[float, float, float, float, float]]:
        """Calcule: (tenkan, kijun, senkou_a, senkou_b, chikou)"""
        if self.current_high is None:
            return None
        
        all_highs = list(self.reference_highs) + [self.current_high]
        all_lows = list(self.reference_lows) + [self.current_low]
        
        # Tenkan-sen = (9-period high + 9-period low) / 2
        if len(all_highs) < self.tenkan_period:
            return None
        tenkan = calculate_midpoint(
            all_highs[-self.tenkan_period:],
            all_lows[-self.tenkan_period:]
        )
        
        # Kijun-sen = (26-period high + 26-period low) / 2
        if len(all_highs) < self.kijun_period:
            return None
        kijun = calculate_midpoint(
            all_highs[-self.kijun_period:],
            all_lows[-self.kijun_period:]
        )
        
        # Senkou Span A = (Tenkan + Kijun) / 2
        senkou_a_current = (tenkan + kijun) / 2.0
        
        # Senkou Span B = (52-period high + 52-period low) / 2
        if len(all_highs) >= self.senkou_b_period:
            senkou_b_current = calculate_midpoint(
                all_highs[-self.senkou_b_period:],
                all_lows[-self.senkou_b_period:]
            )
        else:
            senkou_b_current = senkou_a_current
        
        # Store pour projection +26
        self.senkou_a_buffer.append(senkou_a_current)
        self.senkou_b_buffer.append(senkou_b_current)
        
        # Récupère valeurs décalées
        if len(self.senkou_a_buffer) >= self.displacement:
            senkou_a = self.senkou_a_buffer[0]
            senkou_b = self.senkou_b_buffer[0]
        else:
            senkou_a = senkou_a_current
            senkou_b = senkou_b_current
        
        # Chikou Span = Close d'il y a 'displacement' périodes
        # À la date T, Chikou affiche le close de T-26
        if len(self.close_history) >= self.displacement:
            chikou = self.close_history[0]  # ✅ Close le plus ancien (T-26)
        else:
            chikou = self.current_close  # Pas encore assez d'historique
        
        self.value = (tenkan, kijun, senkou_a, senkou_b, chikou)
        
        return self.value
    
    def get(self) -> Optional[Tuple[float, float, float, float, float]]:
        return self.value
    
    def reset(self):
        self.reference_highs.clear()
        self.reference_lows.clear()
        self.current_high = None
        self.current_low = None
        self.current_close = None
        self.senkou_a_buffer.clear()
        self.senkou_b_buffer.clear()
        self.close_history.clear()  # ✅ Reset close history
        self.value = None