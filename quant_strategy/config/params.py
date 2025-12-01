"""策略参数配置模块

这是统一的参数配置接口，所有默认参数都在这里修改。
修改后直接运行 python main.py 即可使用新参数。
"""
import datetime as dt
from dataclasses import dataclass


# ==================== 全局默认配置 ====================
# 在这里修改默认参数，无需改动 main.py

class DefaultConfig:
    """默认配置参数 - 统一配置接口"""
    
    # ========== 数据源配置 ==========
    # 安全提示：不要在代码中硬编码账号密码！
    # 推荐使用环境变量：export IFIND_USER=your_account
    IFIND_USER = "pylc130"                    # iFinD账号（建议通过环境变量设置）
    IFIND_PASSWORD = "srwsrw2011"                 # iFinD密码（建议通过环境变量设置）
    
    # ========== 资产配置 ==========
    # 全球多资产风险平价组合（经验证可用）
    DEFAULT_ASSETS = [
        # 股票类资产
        "000906.SH",      # 中证800 - A股大中盘
        "000948.CSI",     # 中证港股通综合 - 港股
        "IXIC.GI",        # 纳斯达克综合指数 - 美股科技
        
        # 债券类资产
        "CBA00101.CB",    # 中债新综合财富 - 中国债券
        "TLT.O",          # 美国20年期国债ETF - 美国国债
        
        # 商品类资产
        "SWAU.SCI",       # 申万沪金 - 黄金
    ]
    
    # ========== 资产名称映射 ==========
    ASSET_NAMES = {
        "000906.SH": "中证800",
        "000948.CSI": "中证港股通综合",
        "IXIC.GI": "纳斯达克综合指数",
        "CBA00101.CB": "中债新综合财富",
        "TLT.O": "美国20年期国债ETF",
        "SWAU.SCI": "申万沪金",
    }
    
    # ========== 回测时间配置 ==========
    START_DATE = "2020-03-01"           # 回测开始日期
    END_DATE = "2025-11-10"             # 回测结束日期（固定日期，避免系统时间错误）
    
    # ========== 策略参数配置 ==========
    WINDOW = 150                         # 波动率计算窗口（交易日数）
    REBALANCE_FREQ = "M"                # 调仓频率：'W'=周频，'M'=月频
    USE_EWMA = True                     # 使用EWMA动态波动率（默认开启，更敏感）
    
    # 协方差与风险测度配置
    COV_ESTIMATOR = "shrinkage"        # 可选："sample" | "ewma" | "shrinkage"
    COV_EWMA_HALFLIFE = 60             # EWMA 半衰期
    RISK_MEASURE = "std"               # 可选："std" | "downside_std" | "cvar"
    RISK_CONFIDENCE_LEVEL = 0.95        # VaR/ES 置信水平
    
    # HRP 策略参数
    HRP_LINKAGE_METHOD = "ward"         # 层次聚类方法："single" | "average" | "ward"
    
    # ========== 风险配置策略参数 ==========
    # 风险预算：指定每个资产应承担的风险占比（总和=1.0）
    # 默认配置：债券承担主要风险，股票适当降低
    RISK_BUDGETS = {
        "000906.SH": 0.12,      # A股承担12%风险
        "000948.CSI": 0.12,     # 港股承担12%风险
        "IXIC.GI": 0.16,        # 美股承担16%风险
        "CBA00101.CB": 0.30,    # 中国债券承担30%风险（提升，模拟现金）
        "TLT.O": 0.20,          # 美国国债承担20%风险（提升）
        "SWAU.SCI": 0.10,       # 黄金承担10%风险
    }
    
    # ========== 运行选项配置 ==========
    USE_CACHE = False                   # 是否默认使用缓存数据
    GENERATE_REPORT = True              # 是否默认生成详细报告
    AUTO_EXPORT_CSV = True              # 是否自动导出CSV文件


# ==================== 参数类定义 ====================

@dataclass
class StrategyParams:
    """策略参数配置类"""
    window: int = DefaultConfig.WINDOW
    rebalance: str = DefaultConfig.REBALANCE_FREQ
    use_ewma: bool = DefaultConfig.USE_EWMA
    start_date: str = DefaultConfig.START_DATE
    end_date: str = DefaultConfig.END_DATE


@dataclass
class DataSourceConfig:
    """数据源配置"""
    user: str = DefaultConfig.IFIND_USER
    password: str = DefaultConfig.IFIND_PASSWORD
    default_assets: list | None = None
    
    def __post_init__(self):
        if self.default_assets is None:
            self.default_assets = DefaultConfig.DEFAULT_ASSETS.copy()


def get_asset_name(asset_code: str) -> str:
    """获取资产名称
    
    Args:
        asset_code: 资产代码
    
    Returns:
        资产名称，如果未找到则返回代码本身
    """
    return DefaultConfig.ASSET_NAMES.get(asset_code, asset_code)
