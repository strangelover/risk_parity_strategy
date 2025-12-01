"""风险平价策略模块"""
import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple
from scipy.optimize import minimize

from quant_strategy.config.params import DefaultConfig
from .risk_utils import get_covariance


def compute_inverse_vol_weights(ret: pd.DataFrame, window: int, use_ewma: bool = True) -> pd.DataFrame:
    """
    逆波动率权重近似风险平价：w_i ∝ 1/σ_i
    支持动态EWMA波动率计算，对近期数据赋予更高权重
    
    Args:
        ret: 收益率序列
        window: 波动率计算窗口
        use_ewma: 是否使用指数加权移动平均（EWMA），默认True
    
    Returns:
        权重时间序列（index: 调仓日期, columns: 代码）
    """
    if use_ewma:
        # EWMA波动率：半衰期 = window/2，更敏感地捕捉市场变化
        vol = ret.ewm(halflife=window // 2, min_periods=window).std()
    else:
        # 传统滚动窗口波动率
        vol = ret.rolling(window).std()
    
    inv_vol = 1.0 / vol.replace(0, np.nan)
    weights = inv_vol.div(inv_vol.sum(axis=1), axis=0)
    return weights


class RiskParityStrategy:
    """风险平价策略（支持动态波动率）"""
    
    def __init__(self, window: int = 60, rebalance_freq: str = "M", use_ewma: bool = True,
                 use_cov_matrix: bool = True, weight_bounds: Optional[Tuple[float, float]] = None):
        """
        Args:
            window: 风险测度窗口（交易日）
            rebalance_freq: 调仓频率 'W' 周 or 'M' 月
            use_ewma: 是否使用EWMA动态波动率（默认True，更敏感）
            use_cov_matrix: 是否使用协方差矩阵优化（默认True，真实风险平价）
            weight_bounds: 权重约束 (min, max)，默认 (0.02, 0.90) 即单资产权重在2%-90%
        """
        self.window = window
        self.rebalance_freq = rebalance_freq
        self.use_ewma = use_ewma
        self.use_cov_matrix = use_cov_matrix
        self.weight_bounds = weight_bounds if weight_bounds else (0.02, 0.90)
    
    def calculate_weights(self, price: pd.DataFrame) -> pd.DataFrame:
        """
        计算风险平价权重
        
        Args:
            price: 价格数据（index: 日期, columns: 资产代码）
        
        Returns:
            扩展后的权重时间序列（每日权重）
        """
        # 日收益
        ret = price.pct_change().dropna(how="all")
        
        # 调仓点（按频率聚合到周期末）
        if self.rebalance_freq == "W":
            rebal_dates = ret.resample("W-FRI").last().index
        else:
            rebal_dates = ret.resample("ME").last().index
        
        # 计算在每个调仓点的权重
        if self.use_cov_matrix:
            # 使用协方差矩阵优化
            w_on_rebal = self._compute_cov_based_weights(ret, rebal_dates)
        else:
            # 使用简单逆波动率（原有方法）
            w_all = compute_inverse_vol_weights(ret, self.window, use_ewma=self.use_ewma)
            w_on_rebal = w_all.reindex(rebal_dates, method="nearest").dropna(how="all")
            # 应用权重约束
            w_on_rebal = self._apply_weight_bounds(w_on_rebal)
        
        # 回放：在每次调仓后，直到下一个调仓前使用固定权重
        weights_expanded = []
        dates = ret.index
        
        for i, dt_rebal in enumerate(w_on_rebal.index):
            w = w_on_rebal.loc[dt_rebal]
            # 当前区间：从调仓日（含当日之后一个交易日）到下个调仓日前一日
            start_idx = dates.get_indexer([dt_rebal], method="nearest")[0]
            end_idx = (
                dates.get_indexer([w_on_rebal.index[i + 1]], method="nearest")[0] - 1
                if i + 1 < len(w_on_rebal.index)
                else len(dates) - 1
            )
            seg = ret.iloc[start_idx + 1 : end_idx + 1]
            if seg.empty or w.isna().all():
                continue
            
            # 缺失权重置零并归一化
            w = w.fillna(0.0)
            if w.sum() > 0:
                w = w / w.sum()
            
            # 记录每日权重
            w_df = pd.DataFrame(np.tile(w.values, (len(seg), 1)), index=seg.index, columns=w.index)
            weights_expanded.append(w_df)
        
        if not weights_expanded:
            raise RuntimeError("没有足够的数据进行回测，请增加数据区间或减小窗口期")
        
        return pd.concat(weights_expanded).sort_index()
    
    def calculate_returns(self, price: pd.DataFrame, weights: pd.DataFrame) -> pd.Series:
        """
        计算组合收益
        
        Args:
            price: 价格数据
            weights: 权重数据
        
        Returns:
            组合日收益序列
        """
        ret = price.pct_change().dropna(how="all")
        # 对齐权重和收益时间序列
        aligned_ret = ret.reindex(weights.index)
        portfolio_ret = (aligned_ret * weights.values).sum(axis=1)
        return portfolio_ret
    
    def _compute_cov_based_weights(self, ret: pd.DataFrame, rebal_dates: pd.DatetimeIndex) -> pd.DataFrame:
        """
        基于协方差矩阵计算真实风险平价权重
        
        Args:
            ret: 收益率序列
            rebal_dates: 调仓日期
        
        Returns:
            调仓日权重DataFrame
        """
        w_on_rebal_list = []
        
        for dt in rebal_dates:
            if dt not in ret.index:
                continue
            
            idx = ret.index.get_loc(dt)
            if idx < self.window:
                continue
            
            # 获取窗口数据
            window_ret = ret.iloc[max(0, idx - self.window):idx + 1]
            
            # 计算协方差矩阵（统一入口）
            cov_matrix = get_covariance(
                window_ret,
                method=DefaultConfig.COV_ESTIMATOR if self.use_cov_matrix else ("ewma" if self.use_ewma else "sample"),
                halflife=DefaultConfig.COV_EWMA_HALFLIFE,
            )
            
            # 优化权重
            weights = self._optimize_risk_parity_weights(cov_matrix, ret.columns)
            
            if weights is not None:
                w_on_rebal_list.append(pd.DataFrame([weights], index=pd.Index([dt]), columns=ret.columns))
        
        if not w_on_rebal_list:
            raise RuntimeError("没有足够的数据进行回测，请增加数据区间或减小窗口期")
        
        return pd.concat(w_on_rebal_list).sort_index()
    
    def _optimize_risk_parity_weights(self, cov_matrix: pd.DataFrame, assets: pd.Index) -> Optional[np.ndarray]:
        """
        优化风险平价权重（使协方差矩阵）
        
        目标: 使各资产风险贡献相等
        RC_i = w_i * (Σw)_i （边际风险贡献）
        
        Args:
            cov_matrix: 协方差矩阵
            assets: 资产列表
        
        Returns:
            最优权重数组
        """
        n_assets = len(assets)
        
        # 处理缺失值和数值问题
        cov_array = cov_matrix.fillna(0).values
        
        # 确保协方差矩阵正定（添加微小正则化项）
        try:
            np.linalg.cholesky(cov_array)
        except np.linalg.LinAlgError:
            cov_array = cov_array + np.eye(n_assets) * 1e-8
        
        def objective(w):
            """目标函数: 最小化风险贡献的平方差异总和"""
            # 边际风险贡献: MRC_i = (Σw)_i
            marginal_contrib = np.dot(cov_array, w)
            
            # 风险贡献: RC_i = w_i * MRC_i
            risk_contrib = w * marginal_contrib
            
            # 目标: 所有RC_i相等，即最小化其方差
            # 等价于最小化 sum((RC_i - mean(RC))^2)
            mean_rc = risk_contrib.mean()
            return np.sum((risk_contrib - mean_rc) ** 2)
        
        # 约束条件
        constraints = [{'type': 'eq', 'fun': lambda w: np.sum(w) - 1.0}]
        
        # 权重边界
        bounds = tuple((self.weight_bounds[0], self.weight_bounds[1]) for _ in range(n_assets))
        
        # 初始猜测: 逆波动率（更好的起点）
        vols = np.sqrt(np.diag(cov_array))
        inv_vol = 1.0 / np.maximum(vols, 1e-8)
        w0 = inv_vol / inv_vol.sum()
        w0 = np.clip(w0, self.weight_bounds[0], self.weight_bounds[1])
        w0 = w0 / w0.sum()
        
        # 优化
        result = minimize(
            objective,
            w0,
            method='SLSQP',
            bounds=bounds,
            constraints=constraints,
            options={'maxiter': 1000, 'ftol': 1e-9}
        )
        
        if result.success:
            weights = result.x
            weights = weights / weights.sum()  # 确保归一化
            return weights
        else:
            # 优化失败，使用简单逆波动率
            weights = inv_vol / inv_vol.sum()
            weights = np.clip(weights, self.weight_bounds[0], self.weight_bounds[1])
            weights = weights / weights.sum()
            return weights
    
    def _apply_weight_bounds(self, weights: pd.DataFrame) -> pd.DataFrame:
        """
        应用权重约束
        
        Args:
            weights: 原始权重DataFrame
        
        Returns:
            应用约束后的权重DataFrame
        """
        # 裁剪到边界
        weights_clipped = weights.clip(lower=self.weight_bounds[0], upper=self.weight_bounds[1])
        
        # 重新归一化
        weights_normalized = weights_clipped.div(weights_clipped.sum(axis=1), axis=0)
        
        return weights_normalized
    
    def get_strategy_name(self) -> str:
        """返回策略名称"""
        mode = "协方差优化" if self.use_cov_matrix else "逆波动率"
        return f"风险平价 ({mode})"
