from .liveTA.ma import StreamingMACD, StreamingPPO, StreamingMACDV
from .liveTA.kama import StreamingKAMA
from .liveTA.momentum import StreamingReturns, StreamingRSI
from .liveTA.sar import StreamingSAR
from .liveTA.volatility import StreamingATR, StreamingNATR, StreamingBollingerBands
from .liveTA.mama import StreamingMAMA
from .liveTA.choppiness import StreamingChoppinessIndex
from .liveTA.ichimoku import StreamingIchimoku

from typing import List, Dict, Any, Optional



class IndicatorManager:
    
    def __init__(self, levels: List[str], params: Dict[str, Any]):
        self.levels = levels
        self.params = params
        
        # Configuration des indicateurs : définit comment traiter chaque indicateur
        self.indicator_config = {
            'sar': {
                'class': StreamingSAR,
                'init_params': {},
                'update_args': lambda data: (data['high'], data['low']),
                'outputs': {
                    'sar_value': lambda result: result[0] if result else None,
                    'sar_signal': lambda result: result[1] if result else None
                }
            },
            'atr': {
                'class': StreamingATR,
                'init_params': {'period': params['period']},
                'update_args': lambda data: (data['high'], data['low'], data['close']),
                'outputs': {'atr': lambda result: result}
            },
            'natr': {
                'class': StreamingNATR,
                'init_params': {'period': params['period']},
                'update_args': lambda data: (data['high'], data['low'], data['close']),
                'outputs': {'natr': lambda result: result}
            },
            
            # ✅ NOUVEAU : MACD
            'macd': {
                'class': StreamingMACD,
                'init_params': {'fast': params['fast'], 'slow': params['slow'], 'signal': params['signal']},
                'update_args': lambda data: (data['close'],),
                'outputs': {
                    'macd_line': lambda result: result[0] if result else None,
                    'macd_signal': lambda result: result[1] if result else None,
                    'macd_hist': lambda result: result[2] if result else None
                }
            },
            # ✅ NOUVEAU : MACD-V (normalisé par ATR)
            'macdv': {
                'class': StreamingMACDV,
                'init_params': {
                    'fast': params.get('macdv_fast', params['fast']), 
                    'slow': params.get('macdv_slow', params['slow']), 
                    'signal': params.get('macdv_signal', params['signal']),
                    'atr_period': params.get('macdv_atr_period', params['period'])
                },
                'update_args': lambda data: (data['high'], data['low'], data['close']),
                'outputs': {
                    'macdv_line': lambda result: result[0] if result else None,
                    'macdv_signal': lambda result: result[1] if result else None,
                    'macdv_hist': lambda result: result[2] if result else None
                }
            },
            # ✅ NOUVEAU : PPO (normalisé par prix)
            'ppo': {
                'class': StreamingPPO,
                'init_params': {
                    'fast': params.get('ppo_fast', params['fast']), 
                    'slow': params.get('ppo_slow', params['slow']), 
                    'signal': params.get('ppo_signal', params['signal'])
                },
                'update_args': lambda data: (data['close'],),
                'outputs': {
                    'ppo_line': lambda result: result[0] if result else None,
                    'ppo_signal': lambda result: result[1] if result else None,
                    'ppo_hist': lambda result: result[2] if result else None
                }
            },
            
            # mama
            'mama': {
                'class': StreamingMAMA,
                'init_params': {
                    'fastlimit': params['mama_fastlimit'],
                    'slowlimit': params['mama_slowlimit']
                },
                'update_args': lambda data: (data['close'],),
                'outputs': {
                    'mama': lambda result: result[0] if result else None,
                    'fama': lambda result: result[1] if result else None
                }
            },
            'kama': {
                'class': StreamingKAMA,
                'init_params': {'period': params['period']},
                'update_args': lambda data: (data['close'],),
                'outputs': {'kama': lambda result: result}
            },
            'rsi': {
                'class': StreamingRSI,
                'init_params': {'period': params['period']},
                'update_args': lambda data: (data['close'],),
                'outputs': {'rsi': lambda result: result}
            },
            'return': {
                'class': StreamingReturns,
                'init_params': {},
                'update_args': lambda data: (data['close'],),
                'outputs': {
                    'return': lambda result: result[0],
                    'log_return': lambda result: result[1]
                }
            },
            'bollinger_bands': {
                'class': StreamingBollingerBands,
                'init_params': {'period': params['period']},
                'update_args': lambda data: (data['close'],),
                'outputs': {
                    'bb_middle': lambda result: result[0] if result else None,
                    'bb_upper': lambda result: result[1] if result else None,
                    'bb_lower': lambda result: result[2] if result else None
                }
            },
            
            # ✅ Choppiness
            'choppiness': {
                'class': StreamingChoppinessIndex,
                'init_params': {'period': params['period']},
                'update_args': lambda data: (data['high'], data['low'], data['close']),
                'outputs': {
                    'chop_index': lambda result: result
                }
            },
            
            # ✅ Ichimoku
            'ichimoku': {
                'class': StreamingIchimoku,
                'init_params': {
                    'tenkan_period': params.get('ichimoku_tenkan', 9),
                    'kijun_period': params.get('ichimoku_kijun', 26),
                    'senkou_b_period': params.get('ichimoku_senkou_b', 52),
                    'displacement': params.get('ichimoku_displacement', 26)
                },
                'update_args': lambda data: (data['high'], data['low'], data['close']),
                'outputs': {
                    'ichimoku_tenkan': lambda result: result[0] if result else None,
                    'ichimoku_kijun': lambda result: result[1] if result else None,
                    'ichimoku_senkou_a': lambda result: result[2] if result else None,
                    'ichimoku_senkou_b': lambda result: result[3] if result else None,
                    'ichimoku_chikou': lambda result: result[4] if result else None
                }
            },

        }
        
        # Initialisation des indicateurs par niveau
        self.indicators = {
            level: {
                name: config['class'](**config['init_params'])
                for name, config in self.indicator_config.items()
            }
            for level in levels
        }
        
        self.last_closed_bar = {level: None for level in levels}
        self.current_values = {level: {} for level in levels}
    
    def _calculate_indicators_for_level(self, level: str, ohlcv_data: Dict, is_bar_closing: bool = False) -> Dict[str, Any]:
        indicators = self.indicators[level]
        values = {}
        
        # Données courantes formatées
        current_data = {
            'close': ohlcv_data[f'close_{level}'],
            'high': ohlcv_data[f'high_{level}'],
            'low': ohlcv_data[f'low_{level}'],
            'volume': ohlcv_data[f'volume_{level}']
        }
        
        # Traitement unifié pour tous les indicateurs
        for ind_name, config in self.indicator_config.items():
            indicator = indicators[ind_name]
            update_args = config['update_args'](current_data)
            
            if is_bar_closing:
                # FERMETURE PÉRIODE : add_reference() + update_current()
                indicator.add_reference(*update_args)
                result = indicator.update_current(*update_args)
            else:
                # PÉRIODE EN COURS : update_current() seulement
                result = indicator.update_current(*update_args)
            
            # Si pas de résultat, récupérer la dernière valeur connue
            if result is None:
                result = indicator.get()
            
            # Extraire les valeurs selon la configuration
            for output_key, extractor in config['outputs'].items():
                key = f"{output_key}_{level}"
                values[key] = extractor(result)
        
        return values

    def update_indicators(self, ohlcv_multi_level_data: Dict) -> Dict:

        result = {}
        for level in self.levels:
            is_bar_closing = ohlcv_multi_level_data.get(f'is_close_{level}', False)
            
            if is_bar_closing:
                closed_bar = {
                    'open': ohlcv_multi_level_data[f'open_{level}'],
                    'high': ohlcv_multi_level_data[f'high_{level}'],
                    'low': ohlcv_multi_level_data[f'low_{level}'],
                    'close': ohlcv_multi_level_data[f'close_{level}'],
                    'volume': ohlcv_multi_level_data[f'volume_{level}']
                }
                self.last_closed_bar[level] = closed_bar.copy()
            
            # Calcul des indicateurs (simplifié)
            level_values = self._calculate_indicators_for_level(level, ohlcv_multi_level_data, is_bar_closing)
            
            result.update(level_values)
            self.current_values[level] = level_values
            
        return result
    
    def reset_indicators(self, level: Optional[str] = None):
        """Reset des indicateurs pour un niveau ou tous les niveaux"""
        levels_to_reset = [level] if level else self.levels
        
        for lvl in levels_to_reset:
            for indicator in self.indicators[lvl].values():
                indicator.reset()
            self.current_values[lvl] = {}
            self.last_closed_bar[lvl] = None
    
    def get_indicator_state(self, level: str, indicator_name: str) -> Any:
        """Récupère l'état d'un indicateur spécifique"""
        if level in self.indicators and indicator_name in self.indicators[level]:
            return self.indicators[level][indicator_name].get()
        return None
    
    