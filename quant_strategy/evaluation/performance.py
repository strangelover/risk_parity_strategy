"""回测评价模块 - 计算各类绩效指标"""
import numpy as np
import pandas as pd
from typing import Dict, Tuple
from scipy import stats


class PerformanceEvaluator:
    """回测绩效评价器"""
    
    def __init__(self, returns: pd.Series, equity: pd.Series, benchmark_returns: pd.Series | None = None):
        """
        Args:
            returns: 策略日收益序列
            equity: 净值曲线
            benchmark_returns: 基准收益序列（可选）
        """
        self.returns = returns
        self.equity = equity
        self.benchmark_returns = benchmark_returns
        self.trading_days = 252  # 年化交易日
    
    def calculate_all_metrics(self) -> Dict[str, float]:
        """
        计算所有绩效指标
        
        Returns:
            包含所有指标的字典
        """
        metrics = {}
        
        # 基础收益指标
        metrics.update(self._basic_returns())
        
        # 风险指标
        metrics.update(self._risk_metrics())
        
        # 风险调整收益指标
        metrics.update(self._risk_adjusted_returns())
        
        # 回撤指标
        metrics.update(self._drawdown_metrics())
        
        # 交易统计
        metrics.update(self._trading_statistics())
        
        # 相对基准指标
        if self.benchmark_returns is not None:
            metrics.update(self._relative_metrics())
        
        return metrics
    
    def _basic_returns(self) -> Dict[str, float]:
        """基础收益指标"""
        total_return = self.equity.iloc[-1] - 1.0
        n_days = len(self.equity)
        annual_return = (self.equity.iloc[-1]) ** (self.trading_days / n_days) - 1.0 if n_days > 0 else 0.0
        
        return {
            "total_return": total_return,
            "annual_return": annual_return,
            "cumulative_return": total_return,
        }
    
    def _risk_metrics(self) -> Dict[str, float]:
        """风险指标"""
        annual_vol = self.returns.std() * np.sqrt(self.trading_days)
        downside_returns = self.returns[self.returns < 0]
        downside_vol = downside_returns.std() * np.sqrt(self.trading_days) if len(downside_returns) > 0 else 0.0
        
        cvar_series = self.returns[self.returns <= self.returns.quantile(0.05)]
        daily_cvar_95 = float(cvar_series.mean()) if len(cvar_series) > 0 else 0.0
        
        return {
            "annual_volatility": annual_vol,
            "downside_volatility": downside_vol,
            "daily_var_95": float(self.returns.quantile(0.05)),  # 95% VaR
            "daily_cvar_95": daily_cvar_95,  # CVaR
        }
    
    def _risk_adjusted_returns(self) -> Dict[str, float]:
        """风险调整收益指标"""
        ann_ret = (self.equity.iloc[-1]) ** (self.trading_days / len(self.equity)) - 1.0
        ann_vol = self.returns.std() * np.sqrt(self.trading_days)
        
        sharpe = ann_ret / ann_vol if ann_vol > 0 else 0.0
        
        downside_returns = self.returns[self.returns < 0]
        downside_vol = downside_returns.std() * np.sqrt(self.trading_days) if len(downside_returns) > 0 else 0.0
        sortino = ann_ret / downside_vol if downside_vol > 0 else 0.0
        
        # 计算最大回撤
        cummax = self.equity.cummax()
        drawdown = (self.equity - cummax) / cummax
        max_dd = drawdown.min()
        
        calmar = ann_ret / abs(max_dd) if max_dd != 0 else 0.0
        
        return {
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "calmar_ratio": calmar,
        }
    
    def _drawdown_metrics(self) -> Dict[str, float]:
        """回撤指标"""
        cummax = self.equity.cummax()
        drawdown = (self.equity - cummax) / cummax
        
        max_dd = drawdown.min()
        max_dd_duration = self._calculate_max_dd_duration(drawdown)
        avg_dd = drawdown[drawdown < 0].mean() if (drawdown < 0).any() else 0.0
        
        return {
            "max_drawdown": max_dd,
            "max_drawdown_duration": max_dd_duration,
            "average_drawdown": avg_dd,
        }
    
    def _calculate_max_dd_duration(self, drawdown: pd.Series) -> int:
        """计算最大回撤持续期（交易日）"""
        is_dd = drawdown < 0
        dd_periods = []
        current_period = 0
        
        for in_dd in is_dd:
            if in_dd:
                current_period += 1
            else:
                if current_period > 0:
                    dd_periods.append(current_period)
                current_period = 0
        
        if current_period > 0:
            dd_periods.append(current_period)
        
        return max(dd_periods) if dd_periods else 0
    
    def _trading_statistics(self) -> Dict[str, float]:
        """交易统计指标"""
        positive_days = (self.returns > 0).sum()
        negative_days = (self.returns < 0).sum()
        total_days = len(self.returns)
        
        win_rate = positive_days / total_days if total_days > 0 else 0.0
        
        avg_win = float(self.returns[self.returns > 0].mean()) if positive_days > 0 else 0.0
        avg_loss = float(self.returns[self.returns < 0].mean()) if negative_days > 0 else 0.0
        
        profit_factor = abs(avg_win / avg_loss) if avg_loss != 0 else 0.0
        
        return {
            "win_rate": float(win_rate),
            "profit_factor": float(profit_factor),
            "average_win": avg_win,
            "average_loss": avg_loss,
            "total_trades": float(total_days),
        }
    
    def _relative_metrics(self) -> Dict[str, float]:
        """相对基准的指标"""
        if self.benchmark_returns is None:
            return {}
        
        # 对齐索引
        aligned_returns = self.returns.reindex(self.benchmark_returns.index).dropna()
        aligned_benchmark = self.benchmark_returns.reindex(aligned_returns.index)
        
        excess_returns = aligned_returns - aligned_benchmark
        tracking_error = excess_returns.std() * np.sqrt(self.trading_days)
        
        information_ratio = (excess_returns.mean() * self.trading_days) / tracking_error if tracking_error > 0 else 0.0
        
        # Beta和Alpha
        if len(aligned_returns) > 1:
            covariance = np.cov(aligned_returns, aligned_benchmark)[0, 1]
            benchmark_variance = aligned_benchmark.var()
            beta = covariance / benchmark_variance if benchmark_variance > 0 else 0.0
            
            rf_rate = 0.0  # 假设无风险利率为0
            ann_ret = (self.equity.iloc[-1]) ** (self.trading_days / len(self.equity)) - 1.0
            benchmark_ann_ret = (1 + aligned_benchmark.mean()) ** self.trading_days - 1.0
            alpha = ann_ret - (rf_rate + beta * (benchmark_ann_ret - rf_rate))
        else:
            beta = 0.0
            alpha = 0.0
        
        return {
            "information_ratio": information_ratio,
            "tracking_error": tracking_error,
            "beta": beta,
            "alpha": alpha,
        }
    
    def generate_summary(self) -> str:
        """生成绩效摘要文本"""
        metrics = self.calculate_all_metrics()
        
        summary = "=" * 60 + "\n"
        summary += "回测绩效评价报告\n"
        summary += "=" * 60 + "\n\n"
        
        summary += "【收益指标】\n"
        summary += f"  累计收益率: {metrics['total_return']:.2%}\n"
        summary += f"  年化收益率: {metrics['annual_return']:.2%}\n\n"
        
        summary += "【风险指标】\n"
        summary += f"  年化波动率: {metrics['annual_volatility']:.2%}\n"
        summary += f"  下行波动率: {metrics['downside_volatility']:.2%}\n"
        summary += f"  最大回撤: {metrics['max_drawdown']:.2%}\n"
        summary += f"  最大回撤持续期: {metrics['max_drawdown_duration']} 天\n\n"
        
        summary += "【风险调整收益】\n"
        summary += f"  夏普比率: {metrics['sharpe_ratio']:.3f}\n"
        summary += f"  索提诺比率: {metrics['sortino_ratio']:.3f}\n"
        summary += f"  卡玛比率: {metrics['calmar_ratio']:.3f}\n\n"
        
        summary += "【交易统计】\n"
        summary += f"  胜率: {metrics['win_rate']:.2%}\n"
        summary += f"  盈亏比: {metrics['profit_factor']:.3f}\n\n"
        
        if 'beta' in metrics:
            summary += "【相对基准】\n"
            summary += f"  Beta: {metrics['beta']:.3f}\n"
            summary += f"  Alpha: {metrics['alpha']:.2%}\n"
            summary += f"  信息比率: {metrics['information_ratio']:.3f}\n"
        
        summary += "=" * 60 + "\n"
        
        return summary
