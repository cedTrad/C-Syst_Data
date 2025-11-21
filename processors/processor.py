import polars as pl
from datetime import datetime, timedelta
from typing import List, Dict

from .manager import IndicatorManager
from .indicator import AddIndicator
from .bar_method.volume import VolumeBar

from app.system.utils import INTERVAL_TIMEDELTA, filter_level




class Preprocessing:
    
    @staticmethod
    def _cast_time(data: pl.DataFrame):
        return data.with_columns([
                pl.col("timestamp").cast(pl.Datetime("ms")),
                pl.col("closeTime").cast(pl.Datetime("ms")),
                pl.col("updateTime").cast(pl.Datetime("ms")),
            ])
    
    @staticmethod
    def get_valid_level(interval:str, levels: List[str]) -> List[str]:
        return filter_level(interval=interval, levels=levels)
    
    @staticmethod
    def get_adjusted_start_date(start_date: datetime, base_interval: str, size: int) -> datetime:
        return start_date - (INTERVAL_TIMEDELTA[base_interval] * (size - 1))

    @staticmethod
    def get_stream_data(data:pl.DataFrame, levels: List[str], params: Dict, base_interval:str):
        processor = StreamProcessor(levels=levels, params=params, base_interval=base_interval)
        
        results = []
        for row in data.iter_rows(named=True):
            ohlcv = {'open': row['open'], 'high': row['high'], 'low': row['low'], 
                    'close': row['close'], 'volume': row['volume']}
            level_values = processor.process_bar(row['timestamp'], ohlcv)
            results.append(level_values)
        
        result_df = pl.DataFrame()
        for col in results[0].keys():
            values = [r[col] for r in results]
            result_df = result_df.with_columns(pl.Series(col, values))
            
        return result_df.sort("timestamp")
    
    
    @staticmethod
    def get_level_data(data: pl.DataFrame, interval: str, base_interval: str, levels: List[str]) -> pl.DataFrame:
        
        if interval != base_interval:
            valid_level = filter_level(interval=interval, levels=levels)
            drop_level = [col for col in levels if col not in valid_level]
            
            base_cols = ['timestamp', 'open', 'close', 'high', 'low', 'volume']
            drop_cols = [col for col in data.columns if any(col.split("_")[-1] == l for l in drop_level)] + base_cols
            
            col = f'period_{interval}'
            data_level = data.drop(drop_cols).group_by(col, maintain_order=True).last().clone()
            
            # Dictionnaire pour le renommage des colonnes
            new_cols = {
                f'period_{interval}': 'timestamp',
                f'open_{interval}': 'open', 
                f'close_{interval}': 'close',
                f'high_{interval}': 'high', 
                f'low_{interval}': 'low',
                f'volume_{interval}': 'volume'
            }
            
            for old_name, new_name in new_cols.items():
                if old_name in data_level.columns:
                    data_level = data_level.with_columns(
                        pl.col(old_name).alias(new_name)
                    )
            
            return data_level
        
        else:
            return data
        
        

    @staticmethod
    def execute(data: pl.DataFrame, levels: List[str], interval: str, base_interval:str, params: Dict) -> pl.DataFrame:
        # Données avec tous les niveaux + indicators
        data = Preprocessing.get_stream_data(data=data, levels=levels, params=params, base_interval=base_interval)
        # level data
        data = Preprocessing.get_level_data(data=data, interval=interval, base_interval=base_interval, levels=levels)
        # add derive indicator
        data_process = AddIndicator(data=data, interval=interval,
                                    levels=Preprocessing.get_valid_level(interval=interval, levels=levels),
                                    params=params).apply()
        return data_process







class StreamProcessor:
    def __init__(self, levels: List[str], params: Dict, base_interval: str):
        self.levels = levels
        self.base_interval = base_interval
        self.period_data = {level: {} for level in levels}
        self.indicator_manager = IndicatorManager(levels=levels, params=params)

    def _get_period_key(self, timestamp: datetime, level: str) -> datetime:
        """Génère la clé de période pour un timestamp et niveau donnés"""
        if level == '1m':
            return timestamp.replace(second=0, microsecond=0)
        elif level == '5m':
            return timestamp.replace(minute=(timestamp.minute // 5) * 5, second=0, microsecond=0)
        elif level == '15m':
            return timestamp.replace(minute=(timestamp.minute // 15) * 15, second=0, microsecond=0)
        elif level == '30m':
            return timestamp.replace(minute=(timestamp.minute // 30) * 30, second=0, microsecond=0)
        elif level == '1h':
            return timestamp.replace(minute=0, second=0, microsecond=0)
        elif level == '4h':
            return timestamp.replace(hour=(timestamp.hour // 4) * 4, minute=0, second=0, microsecond=0)
        elif level == '8h':
            return timestamp.replace(hour=(timestamp.hour // 8) * 8, minute=0, second=0, microsecond=0)
        elif level == '12h':
            return timestamp.replace(hour=(timestamp.hour // 12) * 12, minute=0, second=0, microsecond=0)
        elif level == '1d':
            return timestamp.replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            raise ValueError(f"Unsupported level: {level}")
    
    def _check_close_timeframe(self, timestamp: datetime, level: str) -> bool:
        """Vérifie si le timeframe se ferme (cette ligne ferme une période)"""
        
        current_period_key = self._get_period_key(timestamp, level)
        next_timestamp = timestamp + timedelta(minutes=int(self.base_interval.replace('m', '').replace('h', '')))
        next_period_key = self._get_period_key(next_timestamp, level)
        
        return next_period_key != current_period_key
    
    def preprocess_bar(self, timestamp, ohlcv, threshold):
        self.volume_bar = VolumeBar(threshold=threshold)
        bar_preprocess = self.volume_bar.get_bar(timestamp, ohclv=ohlcv)
        if bar_preprocess:
            return bar_preprocess
        return None
    
    def process_bar(self, timestamp: datetime, ohlcv: Dict) -> Dict:
        """Traite un tick et retourne les valeurs niveau + is_close"""
        
        result = {}
        for level in self.levels:
            period_key = self._get_period_key(timestamp, level)
            
            # Vérifie si c'est une fermeture de timeframe
            is_close = self._check_close_timeframe(timestamp, level)
            
            # Initialiser période si nouvelle
            if period_key not in self.period_data[level]:
                self.period_data[level][period_key] = {
                    'open': ohlcv['open'], 
                    'high': ohlcv['high'], 
                    'low': ohlcv['low'], 
                    'volume': 0
                }
            
            # Mettre à jour période courante
            p = self.period_data[level][period_key]
            p['high'] = max(p['high'], ohlcv['high'])
            p['low'] = min(p['low'], ohlcv['low']) 
            p['close'] = ohlcv['close']
            p['volume'] += ohlcv['volume']
            
            # Retourner valeurs actuelles + indicateur de fermeture
            result.update({
                f'open_{level}': p['open'], 
                f'high_{level}': p['high'],
                f'low_{level}': p['low'], 
                f'close_{level}': p['close'],
                f'volume_{level}': p['volume'],
                f'period_{level}': period_key,
                f'is_close_{level}': is_close
            })
        
        result.update({'timestamp' : timestamp})
        result.update(ohlcv)
        
        indicators_ta = self.indicator_manager.update_indicators(ohlcv_multi_level_data=result)
        result.update(indicators_ta)
        
        return result


