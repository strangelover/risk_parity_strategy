# 量化交易策略回测系统

基于Python的量化交易策略回测框架，支持**风险平价**和**风险配置**策略，集成iFinD数据接口，提供完整的数据管理、策略计算、回测引擎、策略对比和绩效评价功能。

## 项目特性

- ✅ **数据获取**：集成同花顺iFinD接口获取真实市场数据
- ✅ **多策略支持**：风险平价策略（Risk Parity）、风险配置策略（Risk Budgeting）
- ✅ **策略对比**：支持多个策略同时对比，生成HTML对比报告
- ✅ **数据缓存**：支持数据本地缓存，避免重复下载
- ✅ **回测引擎**：完整的回测计算引擎
- ✅ **绩效评价**：16+项量化指标（夏普、索提诺、最大回撤、VaR等）
- ✅ **报告生成**：文本、JSON、HTML报告及可视化图表（净值曲线、回撤曲线、调仓时间线等）
- ✅ **CSV导出**：支持策略对比数据CSV导出
- ✅ **模块化设计**：清晰的代码结构，易于扩展

## 目录结构

```
qodercodes/
├── main.py                    # 主入口文件
├── requirements.txt           # 依赖列表
├── README.md                  # 项目文档
│
├── quant_strategy/            # 核心策略包
│   ├── __init__.py
│   ├── config/                # 配置模块
│   │   ├── params.py          # 策略参数配置
│   │   └── __init__.py
│   ├── data/                  # 数据获取模块
│   │   ├── ifind_fetcher.py   # iFinD数据接口
│   │   └── __init__.py
│   ├── strategy/              # 策略模块
│   │   ├── risk_parity.py     # 风险平价策略
│   │   ├── risk_budgeting.py  # 风险配置策略
│   │   └── __init__.py
│   ├── backtest/              # 回测引擎
│   │   ├── engine.py          # 回测核心引擎
│   │   ├── comparator.py      # 策略对比器
│   │   └── __init__.py
│   ├── evaluation/            # 绩效评价模块
│   │   ├── performance.py     # 绩效指标计算
│   │   └── __init__.py
│   ├── report/                # 报告生成模块
│   │   ├── generator.py       # 报告生成器
│   │   ├── comparison_report.py # 对比报告生成器
│   │   └── __init__.py
│   └── storage/               # 数据存储模块
│       ├── data_storage.py    # 数据缓存管理
│       └── __init__.py
│
├── data_cache/                # 数据缓存目录
│   ├── price/                 # 价格数据缓存
│   ├── results/               # 回测结果缓存
│   ├── reports/               # JSON报告缓存
│   └── csv_exports/           # CSV导出数据
│       └── comparison/        # 策略对比CSV
│
└── reports/                   # 报告输出目录
    ├── report_*.txt           # 文本报告
    ├── report_*.json          # JSON报告
    ├── equity_*.png           # 净值曲线图
    ├── drawdown_*.png         # 回撤曲线图
    ├── returns_dist_*.png     # 收益分布图
    ├── rebalance_*.png        # 调仓时间线图
    └── comparison/            # 策略对比HTML报告
        └── comparison_*.html  # 对比报告
```

## 环境要求

- **Python版本**：3.9+
- **操作系统**：Windows / Linux / macOS
- **iFinD客户端**：需要本地安装同花顺iFinD客户端（用于数据获取）

## 安装说明

### 1. 克隆或下载项目

```bash
cd d:\software\qodercodes
```

### 2. 创建虚拟环境

```bash
# Windows
python -m venv .venv
.\.venv\Scripts\activate

# Linux/macOS
python3 -m venv .venv
source .venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置iFinD SDK（重要）

iFinDPy包需要从本地iFinD客户端安装，步骤如下：

**Windows示例**：
```powershell
# 1. 找到iFinD安装目录（通常为 D:\iFinD 或 C:\iFinD）
# 2. 复制SDK文件到虚拟环境
$ifindPath = "D:\iFinD\temp\THSDataInterface_Windows\bin\x64"
$sitePackages = ".\.venv\Lib\site-packages"

Copy-Item -Path "$ifindPath\iFinDPy.py" -Destination $sitePackages
Copy-Item -Path "$ifindPath\*.dll" -Destination $sitePackages

# 3. 创建路径配置文件
New-Item -Path "$sitePackages\iFinDPy.pth" -ItemType File -Value $ifindPath
```

## 使用方法

### 单策略回测

```bash
# 使用默认参数运行风险平价策略
python main.py

# 指定日期区间
python main.py --start 2023-01-01 --end 2024-11-12

# 使用缓存数据（避免重复下载）
python main.py --use-cache

# 生成详细报告（含图表）
python main.py --report

# 完整示例
python main.py --start 2023-01-01 --end 2024-11-12 --use-cache --report
```

### 策略对比模式

```bash
# 运行策略对比（风险平价 vs 风险配置）
python main.py --compare

# 指定日期区间进行对比
python main.py --compare --start 2023-01-01 --end 2024-11-10

# 对比并生成HTML报告和CSV数据
python main.py --compare --report
```

### 命令行参数

| 参数 | 说明 | 默认值 | 示例 |
|------|------|--------|------|
| `--user` | iFinD账号 | pylc130 | `--user your_account` |
| `--password` | iFinD密码 | srwsrw2011 | `--password your_password` |
| `--assets` | 资产代码列表 | 000906.SH,000948.CSI,... | `--assets 000300.SH,000905.SH` |
| `--start` | 开始日期 | 2015-01-01 | `--start 2023-01-01` |
| `--end` | 结束日期 | 今天 | `--end 2024-12-31` |
| `--window` | 波动率窗口 | 60 | `--window 90` |
| `--rebalance` | 调仓频率 | M（月） | `--rebalance W`（周） |
| `--use-ewma` | 使用EWMA动态波动率 | False | `--use-ewma` |
| `--compare` | 策略对比模式 | False | `--compare` |
| `--report` | 生成详细报告 | False | `--report` |
| `--no-csv` | 不导出CSV | False | `--no-csv` |

### 环境变量配置

可以通过环境变量配置iFinD账号密码：

```bash
# Windows
set IFIND_USER=your_account
set IFIND_PASS=your_password

# Linux/macOS
export IFIND_USER=your_account
export IFIND_PASS=your_password
```

## 输出说明

### 1. 控制台输出

```
使用标的: ['000300.SH', '000905.SH', '000016.SH']
回测完成：
数据区间: 2023-01-03 ~ 2024-11-12  行数=449

绩效指标：
累计收益: -9.03%
年化收益: -6.55%
年化波动: 17.30%
夏普比率: -0.38
最大回撤: -25.37%
```

### 2. 文本报告（report_*.txt）

包含完整的绩效指标：
- 回测基本信息
- 调仓动作统计（调仓次数、平均间隔、近期调仓详情）
- 收益指标（累计收益、年化收益）
- 风险指标（波动率、最大回撤、VaR、CVaR）
- 风险调整收益（夏普比率、索提诺比率、卡玛比率）
- 交易统计（胜率、盈亏比）

### 3. JSON报告（report_*.json）

结构化数据，包含所有指标的JSON格式，便于程序化处理。

### 4. 可视化图表

**单策略回测**：
- **equity_*.png**：策略净值曲线
- **drawdown_*.png**：回撤曲线
- **returns_dist_*.png**：收益分布直方图
- **rebalance_*.png**：调仓时间线（权重变化曲线 + 调仓点标记）

**策略对比**：
- **comparison_*.html**：交互式HTML对比报告，包含：
  - 绩效指标对比表
  - 净值曲线对比图
  - 回撤对比图
  - 年度收益对比图
  - 综合推荐结论

### 5. CSV数据导出

策略对比模式会自动导出CSV文件到 `data_cache/csv_exports/comparison/`：
- **metrics_comparison.csv**：所有策略的绩效指标对比
- **equity_curves.csv**：各策略净值曲线数据
- **returns.csv**：各策略每日收益数据

### 5. 数据缓存

- **price/**：价格数据缓存（.pkl格式）
- **results/**：回测结果缓存（.pkl格式）

## 核心模块说明

### 1. 数据获取（data.ifind_fetcher）

```python
from quant_strategy.data.ifind_fetcher import IFindDataFetcher

with IFindDataFetcher(user, password) as fetcher:
    price = fetcher.fetch_index_close(assets, start_date, end_date)
```

### 2. 策略计算

**风险平价策略**：
```python
from quant_strategy.strategy.risk_parity import RiskParityStrategy

strategy = RiskParityStrategy(window=60, rebalance_freq='M')
weights = strategy.calculate_weights(price)
returns = strategy.calculate_returns(price, weights)
```

**风险配置策略**：
```python
from quant_strategy.strategy.risk_budgeting import RiskBudgetingStrategy

# 自定义风险预算
risk_budgets = {
    '000906.SH': 0.20,  # 中证800配置20%风险
    '000948.CSI': 0.15,  # 全债配置15%风险
    # ... 其他资产
}

strategy = RiskBudgetingStrategy(
    window=60, 
    rebalance_freq='M',
    risk_budgets=risk_budgets
)
weights = strategy.calculate_weights(price)
returns = strategy.calculate_returns(price, weights)
```

### 3. 策略对比

```python
from quant_strategy.backtest.comparator import StrategyComparator
from quant_strategy.strategy.risk_parity import RiskParityStrategy
from quant_strategy.strategy.risk_budgeting import RiskBudgetingStrategy

# 创建对比器
comparator = StrategyComparator(price)

# 添加策略
comparator.add_strategy("风险平价", RiskParityStrategy(window=60))
comparator.add_strategy("风险配置", RiskBudgetingStrategy(window=60, risk_budgets={...}))

# 运行对比
comparator.run_all()
comparator.print_comparison_summary()

# 生成对比报告
from quant_strategy.report.comparison_report import ComparisonReportGenerator
report_gen = ComparisonReportGenerator(comparator)
html_path = report_gen.generate_html_report()
csv_dir = report_gen.export_comparison_csv()
```

### 4. 回测引擎

```python
from quant_strategy.backtest.engine import BacktestEngine

engine = BacktestEngine()
engine.run(price, weights, returns)
engine.print_summary(assets)
```

### 5. 绩效评价

```python
from quant_strategy.evaluation.performance import PerformanceEvaluator

evaluator = PerformanceEvaluator(portfolio_returns, equity)
metrics = evaluator.calculate_all_metrics()
```

### 6. 报告生成

```python
from quant_strategy.report.generator import ReportGenerator

generator = ReportGenerator(results, metrics)
report_files = generator.generate_full_report()
```

### 7. 数据存储

```python
from quant_strategy.storage.data_storage import DataStorage

storage = DataStorage()
storage.save_price_data(price, assets, start_date, end_date)
cached_price = storage.load_price_data(assets, start_date, end_date)
```

## 策略说明

### 风险平价策略（Risk Parity）

风险平价策略是一种资产配置方法，目标是使组合中各资产对总风险的贡献相等。

**核心逻辑**：
- 权重与波动率成反比：`w_i ∝ 1/σ_i`
- 波动率低的资产分配更高权重
- 波动率高的资产分配更低权重

**参数配置**：
- `window`：波动率计算窗口（默认60个交易日）
- `rebalance_freq`：调仓频率（'W'=周频，'M'=月频）
- `use_ewma`：是否使用EWMA动态波动率（默认False）

### 风险配置策略（Risk Budgeting）

风险配置策略是风险平价的扩展版本，允许为不同资产设置不同的风险预算。

**核心逻辑**：
- 每个资产的风险贡献 = 权重 × 波动率
- 通过迭代优化使实际风险贡献匹配目标预算：`RC_i = b_i × σ_portfolio`
- 默认等权风险预算（与风险平价等价）

**参数配置**：
- `window`：波动率计算窗口（默认60个交易日）
- `rebalance_freq`：调仓频率（'W'=周频，'M'=月频）
- `use_ewma`：是否使用EWMA动态波动率（默认False）
- `risk_budgets`：风险预算字典，如 `{'000906.SH': 0.3, '000948.CSI': 0.2, ...}`

**适用场景**：
- 对不同资产类别有明确的风险偏好
- 需要控制单一资产的风险暴露
- 实现更灵活的风险分散配置

## 扩展开发

### 添加新策略

1. 在`quant_strategy/strategy/`目录下创建新策略文件
2. 实现以下接口方法：
   - `calculate_weights(price)`: 计算资产权重
   - `calculate_returns(price, weights)`: 计算策略收益
   - `get_strategy_name()`: 返回策略名称
3. 在对比器中添加策略：`comparator.add_strategy("策略名", strategy)`

### 添加新数据源

1. 在`quant_strategy/data/`目录下创建新数据源文件
2. 实现上下文管理器协议（`__enter__`, `__exit__`）
3. 提供统一的数据获取接口

## 常见问题

### 1. iFinD登录失败

**问题**：`THS_iFinDLogin failed`

**解决方案**：
- 确认本地iFinD客户端已安装
- 检查账号密码是否正确
- 确认SDK文件已正确复制到虚拟环境

### 2. 数据下载失败

**问题**：错误码-4210

**解决方案**：
- 检查资产代码格式（如：000300.SH）
- 确认日期区间合理（开始日期 < 结束日期）
- 检查iFinD客户端是否在线

### 3. 回测数据不足

**问题**：`没有足够的数据进行回测`

**解决方案**：
- 增加数据区间（--start参数提前）
- 减小波动率窗口（--window参数）

## 性能优化建议

1. **使用数据缓存**：添加`--use-cache`参数，避免重复下载
2. **合理设置窗口期**：窗口期越小计算越快，但策略稳定性降低
3. **批量回测**：可修改代码支持多策略并行回测

## 版本历史

- **v1.1.0** (2024-11-19)
  - ✨ 新增风险配置策略（Risk Budgeting）
  - ✨ 新增策略对比功能
  - ✨ 新增HTML对比报告生成
  - ✨ 新增CSV数据导出
  - 🐛 修复类型检查错误
  - 📝 更新文档

- **v1.0.0** (2024-11-13)
  - 初始版本发布
  - 实现风险平价策略
  - 集成iFinD数据接口
  - 完整的回测和报告功能

## 许可证

本项目仅供学习和研究使用。

## 联系方式

如有问题或建议，欢迎通过Issue反馈。

---

**免责声明**：本项目仅供学习研究使用，不构成任何投资建议。实际投资有风险，请谨慎决策。
