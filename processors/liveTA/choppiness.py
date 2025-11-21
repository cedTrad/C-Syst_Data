import numpy as np
from collections import deque
from typing import Optional


class StreamingChoppinessIndex:
    """
    Choppiness Index - Mesure le désordre/chaos des prix
    
    Valeurs:
    - 61.8+ : Marché très choppy (consolidation, zigzag)
    - 38.2- : Marché en tendance forte
    - 38.2-61.8 : Zone intermédiaire
    
    Formule:
    CI = 100 * log10(sum(ATR, n) / (highest_high - lowest_low)) / log10(n)
    """
    
    def __init__(self, period: int):
        """
        Args:
            period: Période de calcul (défaut 14)
        """
        self.period = period
        
        # Historique pour le calcul
        self.highs = deque(maxlen=period)
        self.lows = deque(maxlen=period)
        self.closes = deque(maxlen=period)
        
        # ATR components
        self.atr_values = deque(maxlen=period)
        self.prev_close = None
        
        # Valeur courante
        self.current_ci = None
        
        # Reference data (bars fermées)
        self.ref_highs = deque(maxlen=period)
        self.ref_lows = deque(maxlen=period)
        self.ref_closes = deque(maxlen=period)
        self.ref_atr_values = deque(maxlen=period)
        self.ref_prev_close = None
        
    def _calculate_true_range(self, high: float, low: float, 
                              prev_close: Optional[float]) -> float:
        """Calcule le True Range"""
        if prev_close is None:
            return high - low
        
        return max(
            high - low,
            abs(high - prev_close),
            abs(low - prev_close)
        )
    
    def _calculate_ci(self, highs: deque, lows: deque, 
                      atr_values: deque) -> Optional[float]:
        """Calcule le Choppiness Index"""
        if len(highs) < self.period or len(atr_values) < self.period:
            return None
        
        # Highest high et lowest low sur la période
        highest_high = max(highs)
        lowest_low = min(lows)
        
        # Somme des ATR
        sum_atr = sum(atr_values)
        
        # Éviter division par zéro
        range_hl = highest_high - lowest_low
        if range_hl <= 0 or sum_atr <= 0:
            return None
        
        # Formule du Choppiness Index
        try:
            ci = 100 * np.log10(sum_atr / range_hl) / np.log10(self.period)
            return max(0, min(100, ci))  # Borner entre 0 et 100
        except (ValueError, ZeroDivisionError):
            return None
    
    def add_reference(self, high: float, low: float, close: float) -> None:
        """
        Ajoute une barre fermée (reference data)
        À appeler lors de la fermeture d'une période
        """
        # Calculer le True Range pour cette barre
        tr = self._calculate_true_range(high, low, self.ref_prev_close)
        
        # Ajouter aux références
        self.ref_highs.append(high)
        self.ref_lows.append(low)
        self.ref_closes.append(close)
        self.ref_atr_values.append(tr)
        
        # Mettre à jour prev_close
        self.ref_prev_close = close
        
        # Copier dans les données courantes
        self.highs = self.ref_highs.copy()
        self.lows = self.ref_lows.copy()
        self.closes = self.ref_closes.copy()
        self.atr_values = self.ref_atr_values.copy()
        self.prev_close = self.ref_prev_close
    
    def update_current(self, high: float, low: float, close: float) -> Optional[float]:
        """
        Met à jour avec les données de la barre courante (non fermée)
        """
        if len(self.ref_highs) == 0:
            # Pas encore de données de référence
            self.current_ci = None
            return None
        
        # Copier les références
        temp_highs = self.ref_highs.copy()
        temp_lows = self.ref_lows.copy()
        temp_atr_values = self.ref_atr_values.copy()
        
        # Calculer TR pour la barre courante
        tr_current = self._calculate_true_range(high, low, self.prev_close)
        
        # Ajouter la barre courante
        temp_highs.append(high)
        temp_lows.append(low)
        temp_atr_values.append(tr_current)
        
        # Calculer CI
        self.current_ci = self._calculate_ci(temp_highs, temp_lows, temp_atr_values)
        return self.current_ci
    
    def get(self) -> Optional[float]:
        """Retourne la dernière valeur calculée"""
        return self.current_ci
    
    def reset(self) -> None:
        """Réinitialise l'indicateur"""
        self.highs.clear()
        self.lows.clear()
        self.closes.clear()
        self.atr_values.clear()
        self.prev_close = None
        
        self.ref_highs.clear()
        self.ref_lows.clear()
        self.ref_closes.clear()
        self.ref_atr_values.clear()
        self.ref_prev_close = None
        
        self.current_ci = None
    
    def is_choppy(self, threshold: float = 61.8) -> bool:
        """
        Retourne True si le marché est choppy (désordonné)
        
        Args:
            threshold: Seuil de choppiness (défaut 61.8)
        """
        if self.current_ci is None:
            return False
        return self.current_ci >= threshold
    
    def is_trending(self, threshold: float = 38.2) -> bool:
        """
        Retourne True si le marché est en tendance
        
        Args:
            threshold: Seuil de tendance (défaut 38.2)
        """
        if self.current_ci is None:
            return False
        return self.current_ci <= threshold
    
    def get_state(self) -> str:
        """
        Retourne l'état du marché sous forme de string
        
        Returns:
            'TRENDING', 'CHOPPY', 'NEUTRAL', ou 'UNKNOWN'
        """
        if self.current_ci is None:
            return 'UNKNOWN'
        
        if self.current_ci <= 38.2:
            return 'TRENDING'
        elif self.current_ci >= 61.8:
            return 'CHOPPY'
        else:
            return 'NEUTRAL'