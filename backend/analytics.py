"""
Analytics engine for computing quantitative metrics.
"""
import pandas as pd
import numpy as np
from scipy import stats
from statsmodels.tsa.stattools import adfuller
from statsmodels.regression.linear_model import OLS
from sklearn.linear_model import HuberRegressor
from typing import Dict, Tuple, Optional, List
import logging

logger = logging.getLogger(__name__)


class AnalyticsEngine:
    """Engine for computing various quantitative analytics."""
    
    @staticmethod
    def compute_price_stats(df: pd.DataFrame) -> Dict:
        """Compute basic price statistics."""
        if df.empty or 'price' not in df.columns:
            return {}
        
        prices = df['price'].values
        returns = np.diff(prices) / prices[:-1]
        
        return {
            'mean': float(np.mean(prices)),
            'std': float(np.std(prices)),
            'min': float(np.min(prices)),
            'max': float(np.max(prices)),
            'median': float(np.median(prices)),
            'mean_return': float(np.mean(returns)) if len(returns) > 0 else 0.0,
            'volatility': float(np.std(returns)) if len(returns) > 0 else 0.0,
            'skewness': float(stats.skew(returns)) if len(returns) > 0 else 0.0,
            'kurtosis': float(stats.kurtosis(returns)) if len(returns) > 0 else 0.0,
        }
    
    @staticmethod
    def compute_spread(series1: pd.Series, series2: pd.Series, 
                      hedge_ratio: float = 1.0) -> pd.Series:
        """Compute spread between two price series."""
        if len(series1) != len(series2):
            # Align series
            aligned = pd.DataFrame({'s1': series1, 's2': series2}).dropna()
            if aligned.empty:
                return pd.Series()
            series1 = aligned['s1']
            series2 = aligned['s2']
        
        return series1 - hedge_ratio * series2
    
    @staticmethod
    def compute_ols_hedge_ratio(series1: pd.Series, series2: pd.Series) -> Dict:
        """Compute hedge ratio using OLS regression."""
        if len(series1) < 2 or len(series2) < 2:
            return {'hedge_ratio': 1.0, 'r_squared': 0.0, 'intercept': 0.0}
        
        # Align series
        aligned = pd.DataFrame({'s1': series1, 's2': series2}).dropna()
        if len(aligned) < 2:
            return {'hedge_ratio': 1.0, 'r_squared': 0.0, 'intercept': 0.0}
        
        x = aligned['s2'].values.reshape(-1, 1)
        y = aligned['s1'].values
        
        try:
            model = OLS(y, x).fit()
            hedge_ratio = float(model.params[0])
            r_squared = float(model.rsquared)
            intercept = 0.0  # OLS without intercept
        except Exception as e:
            logger.error(f"OLS regression error: {e}")
            return {'hedge_ratio': 1.0, 'r_squared': 0.0, 'intercept': 0.0}
        
        return {
            'hedge_ratio': hedge_ratio,
            'r_squared': r_squared,
            'intercept': intercept
        }
    
    @staticmethod
    def compute_robust_hedge_ratio(series1: pd.Series, series2: pd.Series, 
                                   method: str = 'huber') -> Dict:
        """Compute hedge ratio using robust regression."""
        if len(series1) < 2 or len(series2) < 2:
            return {'hedge_ratio': 1.0, 'r_squared': 0.0}
        
        aligned = pd.DataFrame({'s1': series1, 's2': series2}).dropna()
        if len(aligned) < 2:
            return {'hedge_ratio': 1.0, 'r_squared': 0.0}
        
        x = aligned['s2'].values.reshape(-1, 1)
        y = aligned['s1'].values
        
        try:
            if method == 'huber':
                model = HuberRegressor(epsilon=1.35)
                model.fit(x, y)
                hedge_ratio = float(model.coef_[0])
                
                # Compute R-squared
                y_pred = model.predict(x)
                ss_res = np.sum((y - y_pred) ** 2)
                ss_tot = np.sum((y - np.mean(y)) ** 2)
                r_squared = float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0
            else:
                # Theil-Sen estimator
                try:
                    from scipy.stats import theilslopes
                    slope, intercept, _, _ = theilslopes(y, x.ravel())
                    hedge_ratio = float(slope)
                    r_squared = 0.0  # Theil-Sen doesn't have R-squared
                except ImportError:
                    # Fallback to median slope if theilslopes not available
                    hedge_ratio = float(np.median(np.diff(y) / np.diff(x.ravel()))) if len(x) > 1 else 1.0
                    r_squared = 0.0
        except Exception as e:
            logger.error(f"Robust regression error: {e}")
            return {'hedge_ratio': 1.0, 'r_squared': 0.0}
        
        return {
            'hedge_ratio': hedge_ratio,
            'r_squared': r_squared
        }
    
    @staticmethod
    def compute_zscore(series: pd.Series, window: int = 60) -> pd.Series:
        """Compute rolling z-score."""
        if len(series) < window:
            return pd.Series(index=series.index, dtype=float)
        
        rolling_mean = series.rolling(window=window, min_periods=1).mean()
        rolling_std = series.rolling(window=window, min_periods=1).std()
        
        zscore = (series - rolling_mean) / rolling_std
        zscore = zscore.replace([np.inf, -np.inf], np.nan)
        
        return zscore
    
    @staticmethod
    def compute_adf_test(series: pd.Series) -> Dict:
        """Perform Augmented Dickey-Fuller test for stationarity."""
        if len(series) < 10:
            return {
                'adf_statistic': 0.0,
                'pvalue': 1.0,
                'is_stationary': False,
                'critical_values': {}
            }
        
        series_clean = series.dropna()
        if len(series_clean) < 10:
            return {
                'adf_statistic': 0.0,
                'pvalue': 1.0,
                'is_stationary': False,
                'critical_values': {}
            }
        
        try:
            result = adfuller(series_clean, autolag='AIC')
            adf_statistic = float(result[0])
            pvalue = float(result[1])
            critical_values = {k: float(v) for k, v in result[4].items()}
            is_stationary = pvalue < 0.05
            
            return {
                'adf_statistic': adf_statistic,
                'pvalue': pvalue,
                'is_stationary': is_stationary,
                'critical_values': critical_values
            }
        except Exception as e:
            logger.error(f"ADF test error: {e}")
            return {
                'adf_statistic': 0.0,
                'pvalue': 1.0,
                'is_stationary': False,
                'critical_values': {}
            }
    
    @staticmethod
    def compute_rolling_correlation(series1: pd.Series, series2: pd.Series, 
                                   window: int = 60) -> pd.Series:
        """Compute rolling correlation between two series."""
        if len(series1) < window or len(series2) < window:
            return pd.Series(dtype=float)
        
        aligned = pd.DataFrame({'s1': series1, 's2': series2}).dropna()
        if len(aligned) < window:
            return pd.Series(dtype=float)
        
        return aligned['s1'].rolling(window=window).corr(aligned['s2'])
    
    @staticmethod
    def compute_kalman_hedge_ratio(series1: pd.Series, series2: pd.Series) -> pd.Series:
        """Compute dynamic hedge ratio using Kalman Filter (simplified)."""
        if len(series1) < 10 or len(series2) < 10:
            return pd.Series()
        
        aligned = pd.DataFrame({'s1': series1, 's2': series2}).dropna()
        if len(aligned) < 10:
            return pd.Series()
        
        # Simplified Kalman Filter implementation
        # State: hedge ratio
        # Measurement: series1
        # Observation: series2
        
        hedge_ratios = []
        state = 1.0  # Initial hedge ratio
        P = 1.0  # State uncertainty
        Q = 0.01  # Process noise
        R = 0.1  # Measurement noise
        
        for i in range(len(aligned)):
            s2 = aligned['s2'].iloc[i]
            s1 = aligned['s1'].iloc[i]
            
            # Prediction step
            P = P + Q
            
            # Update step
            K = P / (P + R)  # Kalman gain
            residual = s1 - state * s2
            state = state + K * residual / s2 if s2 != 0 else state
            P = (1 - K) * P
            
            hedge_ratios.append(state)
        
        return pd.Series(hedge_ratios, index=aligned.index)
    
    @staticmethod
    def compute_minute_wise_stats(df: pd.DataFrame, timeframe: str = '1m') -> pd.DataFrame:
        """Compute statistics for each minute."""
        if df.empty or 'timestamp' not in df.columns:
            return pd.DataFrame()
        
        df = df.copy()
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms')
        df = df.set_index('datetime')
        
        timeframe_map = {
            '1m': '1T',
            '5m': '5T'
        }
        freq = timeframe_map.get(timeframe, '1T')
        
        resampled = df.resample(freq).agg({
            'price': ['first', 'last', 'max', 'min', 'mean', 'std', 'count'],
            'quantity': 'sum'
        })
        
        resampled.columns = ['open', 'close', 'high', 'low', 'mean_price', 'std_price', 'tick_count', 'volume']
        resampled = resampled.reset_index()
        
        # Compute returns
        resampled['returns'] = resampled['close'].pct_change()
        resampled['volatility'] = resampled['returns'].rolling(10, min_periods=1).std()
        
        return resampled

