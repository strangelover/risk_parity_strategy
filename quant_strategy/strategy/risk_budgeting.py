"""风险配置策略模块 - 根据风险预算分配权重"""
import numpy as np
import pandas as pd
from typing import Dict, Optional
from .risk_parity import RiskParityStrategy


class RiskBudgetingStrategy(RiskParityStrategy):
    """
    风险配置策略 (Risk Budgeting)
    
    与风险平价的区别：
    - 风险平价：所有资产的风险贡献相等（1/n）
    - 风险配置：根据预设的风险预算分配权重，允许战术性资产配置
    
    数学原理：
        RC_i = w_i * σ_i (风险贡献)
        RC_i / Σ(RC_j) = b_i (风险预算占比)
        其中 Σb_i = 1
    """
    
    def __init__(self, window: int = 60, rebalance_freq: str = "M", 
                 use_ewma: bool = True, risk_budgets: Optional[Dict[str, float]] = None,
                 weight_bounds: Optional[tuple] = None):
        """
        Args:
            window: 风险测度窗口（交易日）
            rebalance_freq: 调仓频率 'W' 周 or 'M' 月
            use_ewma: 是否使用EWMA动态波动率（默认True）
            risk_budgets: 风险预算字典 {资产代码: 预算占比}
                         如果为None，则退化为风险平价（等风险预算）
            weight_bounds: 权重约束 (min, max)，如 (0.02, 0.90)
        """
        super().__init__(window, rebalance_freq, use_ewma, use_cov_matrix=False, weight_bounds=weight_bounds)
        self.risk_budgets = risk_budgets
    
    def calculate_weights(self, price: pd.DataFrame) -> pd.DataFrame:
        """
        计算风险配置权重
        
        Args:
            price: 价格数据（index: 日期, columns: 资产代码）
        
        Returns:
            扩展后的权重时间序列（每日权重）
        """
        # 如果没有指定风险预算，退化为风险平价
        if self.risk_budgets is None:
            return super().calculate_weights(price)
        
        # 日收益
        ret = price.pct_change().dropna(how="all")
        
        # 调仓点
        if self.rebalance_freq == "W":
            rebal_dates = ret.resample("W-FRI").last().index
        else:
            rebal_dates = ret.resample("ME").last().index
        
        # 计算波动率（动态EWMA）
        if self.use_ewma:
            vol = ret.ewm(halflife=self.window // 2, min_periods=self.window).std()
        else:
            vol = ret.rolling(self.window).std()
        
        # 在每个调仓点计算权重
        w_on_rebal_list = []
        for dt in rebal_dates:
            if dt not in vol.index:
                continue
            
            current_vol = vol.loc[dt]
            if current_vol.isna().all():
                continue
            
            # 根据风险预算计算权重
            weights = self._compute_budgeting_weights(current_vol, price.columns)
            if weights is not None:
                w_on_rebal_list.append(pd.DataFrame([weights], index=pd.Index([dt]), columns=price.columns))
        
        if not w_on_rebal_list:
            raise RuntimeError("没有足够的数据进行回测，请增加数据区间或减小窗口期")
        
        w_on_rebal = pd.concat(w_on_rebal_list).sort_index()
        
        # 回放：在每次调仓后，直到下一个调仓前使用固定权重
        weights_expanded = []
        dates = ret.index
        
        for i, dt_rebal in enumerate(w_on_rebal.index):
            w = w_on_rebal.loc[dt_rebal]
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
        
        return pd.concat(weights_expanded).sort_index()
    
    def _compute_budgeting_weights(self, volatilities: pd.Series, assets: pd.Index) -> Optional[np.ndarray]:
        """
        根据风险预算计算权重
        
        迭代算法：
        1. 初始权重 w_i = b_i / σ_i
        2. 归一化
        3. 计算实际风险贡献
        4. 调整权重使其匹配预算
        5. 重复直到收敛
        
        Args:
            volatilities: 波动率序列
            assets: 资产代码
        
        Returns:
            权重数组，如果计算失败返回None
        """
        # 提取对应资产的风险预算
        risk_budgets = self.risk_budgets if self.risk_budgets is not None else {}
        budgets = np.array([risk_budgets.get(asset, 1.0/len(assets)) for asset in assets])
        budgets = budgets / budgets.sum()  # 归一化预算
        
        vols = volatilities.values
        vols_array = np.asarray(vols)
        if np.isnan(vols_array).any() or np.any(vols_array <= 0):
            # 处理缺失或无效波动率
            valid_mask = ~np.isnan(vols_array) & (vols_array > 0)
            if not valid_mask.any():
                return None
            # 仅对有效资产计算
            vols_array = np.where(valid_mask, vols_array, 1.0)
        else:
            vols_array = vols_array
        
        # 初始权重：b_i / σ_i
        weights = budgets / vols_array
        weights = weights / weights.sum()
        
        # 应用权重约束
        weights = np.clip(weights, self.weight_bounds[0], self.weight_bounds[1])
        weights = weights / weights.sum()
        
        # 迭代优化（最多50次）
        max_iterations = 50
        tolerance = 1e-6
        
        for _ in range(max_iterations):
            # 计算当前风险贡献
            risk_contrib = weights * vols_array
            risk_contrib_pct = risk_contrib / risk_contrib.sum()
            
            # 检查收敛
            if np.max(np.abs(risk_contrib_pct - budgets)) < tolerance:
                break
            
            # 调整权重：w_new = w_old * (b / RC)
            weights = weights * (budgets / np.maximum(risk_contrib_pct, 1e-10))
            weights = weights / weights.sum()
        
        return weights
    
    def get_strategy_name(self) -> str:
        """返回策略名称"""
        return "风险配置 (Risk Budgeting)"
