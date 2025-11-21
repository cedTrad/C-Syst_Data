# ============================================================================
# LIVE_SAR.PY - SAR AVEC SÉPARATION RÉFÉRENCE/COURANT
# ============================================================================

from typing import Optional, Tuple
from dataclasses import dataclass


@dataclass
class SARState:
    """État SAR minimal"""
    sar: float = 0.0
    ep: float = 0.0
    af: float = 0.02
    is_long: bool = True
    prev_high: float = 0.0
    prev_low: float = 0.0
    prev2_high: float = 0.0
    prev2_low: float = 0.0
    count: int = 0


def calculate_sar(high: float, low: float, state: SARState, 
                 af_step: float = 0.02, af_max: float = 0.20) -> Tuple[float, int]:
    
    state.count += 1
    
    if state.count == 1:
        state.prev_high = high
        state.prev_low = low
        return 0.0, 0
    
    if state.count == 2:
        if (high - state.prev_high) >= (state.prev_low - low):
            state.is_long = True
            state.sar = state.prev_low
            state.ep = high
        else:
            state.is_long = False
            state.sar = state.prev_high
            state.ep = low
        
        state.prev2_high = state.prev_high
        state.prev2_low = state.prev_low
        state.prev_high = high
        state.prev_low = low
        return state.sar, 1 if state.is_long else -1
    
    new_sar = state.sar + state.af * (state.ep - state.sar)
    
    if state.is_long:
        new_sar = min(new_sar, state.prev_low, state.prev2_low)
        
        if high > state.ep:
            state.ep = high
            state.af = min(state.af + af_step, af_max)
        
        if low <= new_sar:
            state.is_long = False
            new_sar = state.ep
            state.ep = low
            state.af = af_step
    
    else:
        new_sar = max(new_sar, state.prev_high, state.prev2_high)
        
        if low < state.ep:
            state.ep = low
            state.af = min(state.af + af_step, af_max)
        
        if high >= new_sar:
            state.is_long = True
            new_sar = state.ep
            state.ep = high
            state.af = af_step
    
    state.sar = new_sar
    state.prev2_high = state.prev_high
    state.prev2_low = state.prev_low
    state.prev_high = high
    state.prev_low = low
    
    return state.sar, 1 if state.is_long else -1


class StreamingSAR:
    """SAR avec valeurs de référence + valeur courante"""
    
    def __init__(self, af_step: float = 0.02, af_max: float = 0.20):
        self.af_step = af_step
        self.af_max = af_max
        self.reference_state = SARState()  # État pour périodes fermées
        self.current_high = None  # High courant
        self.current_low = None   # Low courant
        self.value = None
        self.trend = None
    
    def add_reference(self, high: float, low: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        # Met à jour l'état de référence
        sar_val, sar_trend = calculate_sar(high, low, self.reference_state, self.af_step, self.af_max)
        
        # Stocke les valeurs courantes
        self.current_high = high
        self.current_low = low
        
        if self.reference_state.count >= 2:
            self.value = sar_val
            self.trend = sar_trend
    
    def update_current(self, high: float, low: float) -> Optional[Tuple[float, int]]:
        """Met à jour avec les valeurs courantes (période en cours)"""
        if self.reference_state.count < 2:
            return None
        
        # Crée un état temporaire pour tester avec valeurs courantes
        temp_state = SARState(
            sar=self.reference_state.sar,
            ep=self.reference_state.ep,
            af=self.reference_state.af,
            is_long=self.reference_state.is_long,
            prev_high=self.reference_state.prev_high,
            prev_low=self.reference_state.prev_low,
            prev2_high=self.reference_state.prev2_high,
            prev2_low=self.reference_state.prev2_low,
            count=self.reference_state.count
        )
        
        # Stocke les valeurs courantes
        self.current_high = high
        self.current_low = low
        
        # Calcule SAR avec valeurs courantes (sans modifier l'état de référence)
        self.value, self.trend = calculate_sar(high, low, temp_state, self.af_step, self.af_max)
        
        return self.value, self.trend
    
    def get(self) -> Optional[Tuple[float, int]]:
        if self.value is not None and self.trend is not None:
            return self.value, self.trend
        return None
    
    def reset(self):
        self.reference_state = SARState()
        self.current_high = None
        self.current_low = None
        self.value = None
        self.trend = None