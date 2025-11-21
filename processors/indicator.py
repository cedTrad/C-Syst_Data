import numpy as np
import polars as pl
from typing import List, Dict


class AddIndicator:
    
    def __init__(self, data: pl.DataFrame, interval: str, params: Dict,
                 levels: List[str]):
        self.data = data
        self.params = params
        self.interval = interval
        self.levels = levels
        
    def _add_session(self, data: pl.DataFrame) -> pl.DataFrame:
        """Sessions - toujours disponibles (pas de dépendance historique)"""
        try:
            return data.with_columns([
                pl.col('timestamp').dt.hour().alias('hour'),
                pl.col('timestamp').dt.weekday().alias('day_of_week')
            ]).with_columns([
                pl.col('day_of_week').is_in([5, 6]).alias('is_weekend'),
                (pl.col('hour') <= 12).alias('half'),
                pl.when((pl.col('hour') >= 0) & (pl.col('hour') < 8)).then(pl.lit('Asia'))
                .when((pl.col('hour') >= 8) & (pl.col('hour') < 14)).then(pl.lit('Europe'))
                .when((pl.col('hour') >= 14) & (pl.col('hour') < 17)).then(pl.lit('US_AM'))
                .when((pl.col('hour') >= 17) & (pl.col('hour') < 21)).then(pl.lit('US_PM'))
                .when((pl.col('hour') >= 21) & (pl.col('hour') < 24)).then(pl.lit('Evening'))
                .otherwise(pl.lit('Unknown')).alias('session')
            ]).with_columns([
                (2 * np.pi * pl.col('hour') / 24).sin().alias('hour_sin'),
                (2 * np.pi * pl.col('hour') / 24).cos().alias('hour_cos'),
                (2 * np.pi * pl.col('day_of_week') / 7).sin().alias('day_of_week_sin'),
                (2 * np.pi * pl.col('day_of_week') / 7).cos().alias('day_of_week_cos'),
            ])
        except Exception:
            # ✅ Si erreur → colonnes nulles
            return data.with_columns([
                pl.lit(None).alias('hour'),
                pl.lit(None).alias('day_of_week'),
                pl.lit(None).alias('is_weekend'),
                pl.lit(None).alias('half'),
                pl.lit(None).alias('session'),
                pl.lit(None).alias('hour_sin'),
                pl.lit(None).alias('hour_cos'),
                pl.lit(None).alias('day_of_week_sin'),
                pl.lit(None).alias('day_of_week_cos'),
            ])
    
    def _add_zscore(self, data: pl.DataFrame, factor: int = 24) -> pl.DataFrame:
        try:
            window = self.params.get('retro', 14) * factor
            result = data.with_columns([
                ((pl.col('close') - pl.col('close').rolling_mean(window)) / 
                 pl.col('close').rolling_std(window)).alias('close_zscore'),
                ((pl.col('volume') - pl.col('volume').rolling_mean(window)) / 
                 pl.col('volume').rolling_std(window)).alias('volume_zscore')
            ])
            
            # ✅ Vérifier si les colonnes contiennent que des null/NaN
            close_zscore_stats = result.select(pl.col('close_zscore').is_not_null().sum()).item()
            volume_zscore_stats = result.select(pl.col('volume_zscore').is_not_null().sum()).item()
            
            if close_zscore_stats == 0 or volume_zscore_stats == 0:
                return data.with_columns([
                    pl.lit(None, dtype=pl.Float64).alias('close_zscore'),
                    pl.lit(None, dtype=pl.Float64).alias('volume_zscore')
                ])
            return result
            
        except Exception:
            return data.with_columns([
                pl.lit(None, dtype=pl.Float64).alias('close_zscore'),
                pl.lit(None, dtype=pl.Float64).alias('volume_zscore')
            ])
    
    def _supp_indicator(self, data: pl.DataFrame) -> pl.DataFrame:
        try:
            log_return_col = f"log_return_{self.interval}"
            kama_col = f'kama_{self.interval}'
            
            # Vérifier que la colonne existe
            if log_return_col not in data.columns:
                return data.with_columns([
                    pl.lit(None, dtype=pl.Float64).alias("RV"),
                    pl.lit(None, dtype=pl.Float64).alias("RV_ret")
                ])
            
            window = self.params.get('retro', 14)
            result = data.with_columns([
                pl.col(log_return_col).pow(2)
                .rolling_sum(window_size=window, min_periods=window)
                .sqrt().alias("RV"),
                pl.col(kama_col).pct_change().alias('kama_ret')
            ]).with_columns([
                pl.col("RV").pct_change().alias("RV_ret")
            ])
            
            # ✅ Vérifier si RV contient que des null
            rv_stats = result.select(pl.col('RV').is_not_null().sum()).item()
            if rv_stats == 0:
                return data.with_columns([
                    pl.lit(None, dtype=pl.Float64).alias("RV"),
                    pl.lit(None, dtype=pl.Float64).alias("RV_ret")
                ])
            return result
            
        except Exception:
            return data.with_columns([
                pl.lit(None, dtype=pl.Float64).alias("RV"),
                pl.lit(None, dtype=pl.Float64).alias("RV_ret")
            ])
    
    def _add_derived_bb(self, data: pl.DataFrame) -> pl.DataFrame:
        try:
            for level in self.levels:
                bb_upper = f'bb_upper_{level}'
                bb_lower = f'bb_lower_{level}'
                bb_middle = f'bb_middle_{level}'
                close_col = f'close_{level}'
                close_col = 'close'
                sar_col = f'sar_value_{level}'
                
                # ✅ Vérifier que les colonnes existent
                if all(col in data.columns for col in [bb_upper, bb_lower, close_col]):
                    try:
                        data = data.with_columns([
                            ((pl.col(close_col) - pl.col(bb_middle)) * 100 / (pl.col(bb_upper) - pl.col(bb_lower))*2).alias(f"bb_middle_close_pct_{level}"),
                            (((pl.col(bb_upper) - pl.col(bb_lower)) / pl.col(bb_middle)) * 100).alias(f'bb_width_{level}'),
                            (pl.col(bb_upper) - pl.col(bb_lower)).alias(f'bb_range_{level}'),
                            ((pl.col(sar_col) - pl.col(bb_middle)) * 100 / (pl.col(bb_upper) - pl.col(bb_lower))*2).alias(f"bb_middle_sar_pct_{level}")
                        ])
                    except Exception:
                        data = data.with_columns([
                            pl.lit(None, dtype=pl.Float64).alias(f"bb_middle_close_pct_{level}"),
                            pl.lit(None, dtype=pl.Float64).alias(f'bb_width_{level}'),
                            pl.lit(None, dtype=pl.Float64).alias(f"bb_middle_sar_pct_{level}")
                        ])
                else:
                    # Si colonnes manquantes → colonnes nulles
                    data = data.with_columns([
                        pl.lit(None, dtype=pl.Float64).alias(f"bb_middle_close_pct_{level}"),
                        pl.lit(None, dtype=pl.Float64).alias(f'bb_width_{level}'),
                        pl.lit(None, dtype=pl.Float64).alias(f"bb_middle_sar_pct_{level}"),
                        pl.lit(None, dtype=pl.Float64).alias("bb_width_ratio")
                    ])
            
            bb_upper_1h = 'bb_upper_1h'
            bb_lower_1h = 'bb_lower_1h'
            
            bb_range_1h = 'bb_range_1h'
            bb_range_4h = 'bb_range_4h'
            
            bb_middle_1h = 'bb_middle_1h'
            sar_col_4h = 'sar_value_4h'
            sar_col_12h = 'sar_value_12h'
            
            bb_width_1h = 'bb_width_1h'
            bb_width_4h = 'bb_width_4h'
            bb_width_12h = 'bb_width_12h'
            
            kama_1h = 'kama_1h'
            bb_middle_4h = 'bb_middle_4h'
            
            data = data.with_columns([
                (pl.col(bb_range_4h) / pl.col(bb_range_1h)).alias("bb_range_ratio_1_4h"),
                ((pl.col(sar_col_4h) - pl.col(bb_middle_1h)) * 100 / (pl.col(bb_upper_1h) - pl.col(bb_lower_1h))*2).alias("bb_middle_sar_pct_1h_4h"),
                ((pl.col(sar_col_12h) - pl.col(bb_middle_1h)) * 100 / (pl.col(bb_upper_1h) - pl.col(bb_lower_1h))*2).alias("bb_middle_sar_pct_1h_12h"),
                (pl.col(bb_width_1h) / pl.col(bb_width_4h)).alias("bb_width_ratio_1_4h"),
                (pl.col(bb_width_1h) / pl.col(bb_width_12h)).alias("bb_width_ratio_1_12h"),
                
                ((pl.col(kama_1h) - pl.col(bb_middle_4h)) * 100 / pl.col('natr_1h')).alias('kama_bb_md_1h_4h'),
            ])
            
            return data
            
        except Exception:
            null_columns = []
            for level in self.levels:
                null_columns.extend([
                    pl.lit(None, dtype=pl.Float64).alias(f"bb_range_{level}"),
                    pl.lit(None, dtype=pl.Float64).alias(f"bb_middle_close_pct_{level}"),
                    pl.lit(None, dtype=pl.Float64).alias(f'bb_width_{level}'),
                    pl.lit(None, dtype=pl.Float64).alias(f"bb_middle_sar_pct_{level}"),
                    pl.lit(None, dtype=pl.Float64).alias("bb_width_ratio_1_4h"),
                    pl.lit(None, dtype=pl.Float64).alias("bb_width_ratio_1_12h"),
                    pl.lit(None, dtype=pl.Float64).alias("bb_range_ratio_1_4h"),
                    
                    pl.lit(None, dtype=pl.Float64).alias("kama_bb_md_1h_4h"),
                ])
            return data.with_columns(null_columns)
       
       
    def _add_sar_derived(self, data: pl.DataFrame) -> pl.DataFrame:
        try:
            # ✅ Calculer les métriques SAR dérivées par niveau
            for level in self.levels:
                sar_col = f'sar_value_{level}'
                close_col = f'close_{level}'
                log_return_col = f"log_return_{level}"
                
                # Vérifier que les colonnes existent
                if sar_col in data.columns and close_col in data.columns:
                    try:
                        data = data.with_columns([
                            ((pl.col(sar_col).abs() - pl.col(close_col).abs()).abs() * 100 / pl.col(close_col)).alias(f'sar_distance_{level}'),
                            pl.col(log_return_col).rolling_mean(window_size=3, min_periods=1).alias(f"mom_{level}")
                        ])
                        
                        # NATR normalization
                        natr_col = f'natr_{self.interval}'
                        if natr_col in data.columns:
                            data = data.with_columns([
                                (pl.col(f'sar_distance_{level}') / pl.col(natr_col))
                                .alias(f'sar_atr_{level}')
                            ])
                        else:
                            data = data.with_columns([
                                pl.lit(None, dtype=pl.Float64).alias(f'sar_atr_{level}')
                            ])
                    except Exception:
                        data = data.with_columns([
                            pl.lit(None, dtype=pl.Float64).alias(f'sar_distance_{level}'),
                            pl.lit(None, dtype=pl.Float64).alias(f'sar_atr_{level}')
                        ])
                else:
                    data = data.with_columns([
                        pl.lit(None, dtype=pl.Float64).alias(f'sar_distance_{level}'),
                        pl.lit(None, dtype=pl.Float64).alias(f'sar_atr_{level}')
                    ])
            
            
            data = data.with_columns([
                            (pl.col('sar_distance_1h') / pl.col('sar_distance_4h')).alias('sar_ratio_1h_4h')
                        ])
            
            return data
            
        except Exception:
            null_columns = []
            for level in self.levels:
                null_columns.extend([
                    pl.lit(None, dtype=pl.Float64).alias(f'sar_distance_{level}'),
                    pl.lit(None, dtype=pl.Float64).alias(f'sar_atr_{level}')
                ])
            return data.with_columns(null_columns)

    def _add_macdv_derived(self, data: pl.DataFrame) -> pl.DataFrame:
        try:
            # ✅ Calculer les métriques SAR dérivées par niveau
            for level in self.levels:
                macdv_signal_col = f'macdv_signal_{level}'
                macdv_hist_col = f'macdv_hist_{level}'
                close_col = f'close_{level}'
                log_return_col = f"log_return_{level}"
                
                # Vérifier que les colonnes existent
                if all(col in data.columns for col in [macdv_signal_col, macdv_hist_col, close_col, log_return_col]):
                    try:
                        data = data.with_columns([
                            pl.col(macdv_hist_col).rolling_mean(window_size=3, min_periods=1).alias(f"macdv_hist_liss_{level}")
                        ])
                        
                    except Exception:
                        data = data.with_columns([
                            pl.lit(None, dtype=pl.Float64).alias(f"macdv_hist_liss_{level}"),
                        ])
                else:
                    data = data.with_columns([
                        pl.lit(None, dtype=pl.Float64).alias(f"macdv_hist_liss_{level}"),
                    ])
            
            return data
            
        except Exception:
            null_columns = []
            for level in self.levels:
                null_columns.extend([
                    pl.lit(None, dtype=pl.Float64).alias(f"macdv_hist_liss_{level}"),
                ])
            return data.with_columns(null_columns)
    
    
    def _add_ma_derived(self, data: pl.DataFrame) -> pl.DataFrame:
        try:
            # ✅ Calculer les métriques SAR dérivées par niveau
            for level in self.levels:
                mama_col = f'mama_{level}'
                kama_col = f'fama_{level}'
                close_col = f'close_{level}'
                natr_col = 'natr_1h'
                
                if all(col in data.columns for col in [mama_col, kama_col, close_col, close_col]):
                    try:
                        data = data.with_columns([
                            ((pl.col(mama_col) - pl.col(kama_col))*100 / pl.col(natr_col)).alias(f'mama_v_{level}')
                        ])
                        data = data.with_columns([
                            pl.col(f'mama_v_{level}').rolling_mean(12*3).alias(f'mama_signal_v_{level}')
                        ])
                        
                    except Exception:
                        data = data.with_columns([
                            pl.lit(None, dtype=pl.Float64).alias(f'mama_v_{level}'),
                            pl.lit(None, dtype=pl.Float64).alias(f'mama_signal_v_{level}')
                        ])
                else:
                    data = data.with_columns([
                        pl.lit(None, dtype=pl.Float64).alias(f'mama_v_{level}'),
                        pl.lit(None, dtype=pl.Float64).alias(f'mama_signal_v_{level}')
                    ])
            return data
            
        except Exception:
            null_columns = []
            for level in self.levels:
                null_columns.extend([
                    pl.lit(None, dtype=pl.Float64).alias(f'mama_v_{level}'),
                    pl.lit(None, dtype=pl.Float64).alias(f'mama_signal_v_{level}')
                ])
            return data.with_columns(null_columns)
    
    def _add_ichimoku_derived(self, data: pl.DataFrame) -> pl.DataFrame:
        """Calcule les métriques dérivées Ichimoku normalisées"""
        try:
            for level in self.levels:
                tenkan_col = f'ichimoku_tenkan_{level}'
                kijun_col = f'ichimoku_kijun_{level}'
                senkou_a_col = f'ichimoku_senkou_a_{level}'
                senkou_b_col = f'ichimoku_senkou_b_{level}'
                close_col = 'close'
                natr_col = f'natr_{level}'
                
                # Vérifier que les colonnes Ichimoku existent
                if all(col in data.columns for col in [tenkan_col, kijun_col, senkou_a_col, senkou_b_col]):
                    try:
                        # Épaisseur du nuage (Kumo thickness)
                        data = data.with_columns([
                            (pl.col(senkou_a_col) - pl.col(senkou_b_col)).abs().alias(f'ichimoku_kumo_thickness_{level}')
                        ])
                        
                        # Épaisseur nuage normalisée par prix
                        data = data.with_columns([
                            (pl.col(f'ichimoku_kumo_thickness_{level}') * 100 / pl.col(close_col))
                            .alias(f'ichimoku_kumo_thickness_pct_{level}')
                        ])
                        
                        # Distance prix-Kijun normalisée par NATR
                        if natr_col in data.columns:
                            data = data.with_columns([
                                ((pl.col(close_col) - pl.col(kijun_col)) * 100 / pl.col(natr_col))
                                .alias(f'ichimoku_price_kijun_natr_{level}')
                            ])
                        else:
                            data = data.with_columns([
                                pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_price_kijun_natr_{level}')
                            ])
                        
                        # Distance Tenkan-Kijun normalisée par NATR
                        if natr_col in data.columns:
                            data = data.with_columns([
                                ((pl.col(tenkan_col) - pl.col(kijun_col)) * 100 / pl.col(natr_col))
                                .alias(f'ichimoku_tk_spread_natr_{level}')
                            ])
                        else:
                            data = data.with_columns([
                                pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_tk_spread_natr_{level}')
                            ])
                    
                    except Exception:
                        # En cas d'erreur, créer colonnes nulles
                        data = data.with_columns([
                            pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_kumo_thickness_{level}'),
                            pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_kumo_thickness_pct_{level}'),
                            pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_price_kijun_natr_{level}'),
                            pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_tk_spread_natr_{level}')
                        ])
                else:
                    # Si colonnes Ichimoku manquantes, créer colonnes nulles
                    data = data.with_columns([
                        pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_kumo_thickness_{level}'),
                        pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_kumo_thickness_pct_{level}'),
                        pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_price_kijun_natr_{level}'),
                        pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_tk_spread_natr_{level}')
                    ])
            
            return data
            
        except Exception:
            null_columns = []
            for level in self.levels:
                null_columns.extend([
                    pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_kumo_thickness_{level}'),
                    pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_kumo_thickness_pct_{level}'),
                    pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_price_kijun_natr_{level}'),
                    pl.lit(None, dtype=pl.Float64).alias(f'ichimoku_tk_spread_natr_{level}')
                ])
            return data.with_columns(null_columns)
        
        
        
        
    def apply(self) -> pl.DataFrame:
        try:
            data = self.data
            data = self._add_session(data=data)
            data = self._add_sar_derived(data=data)
            data = self._supp_indicator(data=data)
            data = self._add_zscore(data=data)
            data = self._add_derived_bb(data=data)
            data = self._add_macdv_derived(data=data)
            data = self._add_ma_derived(data=data)
            data = self._add_ichimoku_derived(data=data)
            return data
            
        except Exception:
            return self.data






