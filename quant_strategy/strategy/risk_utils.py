"""风险测度与协方差估计统一模块

提供可配置的协方差估计与风险测度入口函数，以便在策略与评价模块中复用。
遵循模块化与向后兼容设计，不改变现有默认行为。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Union


def get_covariance(
    returns: pd.DataFrame,
    method: str = "sample",
    halflife: int | None = None,
    shrinkage_alpha: float = 0.1,
) -> pd.DataFrame:
    """统一协方差估计入口

    Args:
        returns: 资产日收益矩阵（index=日期，columns=资产）
        method: 协方差估计方法："sample" | "ewma" | "shrinkage"
        halflife: EWMA 半衰期（当 method="ewma" 时生效）
        shrinkage_alpha: 收缩强度（0~1，method="shrinkage" 时使用），默认0.1

    Returns:
        协方差矩阵（index/columns=资产）
    """
    returns = returns.dropna(how="all")
    if returns.empty:
        return pd.DataFrame(np.zeros((0, 0)))

    if method == "ewma":
        # EWMA 协方差：对近期收益赋予更高权重
        hl = max(1, int(halflife or 20))
        # pandas ewm.cov 生成 MultiIndex 结果，这里用滚动窗口最后一块的协方差近似
        cov_all = returns.ewm(halflife=hl, min_periods=hl).cov()
        # 取最后时点的协方差切片
        last_ts = returns.index[-1]
        try:
            cov = cov_all.loc[last_ts]
        except KeyError:
            cov = returns.cov()
        return cov

    if method == "shrinkage":
        # 简化版线性收缩：Sigma = (1 - alpha) * S + alpha * F
        # S = 样本协方差；F = 目标矩阵（对角阵：各资产方差，相关设为0），提高稳健性
        S = returns.cov()
        variances = np.diag(S.values)
        F = np.diag(variances)
        alpha = float(np.clip(shrinkage_alpha, 0.0, 1.0))
        Sigma = (1.0 - alpha) * S.values + alpha * F
        cov = pd.DataFrame(Sigma, index=S.index, columns=S.columns)
        return cov

    # 默认：样本协方差
    return returns.cov()


def get_risk_measure(
    x: Union[pd.Series, pd.DataFrame],
    method: str = "std",
    alpha: float = 0.95,
    annualize: bool = False,
    trading_days: int = 252,
) -> Union[float, pd.Series]:
    """统一风险测度入口

    Args:
        x: 日收益序列或收益矩阵（若为矩阵则按列计算）
        method: "std" | "downside_std" | "cvar"
        alpha: VaR/ES 置信水平（当 method="cvar" 时使用）
        annualize: 是否年化（仅 std/downside_std 场景常用）
        trading_days: 年化交易日（默认252）

    Returns:
        风险值（float 或按列返回 pd.Series）
    """
    if isinstance(x, pd.DataFrame):
        return x.apply(lambda s: get_risk_measure(s, method=method, alpha=alpha, annualize=annualize, trading_days=trading_days))

    s = x.dropna()
    if s.empty:
        return 0.0

    if method == "downside_std":
        downside = s[s < 0]
        val = float(downside.std())
        return val * np.sqrt(trading_days) if annualize else val

    if method == "cvar":
        # 历史 CVaR/ES：VaR 分位以下的平均损失
        var_threshold = float(s.quantile(1.0 - alpha))
        tail = s[s <= var_threshold]
        return float(tail.mean()) if len(tail) > 0 else 0.0

    # 默认：标准差
    val = float(s.std())
    return val * np.sqrt(trading_days) if annualize else val
