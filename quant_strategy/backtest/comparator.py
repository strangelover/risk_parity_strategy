"""策略对比器 - 运行多个策略并生成对比报告"""
import pandas as pd
from typing import Dict, Any, List
from ..backtest.engine import BacktestEngine
from ..evaluation.performance import PerformanceEvaluator


class StrategyComparator:
    """策略对比器 - 运行多个策略并对比结果"""
    
    def __init__(self, price_data: pd.DataFrame):
        """
        Args:
            price_data: 价格数据（所有策略使用相同的价格数据）
        """
        self.price = price_data
        self.strategies = {}  # {策略名称: 策略对象}
        self.results = {}     # {策略名称: 回测结果}
    
    def add_strategy(self, name: str, strategy) -> None:
        """
        添加待对比的策略
        
        Args:
            name: 策略名称
            strategy: 策略对象（需实现 calculate_weights 和 calculate_returns 方法）
        """
        self.strategies[name] = strategy
        print(f"✅ 已添加策略: {name}")
    
    def run_all(self) -> None:
        """运行所有策略回测"""
        print(f"\n{'='*60}")
        print(f"🚀 开始运行策略对比（共{len(self.strategies)}个策略）")
        print(f"{'='*60}\n")
        
        for idx, (name, strategy) in enumerate(self.strategies.items(), 1):
            print(f"[{idx}/{len(self.strategies)}] 运行策略: {name}")
            
            try:
                # 计算权重
                weights = strategy.calculate_weights(self.price)
                print(f"  ✓ 权重计算完成: {weights.shape}")
                
                # 计算收益
                returns = strategy.calculate_returns(self.price, weights)
                print(f"  ✓ 收益计算完成: {len(returns)} 个交易日")
                
                # 运行回测引擎
                engine = BacktestEngine()
                engine.run(self.price, weights, returns)
                
                # 计算绩效指标
                evaluator = PerformanceEvaluator(returns, engine.results['equity']['equity'])
                metrics = evaluator.calculate_all_metrics()
                
                # 保存结果
                self.results[name] = {
                    'price': self.price,
                    'weights': weights,
                    'returns': returns,
                    'equity': engine.results['equity'],
                    'metrics': metrics,
                    'strategy': strategy
                }
                
                print(f"  ✓ 回测完成 - 累计收益: {metrics['total_return']:.2%}, "
                      f"夏普比率: {metrics['sharpe_ratio']:.3f}\n")
                
            except Exception as e:
                print(f"  ❌ 策略运行失败: {e}\n")
                continue
        
        print(f"{'='*60}")
        print(f"✅ 所有策略运行完成！")
        print(f"{'='*60}\n")
    
    def get_comparison_summary(self) -> pd.DataFrame:
        """
        生成策略对比摘要表
        
        Returns:
            对比指标DataFrame（行：策略，列：指标）
        """
        if not self.results:
            raise RuntimeError("请先运行 run_all() 方法")
        
        summary_data = []
        
        for name, result in self.results.items():
            metrics = result['metrics']
            summary_data.append({
                '策略名称': name,
                '累计收益': metrics['total_return'],
                '年化收益': metrics['annual_return'],
                '年化波动率': metrics['annual_volatility'],
                '夏普比率': metrics['sharpe_ratio'],
                '最大回撤': metrics['max_drawdown'],
                '索提诺比率': metrics['sortino_ratio'],
                '卡玛比率': metrics['calmar_ratio'],
                '胜率': metrics['win_rate'],
            })
        
        df = pd.DataFrame(summary_data)
        df = df.set_index('策略名称')
        return df
    
    def get_equity_curves(self) -> pd.DataFrame:
        """
        获取所有策略的净值曲线
        
        Returns:
            净值曲线DataFrame（index: 日期, columns: 策略名称）
        """
        if not self.results:
            raise RuntimeError("请先运行 run_all() 方法")
        
        equity_dict = {}
        for name, result in self.results.items():
            equity_dict[name] = result['equity']['equity']
        
        return pd.DataFrame(equity_dict)
    
    def get_returns_series(self) -> pd.DataFrame:
        """
        获取所有策略的收益序列
        
        Returns:
            收益序列DataFrame（index: 日期, columns: 策略名称）
        """
        if not self.results:
            raise RuntimeError("请先运行 run_all() 方法")
        
        returns_dict = {}
        for name, result in self.results.items():
            returns_dict[name] = result['returns']
        
        return pd.DataFrame(returns_dict)
    
    def print_comparison_summary(self) -> None:
        """打印策略对比摘要"""
        summary = self.get_comparison_summary()
        
        print("\n" + "="*80)
        print("📊 策略对比摘要")
        print("="*80)
        
        # 格式化显示
        print(f"\n{'策略名称':<20} {'累计收益':<12} {'年化收益':<12} {'波动率':<12} {'夏普':<10} {'最大回撤':<12}")
        print("-"*80)
        
        for strategy_name, row in summary.iterrows():
            print(f"{strategy_name:<20} "
                  f"{row['累计收益']:>11.2%} "
                  f"{row['年化收益']:>11.2%} "
                  f"{row['年化波动率']:>11.2%} "
                  f"{row['夏普比率']:>9.3f} "
                  f"{row['最大回撤']:>11.2%}")
        
        print("="*80 + "\n")
