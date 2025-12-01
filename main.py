""" 主入口 - 风险平价策略回测"""
import os
import sys
import argparse
import pandas as pd

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from quant_strategy.config.params import StrategyParams, DefaultConfig
from quant_strategy.data.ifind_fetcher import IFindDataFetcher
from quant_strategy.strategy.risk_parity import RiskParityStrategy
from quant_strategy.strategy.risk_budgeting import RiskBudgetingStrategy
from quant_strategy.strategy.hrp import HRPStrategy
from quant_strategy.backtest.engine import BacktestEngine
from quant_strategy.backtest.comparator import StrategyComparator
from quant_strategy.report.comparison_report import ComparisonReportGenerator
from quant_strategy.storage.data_storage import DataStorage


def run_backtest(user: str, password: str, assets: list, params: StrategyParams, 
                 generate_report: bool = False, export_csv: bool = True) -> None:
    """
    运行风险平价策略回测
    
    Args:
        user: iFinD账号
        password: iFinD密码
        assets: 资产代码列表
        params: 策略参数
        generate_report: 是否生成详细报告
        export_csv: 是否导出CSV文件
    """
    # 验证账号密码
    if not user or not password:
        print("⚠️  警告: 未设置iFinD账号密码！")
        print("请通过以下方式之一设置：")
        print("  1. 环境变量: export IFIND_USER=your_account")
        print("  2. 命令行参数: --user your_account --password your_password")
        print("  3. 配置文件: quant_strategy/config/params.py")
        return
    
    print(f"使用标的: {assets}")
    print(f"回测区间: {params.start_date} ~ {params.end_date}")
    print(f"波动率窗口: {params.window}天")
    
    # 初始化存储
    storage = DataStorage()
    
    # 1. 计算数据下载区间（需要提前 window 天以计算波动率）
    backtest_start = pd.to_datetime(params.start_date)
    
    # 数据下载区间要提前 window*2天（留出充裕，考虑非交易日）
    data_start = str(backtest_start - pd.Timedelta(days=params.window * 2))[:10]
    data_end = params.end_date
    
    print(f"📅 数据下载区间: {data_start} ~ {data_end} (提前{params.window}天以计算波动率)")
    
    # 2. 获取数据 - 智能加载或增量更新
    def fetch_data(codes, start, end):
        with IFindDataFetcher(user, password) as fetcher:
            return fetcher.fetch_index_close(codes, start, end)
    
    price = storage.load_or_update_price_data(assets, data_start, data_end, fetch_data)
    
    # 注：load_or_update_price_data 已经包含了保存逻辑，无需再次保存
    
    # 3. 裁剪到回测区间（保留全部数据用于策略计算）
    print(f"📊 原始数据: {str(price.index[0])[:10]} ~ {str(price.index[-1])[:10]} (共{len(price)}行)")
    
    # 4. 计算策略权重（使用EWMA动态波动率）
    strategy = RiskParityStrategy(window=params.window, rebalance_freq=params.rebalance, use_ewma=params.use_ewma)
    weights = strategy.calculate_weights(price)
    returns = strategy.calculate_returns(price, weights)
    
    print(f"✅ 实际回测: {str(weights.index[0])[:10]} ~ {str(weights.index[-1])[:10]} (共{len(weights)}行)")
    
    # 5. 运行回测
    engine = BacktestEngine()
    engine.run(price, weights, returns)
    
    # 6. 输出结果
    engine.print_summary(assets)
    
    # 7. 生成详细报告（可选）
    if generate_report:
        print("\n📊 正在生成HTML报告...")
        report_files = engine.generate_report()
        print(f"\n✅ 报告已生成: {report_files.get('html_report')}")
    
    # 8. 保存回测结果
    storage.save_backtest_results(engine.results, "risk_parity", auto_export_csv=export_csv)


def run_comparison(user: str, password: str, assets: list, params: StrategyParams, 
                   generate_report: bool = True, export_csv: bool = True) -> None:
    """
    运行策略对比
    
    Args:
        user: iFinD账号
        password: iFinD密码
        assets: 资产代码列表
        params: 策略参数
        generate_report: 是否生成对比报告
        export_csv: 是否导出CSV文件
    """
    # 验证账号密码
    if not user or not password:
        print("⚠️  警告: 未设置iFinD账号密码！")
        print("请通过以下方式之一设置：")
        print("  1. 环境变量: export IFIND_USER=your_account")
        print("  2. 命令行参数: --user your_account --password your_password")
        print("  3. 配置文件: quant_strategy/config/params.py")
        return
    
    print("\n" + "="*80)
    print("🔬 策略对比模式")
    print("="*80)
    print(f"使用标的: {assets}")
    print(f"回测区间: {params.start_date} ~ {params.end_date}")
    print(f"波动率窗口: {params.window}天")
    
    # 初始化存储
    storage = DataStorage()
    
    # 1. 获取数据
    backtest_start = pd.to_datetime(params.start_date)
    data_start = str(backtest_start - pd.Timedelta(days=params.window * 2))[:10]
    data_end = params.end_date
    
    print(f"📅 数据下载区间: {data_start} ~ {data_end}\n")
    
    def fetch_data(codes, start, end):
        with IFindDataFetcher(user, password) as fetcher:
            return fetcher.fetch_index_close(codes, start, end)
    
    price = storage.load_or_update_price_data(assets, data_start, data_end, fetch_data)
    print(f"📊 数据加载完成: {str(price.index[0])[:10]} ~ {str(price.index[-1])[:10]} (共{len(price)}行)\n")
    
    # 2. 创建策略对比器
    comparator = StrategyComparator(price)
    
    # 3. 添加待对比的策略
    # 策略1: 风险平价
    rp_strategy = RiskParityStrategy(
        window=params.window, 
        rebalance_freq=params.rebalance, 
        use_ewma=params.use_ewma
    )
    comparator.add_strategy("风险平价", rp_strategy)
    
    # 策略2: 风险配置
    rb_strategy = RiskBudgetingStrategy(
        window=params.window, 
        rebalance_freq=params.rebalance, 
        use_ewma=params.use_ewma,
        risk_budgets=DefaultConfig.RISK_BUDGETS
    )
    comparator.add_strategy("风险配置", rb_strategy)
    
    # 策略3: HRP 层次风险平价
    hrp_strategy = HRPStrategy(
        window=params.window,
        rebalance_freq=params.rebalance,
        cov_estimator=DefaultConfig.COV_ESTIMATOR,
        linkage_method=DefaultConfig.HRP_LINKAGE_METHOD,
        use_ewma=params.use_ewma,
    )
    comparator.add_strategy("HRP", hrp_strategy)
    
    # 4. 运行所有策略
    comparator.run_all()
    
    # 5. 打印对比摘要
    comparator.print_comparison_summary()
    
    # 6. 生成对比报告
    if generate_report:
        print("📊 正在生成策略对比报告...")
        report_gen = ComparisonReportGenerator(comparator)
        html_path = report_gen.generate_html_report()
        print(f"✅ HTML对比报告: {html_path}")
    
    # 7. 导出CSV
    if export_csv:
        report_gen = ComparisonReportGenerator(comparator)
        csv_dir = report_gen.export_comparison_csv()
        print(f"✅ CSV数据已导出: {csv_dir}")


def parse_args(argv: list):
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="iFinD 风险平价策略回测 & 策略对比系统",
        epilog="示例: python main.py --start 2023-01-01 --end 2024-11-10 --report \n"
               "对比示例: python main.py --compare"
    )
    parser.add_argument("--user", type=str, default=os.getenv("IFIND_USER", DefaultConfig.IFIND_USER), help="iFinD 账号")
    parser.add_argument("--password", type=str, default=os.getenv("IFIND_PASS", DefaultConfig.IFIND_PASSWORD), help="iFinD 密码")
    parser.add_argument(
        "--assets",
        type=str,
        default=",".join(DefaultConfig.DEFAULT_ASSETS),
        help="指数代码，逗号分隔（示例：000300.SH,000905.SH,000016.SH）",
    )
    parser.add_argument("--start", type=str, default=DefaultConfig.START_DATE, help="开始日期 YYYY-MM-DD")
    parser.add_argument("--end", type=str, default=DefaultConfig.END_DATE, help="结束日期 YYYY-MM-DD")
    parser.add_argument("--window", type=int, default=DefaultConfig.WINDOW, help="风险测度窗口（交易日）")
    parser.add_argument("--rebalance", type=str, default=DefaultConfig.REBALANCE_FREQ, choices=["W", "M"], help="调仓频率：W=周，M=月")
    parser.add_argument("--use-ewma", action="store_true", default=DefaultConfig.USE_EWMA, help="使用EWMA动态波动率（更敏感）")
    parser.add_argument("--report", action="store_true", default=DefaultConfig.GENERATE_REPORT, help="生成HTML报告")
    parser.add_argument("--no-report", action="store_true", help="禁用HTML报告生成")
    parser.add_argument("--no-csv", action="store_true", help="禁用CSV导出")
    
    # 新增：对比模式
    parser.add_argument("--compare", action="store_true", help="运行策略对比模式（风险平价 vs 风险配置 vs HRP）")
    
    args = parser.parse_args(argv)

    sp = StrategyParams(window=args.window, rebalance=args.rebalance, use_ewma=args.use_ewma, start_date=args.start, end_date=args.end)
    assets = [s.strip() for s in args.assets.split(",") if s.strip()]
    
    # 报告生成：优先级 --no-report > --report > 默认配置
    gen_report = (args.report or DefaultConfig.GENERATE_REPORT) and not args.no_report
    export_csv = not args.no_csv and DefaultConfig.AUTO_EXPORT_CSV
    
    return args.user, args.password, assets, sp, gen_report, export_csv, args.compare


if __name__ == "__main__":
    user, password, assets, sp, gen_report, export_csv, compare_mode = parse_args(sys.argv[1:])
    
    if compare_mode:
        # 策略对比模式
        run_comparison(user, password, assets, sp, gen_report, export_csv)
    else:
        # 单策略回测模式
        run_backtest(user, password, assets, sp, gen_report, export_csv)
