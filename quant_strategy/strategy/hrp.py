"""层次风险平价策略（Hierarchical Risk Parity, HRP）

基于层次聚类与自上而下权重分配的风险平价策略，不依赖协方差矩阵求逆。
相比传统风险平价，HRP 对协方差估计误差更稳健，尤其适用于多资产场景。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Tuple, Optional
from scipy.cluster.hierarchy import linkage, dendrogram
from scipy.spatial.distance import squareform

from quant_strategy.config.params import DefaultConfig
from .risk_utils import get_covariance


class HRPStrategy:
    """层次风险平价策略"""
    
    def __init__(
        self,
        window: int = 150,
        rebalance_freq: str = "M",
        cov_estimator: str = "shrinkage",
        linkage_method: str = "ward",
        use_ewma: bool = True,
        weight_bounds: Optional[Tuple[float, float]] = None,
    ):
        """
        Args:
            window: 滚动窗口长度（交易日）
            rebalance_freq: 调仓频率 'W' 周 or 'M' 月
            cov_estimator: 协方差估计方法（"sample" | "ewma" | "shrinkage"）
            linkage_method: 层次聚类方法（"single" | "average" | "ward"）
            use_ewma: 是否对相关估计使用 EWMA（可选）
            weight_bounds: 权重上下限（默认 (0.02, 0.90)）
        """
        self.window = window
        self.rebalance_freq = rebalance_freq
        self.cov_estimator = cov_estimator
        self.linkage_method = linkage_method
        self.use_ewma = use_ewma
        self.weight_bounds = weight_bounds if weight_bounds else (0.02, 0.90)
    
    def calculate_weights(self, price: pd.DataFrame) -> pd.DataFrame:
        """
        计算 HRP 权重
        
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
        w_on_rebal = self._compute_hrp_weights(ret, rebal_dates)
        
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
    
    def _compute_hrp_weights(self, ret: pd.DataFrame, rebal_dates: pd.DatetimeIndex) -> pd.DataFrame:
        """
        在每个调仓日计算 HRP 权重
        
        Args:
            ret: 收益率序列
            rebal_dates: 调仓日期
        
        Returns:
            调仓日权重 DataFrame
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
            
            # 计算协方差与相关矩阵
            cov_matrix = get_covariance(
                window_ret,
                method=self.cov_estimator,
                halflife=DefaultConfig.COV_EWMA_HALFLIFE,
            )
            
            # 转为相关矩阵
            cov_array = cov_matrix.fillna(0).values
            vols = np.sqrt(np.diag(cov_array))
            vols = np.maximum(vols, 1e-8)
            cor_matrix = cov_array / np.outer(vols, vols)
            cor_matrix = pd.DataFrame(cor_matrix, index=cov_matrix.index, columns=cov_matrix.columns)
            
            # HRP 权重分配
            weights = self._hrp_allocation(cov_matrix, cor_matrix, ret.columns)
            
            if weights is not None:
                w_on_rebal_list.append(pd.DataFrame([weights], index=pd.Index([dt]), columns=ret.columns))
        
        if not w_on_rebal_list:
            raise RuntimeError("没有足够的数据进行回测，请增加数据区间或减小窗口期")
        
        return pd.concat(w_on_rebal_list).sort_index()
    
    def _hrp_allocation(
        self, 
        cov_matrix: pd.DataFrame, 
        cor_matrix: pd.DataFrame, 
        assets: pd.Index
    ) -> Optional[np.ndarray]:
        """
        HRP 权重分配算法
        
        Args:
            cov_matrix: 协方差矩阵
            cor_matrix: 相关矩阵
            assets: 资产列表
        
        Returns:
            权重数组
        """
        # 1. 层次聚类（基于距离矩阵）
        dist_matrix = np.clip((1 - cor_matrix.values) / 2, 0, 1)
        dist_condensed = squareform(dist_matrix, checks=False)
        
        try:
            link_matrix = linkage(dist_condensed, method=self.linkage_method)
        except Exception:
            # 聚类失败，退化为等权
            weights = np.ones(len(assets)) / len(assets)
            weights = np.clip(weights, self.weight_bounds[0], self.weight_bounds[1])
            return weights / weights.sum()
        
        # 2. 获取聚类排序（quasi-diagonalization）
        sorted_indices = self._get_quasi_diag_order(link_matrix, len(assets))
        
        # 3. 递归二分法分配权重
        weights = np.ones(len(assets))
        weights = self._recursive_bisection(cov_matrix.values, sorted_indices, weights)
        
        # 4. 应用权重约束并归一化
        weights = np.clip(weights, self.weight_bounds[0], self.weight_bounds[1])
        weights = weights / weights.sum()
        
        return weights
    
    def _get_quasi_diag_order(self, link_matrix: np.ndarray, n_assets: int) -> list:
        """
        从层次聚类树中获取资产的准对角化顺序
        
        Args:
            link_matrix: scipy linkage 矩阵
            n_assets: 资产数量
        
        Returns:
            排序后的资产索引列表
        """
        # 使用 dendrogram 的 leaves 顺序
        dend = dendrogram(link_matrix, no_plot=True)
        return dend['leaves']
    
    def _recursive_bisection(
        self, 
        cov_array: np.ndarray, 
        sorted_indices: list, 
        weights: np.ndarray
    ) -> np.ndarray:
        """
        递归二分法分配权重（HRP 核心算法）
        
        Args:
            cov_array: 协方差矩阵
            sorted_indices: 聚类排序后的资产索引
            weights: 当前权重（递归传递）
        
        Returns:
            分配后的权重
        """
        if len(sorted_indices) == 1:
            return weights
        
        # 二分：左右子簇
        mid = len(sorted_indices) // 2
        left_cluster = sorted_indices[:mid]
        right_cluster = sorted_indices[mid:]
        
        # 计算左右簇的集群方差（inverse-variance weighted）
        left_var = self._cluster_variance(cov_array, left_cluster)
        right_var = self._cluster_variance(cov_array, right_cluster)
        
        # 分配比例：inversely proportional to cluster variance
        total_inv_var = (1.0 / max(left_var, 1e-8)) + (1.0 / max(right_var, 1e-8))
        left_weight = (1.0 / max(left_var, 1e-8)) / total_inv_var
        right_weight = (1.0 / max(right_var, 1e-8)) / total_inv_var
        
        # 分配权重到左右簇
        for idx in left_cluster:
            weights[idx] *= left_weight
        for idx in right_cluster:
            weights[idx] *= right_weight
        
        # 递归处理左右子簇
        weights = self._recursive_bisection(cov_array, left_cluster, weights)
        weights = self._recursive_bisection(cov_array, right_cluster, weights)
        
        return weights
    
    def _cluster_variance(self, cov_array: np.ndarray, cluster_indices: list) -> float:
        """
        计算簇的集群方差（inverse-variance weighted portfolio variance）
        
        Args:
            cov_array: 协方差矩阵
            cluster_indices: 簇内资产索引列表
        
        Returns:
            簇方差
        """
        if len(cluster_indices) == 1:
            return cov_array[cluster_indices[0], cluster_indices[0]]
        
        # 提取子协方差矩阵
        sub_cov = cov_array[np.ix_(cluster_indices, cluster_indices)]
        
        # 逆方差权重
        inv_diag = 1.0 / np.maximum(np.diag(sub_cov), 1e-8)
        w = inv_diag / inv_diag.sum()
        
        # 簇组合方差
        cluster_var = np.dot(w, np.dot(sub_cov, w))
        return float(cluster_var)
    
    def get_strategy_name(self) -> str:
        """返回策略名称"""
        return f"HRP ({self.linkage_method})"
