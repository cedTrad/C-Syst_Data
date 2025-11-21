from typing import Optional, Tuple
from collections import deque
import numpy as np


def calculate_volume_profile(prices: np.ndarray, volumes: np.ndarray, 
                            n_bins: int = 50) -> Optional[Tuple[float, float, float]]:
    
    if len(prices) < 2 or len(prices) != len(volumes):
        return None
    
    price_min, price_max = prices.min(), prices.max()
    
    # Si tous les prix sont identiques
    if price_min == price_max:
        return price_min, price_min, price_min
    
    # Création de l'histogram
    bins = np.linspace(price_min, price_max, n_bins + 1)
    profile, _ = np.histogram(prices, bins=bins, weights=volumes)
    bin_centers = (bins[:-1] + bins[1:]) / 2
    
    # POC (Point of Control) = bin avec le plus de volume
    poc_idx = np.argmax(profile)
    poc = bin_centers[poc_idx]
    
    # Value Area (70% du volume)
    sorted_idx = np.argsort(profile)[::-1]
    cumsum = 0
    target = profile.sum() * 0.70
    va_idx = []
    
    for idx in sorted_idx:
        va_idx.append(idx)
        cumsum += profile[idx]
        if cumsum >= target:
            break
    
    vah = bin_centers[max(va_idx)]
    val = bin_centers[min(va_idx)]
    
    return poc, vah, val


class StreamingVolumeProfile:
    
    def __init__(self, period: int = 24, n_bins: int = 50):
        self.period = period
        self.n_bins = n_bins
        
        # Références (barres fermées)
        self.reference_prices = deque(maxlen=period - 1)
        self.reference_volumes = deque(maxlen=period - 1)
        
        # Valeurs courantes (barre en cours)
        self.current_price = None
        self.current_volume = None
        
        # État calculé (POC, VAH, VAL)
        self.poc = None
        self.vah = None
        self.val = None
    
    def add_reference(self, price: float, volume: float) -> None:
        # L'ancien prix/volume courant devient référence
        if self.current_price is not None and self.current_volume is not None:
            self.reference_prices.append(self.current_price)
            self.reference_volumes.append(self.current_volume)
        
        # Le nouveau prix/volume devient courant
        self.current_price = price
        self.current_volume = volume
        
        # Recalcule avec la nouvelle configuration
        self._calculate()
    
    def update_current(self, price: float, volume: float) -> Optional[Tuple[float, float, float]]:
        """Met à jour la valeur courante (période en cours)"""
        # Met à jour seulement les valeurs courantes
        self.current_price = price
        self.current_volume = volume
        
        # Recalcule POC/VAH/VAL avec la nouvelle valeur courante
        return self._calculate()
    
    def _calculate(self) -> Optional[Tuple[float, float, float]]:
        """Calcule POC, VAH, VAL en combinant références + courant"""
        if self.current_price is None or self.current_volume is None:
            return None
        
        # Combine références + courant
        all_prices = list(self.reference_prices) + [self.current_price]
        all_volumes = list(self.reference_volumes) + [self.current_volume]
        
        if len(all_prices) < 2:
            return None
        
        # Utilise seulement les dernières 'period' valeurs
        if len(all_prices) > self.period:
            all_prices = all_prices[-self.period:]
            all_volumes = all_volumes[-self.period:]
        
        # Conversion en numpy arrays
        prices = np.array(all_prices)
        volumes = np.array(all_volumes)
        
        # Calcul via fonction pure
        result = calculate_volume_profile(prices, volumes, self.n_bins)
        
        if result is not None:
            self.poc, self.vah, self.val = result
            return result
        
        return None
    
    def get(self) -> Optional[Tuple[float, float, float]]:
        """Retourne (POC, VAH, VAL)"""
        if self.poc is not None:
            return self.poc, self.vah, self.val
        return None
    
    def reset(self):
        """Reset complet de l'indicateur"""
        self.reference_prices.clear()
        self.reference_volumes.clear()
        self.current_price = None
        self.current_volume = None
        self.poc = None
        self.vah = None
        self.val = None
        