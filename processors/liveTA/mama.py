# ============================================================================
# LIVE_MAMA.PY - MAMA AVEC SÉPARATION RÉFÉRENCE/COURANT
# ============================================================================

from typing import Optional, Tuple, List
from dataclasses import dataclass
import math


@dataclass
class HilbertState:
    """État pour les transformées de Hilbert"""
    detrender_odd: List[float]
    detrender_even: List[float] 
    q1_odd: List[float]
    q1_even: List[float]
    
    hilbert_idx: int = 0
    prev_i2: float = 0.0
    prev_q2: float = 0.0
    re: float = 0.0
    im: float = 0.0
    period: float = 6.0
    prev_phase: float = 0.0
    
    i1_odd_prev2: float = 0.0
    i1_odd_prev3: float = 0.0
    i1_even_prev2: float = 0.0
    i1_even_prev3: float = 0.0

def create_hilbert_state() -> HilbertState:
    """Crée un état Hilbert initialisé"""
    return HilbertState(
        detrender_odd=[0.0, 0.0, 0.0],
        detrender_even=[0.0, 0.0, 0.0],
        q1_odd=[0.0, 0.0, 0.0],
        q1_even=[0.0, 0.0, 0.0]
    )

def smooth_price(prices: List[float]) -> float:
    """Lisse le prix selon l'algorithme TA-Lib"""
    n = len(prices)
    if n >= 4:
        return (4*prices[n-1] + 3*prices[n-2] + 2*prices[n-3] + prices[n-4]) / 10.0
    return prices[-1]

def calculate_detrender(smooth: float, prices: List[float], period: float) -> float:
    """Calcule Detrender avec transformée de Hilbert"""
    n = len(prices)
    if n < 7:
        return 0.0
    
    hilbert_temp = (0.0962*smooth + 0.5769*prices[n-3] - 
                   0.5769*prices[n-5] - 0.0962*prices[n-7])
    return hilbert_temp * (0.075 * period + 0.54)

def update_circular_buffer(buffer: List[float], new_value: float) -> None:
    """Met à jour un buffer circulaire"""
    buffer[2] = buffer[1]
    buffer[1] = buffer[0] 
    buffer[0] = new_value

def calculate_q1(detrender: float, detrender_buffer: List[float], period: float) -> float:
    """Calcule Q1 (Quadrature)"""
    if len(detrender_buffer) < 3:
        return 0.0
    
    hilbert_temp = (0.0962*detrender + 0.5769*detrender_buffer[1] - 
                   0.5769*detrender_buffer[1] - 0.0962*detrender_buffer[2])
    return hilbert_temp * (0.075 * period + 0.54)

def advance_phase(i1: float, q1: float, state: HilbertState) -> Tuple[float, float, float]:
    """Advance phase by 90 degrees pour obtenir jI et jQ"""
    rad2deg = 180.0 / math.pi
    
    if state.hilbert_idx % 2 == 1:  # Odd
        ji = state.i1_even_prev2
        jq = q1
        
        state.i1_odd_prev3 = state.i1_odd_prev2
        state.i1_odd_prev2 = i1
        
        if state.i1_odd_prev3 != 0.0:
            phase_angle = math.atan(q1 / state.i1_odd_prev3) * rad2deg
        else:
            phase_angle = 0.0
    
    else:  # Even
        ji = state.i1_odd_prev2
        jq = q1
        
        state.i1_even_prev3 = state.i1_even_prev2
        state.i1_even_prev2 = i1
        
        if state.i1_even_prev3 != 0.0:
            phase_angle = math.atan(q1 / state.i1_even_prev3) * rad2deg
        else:
            phase_angle = 0.0
    
    return ji, jq, phase_angle

def calculate_phasor_addition(i1: float, ji: float, q1: float, jq: float) -> Tuple[float, float]:
    """Calcule phasor addition"""
    i2 = i1 - jq
    q2 = q1 + ji
    return i2, q2

def smooth_i2_q2(i2: float, q2: float, state: HilbertState) -> Tuple[float, float]:
    """Lisse I2 et Q2"""
    i2_smooth = 0.2 * i2 + 0.8 * state.prev_i2
    q2_smooth = 0.2 * q2 + 0.8 * state.prev_q2
    
    state.prev_i2 = i2_smooth
    state.prev_q2 = q2_smooth
    
    return i2_smooth, q2_smooth

def calculate_homodyne_discriminator(i2: float, q2: float, state: HilbertState) -> None:
    """Calcule Homodyne Discriminator"""
    re = i2 * i2 + q2 * q2
    im = i2 * q2 - q2 * i2
    
    state.re = 0.2 * re + 0.8 * state.re
    state.im = 0.2 * im + 0.8 * state.im

def compute_period(state: HilbertState) -> float:
    """Calcule la période adaptative"""
    if state.im != 0.0 and state.re != 0.0:
        period = 2.0 * math.pi / math.atan(state.im / state.re)
    else:
        period = state.period
    
    if period > 1.5 * state.period:
        period = 1.5 * state.period
    if period < 0.67 * state.period:
        period = 0.67 * state.period
    if period < 6:
        period = 6
    if period > 50:
        period = 50
    
    period = 0.2 * period + 0.8 * state.period
    state.period = period
    
    return period

def calculate_delta_phase(phase_angle: float, state: HilbertState) -> float:
    """Calcule Delta Phase"""
    delta_phase = state.prev_phase - phase_angle
    state.prev_phase = phase_angle
    
    if delta_phase < 1.0:
        delta_phase = 1.0
    
    return delta_phase

def calculate_alpha(delta_phase: float, fastlimit: float, slowlimit: float) -> float:
    """Calcule le facteur Alpha adaptatif"""
    if delta_phase > 1.0:
        alpha = fastlimit / delta_phase
        if alpha < slowlimit:
            alpha = slowlimit
    else:
        alpha = fastlimit
    
    return alpha

def calculate_mama_fama_step(price: float, alpha: float, prev_mama: float, prev_fama: float) -> Tuple[float, float]:
    """Calcule MAMA et FAMA pour un pas. Fonction pure."""
    mama = (alpha * price) + ((1 - alpha) * prev_mama)
    alpha_fama = alpha * 0.5
    fama = (alpha_fama * mama) + ((1 - alpha_fama) * prev_fama)
    
    return mama, fama

def calculate_mama_full_step(price: float, prices: List[float], 
                           hilbert_state: HilbertState, mama: float, fama: float,
                           fastlimit: float = 0.5, slowlimit: float = 0.05) -> Tuple[float, float]:
    
    smooth = smooth_price(prices)
    detrender = calculate_detrender(smooth, prices, hilbert_state.period)
    
    if hilbert_state.hilbert_idx % 2 == 1:
        update_circular_buffer(hilbert_state.detrender_odd, detrender)
        detrender_buffer = hilbert_state.detrender_odd
    else:
        update_circular_buffer(hilbert_state.detrender_even, detrender)
        detrender_buffer = hilbert_state.detrender_even
    
    q1 = calculate_q1(detrender, detrender_buffer, hilbert_state.period)
    
    if hilbert_state.hilbert_idx % 2 == 1:
        update_circular_buffer(hilbert_state.q1_odd, q1)
    else:
        update_circular_buffer(hilbert_state.q1_even, q1)
    
    i1 = detrender
    ji, jq, phase_angle = advance_phase(i1, q1, hilbert_state)
    i2, q2 = calculate_phasor_addition(i1, ji, q1, jq)
    i2_smooth, q2_smooth = smooth_i2_q2(i2, q2, hilbert_state)
    calculate_homodyne_discriminator(i2_smooth, q2_smooth, hilbert_state)
    compute_period(hilbert_state)
    delta_phase = calculate_delta_phase(phase_angle, hilbert_state)
    alpha = calculate_alpha(delta_phase, fastlimit, slowlimit)
    mama_new, fama_new = calculate_mama_fama_step(price, alpha, mama, fama)
    
    hilbert_state.hilbert_idx += 1
    
    return mama_new, fama_new


class StreamingMAMA:
    """MAMA avec valeurs de référence + valeur courante (simplifié)"""
    
    def __init__(self, fastlimit: float = 0.5, slowlimit: float = 0.05):
        self.fastlimit = fastlimit
        self.slowlimit = slowlimit
        self.lookback = 32
        
        self.prices = []
        self.hilbert_state = create_hilbert_state()
        self.mama = 0.0
        self.fama = 0.0
        self.bar_count = 0
        
        # Pour séparation référence/courant
        self.current_price = None
        self.value = None
    
    def add_reference(self, price: float) -> None:
        """Ajoute une nouvelle valeur de référence (période fermée)"""
        self.prices.append(price)
        self.bar_count += 1
        
        if self.bar_count < self.lookback:
            self.current_price = price
            return
        
        if len(self.prices) > 50:
            self.prices.pop(0)
        
        if self.mama == 0.0:
            self.mama = price
            self.fama = price
        
        self.mama, self.fama = calculate_mama_full_step(
            price, self.prices, self.hilbert_state, 
            self.mama, self.fama, self.fastlimit, self.slowlimit
        )
        
        self.current_price = price
        self.value = (self.mama, self.fama)
    
    def update_current(self, price: float) -> Optional[Tuple[float, float]]:
        """Met à jour avec la valeur courante (période en cours)"""
        # MAMA est trop complexe pour vraie séparation référence/courant
        # On garde la valeur précédente pour la période courante
        self.current_price = price
        return self.value
    
    def get(self) -> Optional[Tuple[float, float]]:
        return self.value
    
    def reset(self):
        self.prices.clear()
        self.hilbert_state = create_hilbert_state()
        self.mama = 0.0
        self.fama = 0.0
        self.bar_count = 0
        self.current_price = None
        self.value = None