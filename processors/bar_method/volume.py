from datetime import datetime
from typing import Dict, Optional



class VolumeBar:
    
    def __init__(self, threshold: float):
        self.threshold = threshold
        self.volume = 0.0
        self.trades = {
            'open' : [], 'close' : [],
            'high': [], 'low': [],
            'volume': []
        }
    
    def get_bar(self, timestamp:datetime, ohclv: Dict) -> Optional[Dict]:
        
        self.trades['open'].append(ohclv['open'])
        self.trades['close'].append(ohclv['close'])
        self.trades['high'].append(ohclv['high'])
        self.trades['low'].append(ohclv['low'])
        #self.trades['volume'].append(ohclv['volume'])
        
        self.volume += ohclv['volume']
        
        if self.volume >= self.threshold:
            # Bar complété
            bar = {
                'timestamp': timestamp,
                'open': self.trades['open'][0],
                'high': max(self.trades['high']),
                'low': min(self.trades['low']),
                'close': self.trades['close'][-1],
                'volume': self.volume,
                'is_complete': True
            }
            
            # Reset
            self.volume = 0.0
            self.trades = {
                'open' : [], 'close' : [],
                'high': [], 'low': [],
                'volume': []
            }
            
            return bar
        
        return None
    
