"""
量化交易策略框架

这是一个模块化的量化交易策略回测系统，提供从数据获取到报告生成的完整工作流。

主要模块：
-----------
config : 配置模块
    策略参数和数据源配置
    
data : 数据获取模块
    支持iFinD等数据源接口
    
strategy : 策略模块
    风险平价等量化策略实现
    
backtest : 回测引擎
    策略回测计算引擎
    
evaluation : 绩效评价模块
    16+项量化绩效指标计算
    
report : 报告生成模块
    文本、JSON报告及可视化图表生成
    
storage : 数据存储模块
    数据缓存和持久化管理

使用示例：
----------
>>> from quant_strategy.data.ifind_fetcher import IFindDataFetcher
>>> from quant_strategy.strategy.risk_parity import RiskParityStrategy
>>> from quant_strategy.backtest.engine import BacktestEngine
>>> 
>>> # 获取数据
>>> with IFindDataFetcher(user, password) as fetcher:
...     price = fetcher.fetch_index_close(assets, start_date, end_date)
>>> 
>>> # 计算策略
>>> strategy = RiskParityStrategy(window=60, rebalance_freq='M')
>>> weights = strategy.calculate_weights(price)
>>> returns = strategy.calculate_returns(price, weights)
>>> 
>>> # 运行回测
>>> engine = BacktestEngine()
>>> engine.run(price, weights, returns)
>>> engine.print_summary(assets)

Version:
--------
1.0.0
"""
__version__ = "1.0.0"
