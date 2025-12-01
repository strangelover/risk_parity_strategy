"""回测引擎模块"""
import numpy as np
import pandas as pd
from typing import Dict, Optional
from ..evaluation.performance import PerformanceEvaluator
from ..report.generator import ReportGenerator


class BacktestEngine:
    """回测引擎"""
    
    def __init__(self):
        self.results = {}
        self.evaluator: Optional[PerformanceEvaluator] = None
        self.report_generator: Optional[ReportGenerator] = None
    
    def run(self, price: pd.DataFrame, weights: pd.DataFrame, returns: pd.Series) -> Dict[str, pd.DataFrame]:
        """
        执行回测
        
        Args:
            price: 价格数据
            weights: 权重数据
            returns: 组合收益序列
        
        Returns:
            包含收益、净值、权重的字典
        """
        equity = (1.0 + returns).cumprod()
        
        self.results = {
            "returns": returns.to_frame("portfolio"),
            "equity": equity.to_frame("equity"),
            "weights": weights,
            "price": price
        }
        
        # 创建评价器
        self.evaluator = PerformanceEvaluator(returns, equity)
        
        return self.results
    
    def get_performance_metrics(self) -> Dict[str, float]:
        """
        计算绩效指标
        
        Returns:
            绩效指标字典
        """
        if not self.results:
            raise RuntimeError("请先运行回测")
        
        if self.evaluator is None:
            returns = self.results["returns"]["portfolio"]
            equity = self.results["equity"]["equity"]
            self.evaluator = PerformanceEvaluator(returns, equity)
        
        return self.evaluator.calculate_all_metrics()
    
    def print_summary(self, assets: list):
        """打印回测摘要"""
        if not self.results:
            raise RuntimeError("请先运行回测")
        
        price = self.results["price"]
        metrics = self.get_performance_metrics()
        
        print("\n回测完成：")
        print(f"数据区间: {price.index.min().date()} ~ {price.index.max().date()}  行数={len(price)}")
        print(f"初始收盘（首行）:\n{price.iloc[0]}")
        print(f"末尾收盘（末行）:\n{price.iloc[-1]}")
        
        print("\n绩效指标：")
        print(f"累计收益: {metrics['total_return']:.2%}")
        print(f"年化收益: {metrics['annual_return']:.2%}")
        print(f"年化波动: {metrics['annual_volatility']:.2%}")
        print(f"夏普比率: {metrics['sharpe_ratio']:.2f}")
        print(f"最大回撤: {metrics['max_drawdown']:.2%}")
        
        print("\n最近权重（最后 5 个交易日）：")
        print(self.results["weights"].tail(5))
    
    def generate_report(self, output_dir: str = "./reports") -> Dict[str, str]:
        """
        生成完整报告
        
        Args:
            output_dir: 报告输出目录
        
        Returns:
            报告文件路径字典
        """
        if not self.results:
            raise RuntimeError("请先运行回测")
        
        metrics = self.get_performance_metrics()
        
        if self.report_generator is None:
            self.report_generator = ReportGenerator(self.results, metrics)
        
        return self.report_generator.generate_full_report(output_dir)
