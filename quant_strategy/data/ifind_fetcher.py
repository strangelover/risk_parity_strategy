"""数据获取模块 - iFinD接口（支持并行获取和数据验证）"""
from typing import List, Any, Callable, Dict, Optional
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

try:
    from iFinDPy import THS_iFinDLogin, THS_iFinDLogout, THS_HistoryQuotes, THS_Trans2DataFrame  # type: ignore
    IFIND_AVAILABLE = True
except Exception:
    IFIND_AVAILABLE = False
    THS_iFinDLogin: Any = None
    THS_iFinDLogout: Any = None
    THS_HistoryQuotes: Any = None
    THS_Trans2DataFrame: Any = None


class DataValidator:
    """数据质量验证器"""
    
    @staticmethod
    def validate_price_data(df: pd.DataFrame, codes: List[str]) -> Dict[str, Any]:
        """
        验证价格数据质量
        
        Args:
            df: 价格DataFrame
            codes: 预期的资产代码列表
        
        Returns:
            验证结果字典
        """
        issues = []
        warnings = []
        
        # 1. 检查缺失值
        missing_pct = df.isnull().sum() / len(df)
        if (missing_pct > 0.1).any():
            issues.append(f"严重缺失: {missing_pct[missing_pct > 0.1].to_dict()}")
        elif (missing_pct > 0.05).any():
            warnings.append(f"轻微缺失: {missing_pct[missing_pct > 0.05].to_dict()}")
        
        # 2. 检查异常波动（单日涨跌幅 > 50%，可能是数据错误）
        returns = df.pct_change()
        extreme_moves = (returns.abs() > 0.5).sum()
        if extreme_moves.any():
            warnings.append(f"存在异常波动: {extreme_moves[extreme_moves > 0].to_dict()}")
        
        # 3. 检查数据完整性
        missing_codes = set(codes) - set(df.columns)
        if missing_codes:
            issues.append(f"资产缺失: {missing_codes}")
        
        # 4. 检查数据量
        if len(df) < 50:
            warnings.append(f"数据量较少: {len(df)} 行")
        
        # 5. 检查零值或负值（价格不应为负）
        negative_values = (df <= 0).sum()
        if negative_values.any():
            issues.append(f"存在非正值: {negative_values[negative_values > 0].to_dict()}")
        
        return {
            'is_valid': len(issues) == 0,
            'is_warning': len(warnings) > 0,
            'issues': issues,
            'warnings': warnings,
            'data_points': len(df),
            'date_range': (str(df.index.min()), str(df.index.max())) if len(df) > 0 else None,
            'missing_rate': missing_pct.to_dict()
        }


class IFindDataFetcher:
    """iFinD数据获取器（支持并行下载）"""
    
    def __init__(self, user: str, password: str, max_workers: int = 5, enable_validation: bool = True):
        """
        Args:
            user: iFinD账号
            password: iFinD密码
            max_workers: 并行下载线程数（默认5）
            enable_validation: 是否启用数据验证（默认True）
        """
        self.user = user
        self.password = password
        self.max_workers = max_workers
        self.enable_validation = enable_validation
        self._logged_in = False
    
    def login(self) -> None:
        """登录iFinD"""
        if not IFIND_AVAILABLE:
            raise RuntimeError(
                "未检测到 iFinD Python 接口。请安装并启用 iFinD 的 Python SDK（iFinDPy），并确保本机已登录 iFinD 客户端。"
            )
        ret_code = THS_iFinDLogin(self.user, self.password)
        if ret_code != 0:
            raise RuntimeError(f"iFinD 登录失败，返回码：{ret_code}")
        self._logged_in = True
    
    def logout(self) -> None:
        """登出iFinD"""
        if IFIND_AVAILABLE and self._logged_in:
            try:
                THS_iFinDLogout()
                self._logged_in = False
            except Exception:
                pass
    
    def _fetch_single_code(self, code: str, start: str, end: str, retry_count: int = 0) -> tuple:
        """
        获取单个资产的数据（内部方法，用于并行调用）
        
        Args:
            code: 资产代码
            start: 开始日期
            end: 结束日期
            retry_count: 当前重试次数
        
        Returns:
            (code, DataFrame) 或 (code, None) 如果失败
        """
        max_retries = 3
        
        try:
            # THS_HistoryQuotes: 代码、指标、参数字符串、开始时间、结束时间
            # 参数：Interval:D 日频, CPS:1 复权, baseDate:1900-01-01, fill:Previous 前填充
            res = THS_HistoryQuotes(code, "close", "Interval:D,CPS:1,baseDate:1900-01-01,fill:Previous", start, end)
            # 使用 iFinD 提供的官方转换函数
            df = THS_Trans2DataFrame(res)
            
            if df is None or df.empty:
                raise RuntimeError(f"代码 {code} 在区间 {start}~{end} 无数据")
            
            # 规范列名（iFinD 返回的列名为 time 和 close）
            if "time" not in df.columns or "close" not in df.columns:
                raise RuntimeError(f"返回数据列异常：{df.columns.tolist()}")
            
            df = df[["time", "close"]].copy()
            df["time"] = pd.to_datetime(df["time"]).dt.tz_localize(None)  # type: ignore
            df = df.set_index("time").sort_index()
            df = df.rename(columns={"close": code})
            
            print(f"✅ {code} 下载完成 ({len(df)} 行)")
            return (code, df)
            
        except Exception as e:
            if retry_count < max_retries:
                wait_time = 2 ** retry_count  # 指数退避：1s, 2s, 4s
                print(f"⚠️  {code} 下载失败，{wait_time}秒后重试 ({retry_count + 1}/{max_retries})...")
                time.sleep(wait_time)
                return self._fetch_single_code(code, start, end, retry_count + 1)
            else:
                print(f"❌ {code} 下载失败: {e}")
                return (code, None)
    
    def fetch_index_close(self, codes: List[str], start: str, end: str, parallel: bool = True) -> pd.DataFrame:
        """
        通过 iFinD 拉取指数收盘价，支持并行下载
        
        Args:
            codes: 资产代码列表
            start: 开始日期
            end: 结束日期
            parallel: 是否使用并行下载（默认True）
        
        Returns:
            价格DataFrame（index: 日期，columns: 代码，values: close）
        """
        if parallel and len(codes) > 1:
            # 并行下载
            print(f"🚀 并行下载 {len(codes)} 个资产（最大{self.max_workers}线程）...")
            frames = {}
            failed_codes = []
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                # 提交所有任务
                futures = {executor.submit(self._fetch_single_code, code, start, end): code for code in codes}
                
                # 收集结果
                for future in as_completed(futures):
                    code, df = future.result()
                    if df is not None:
                        frames[code] = df
                    else:
                        failed_codes.append(code)
            
            if failed_codes:
                raise RuntimeError(f"以下资产下载失败: {failed_codes}")
            
            if not frames:
                raise RuntimeError("所有资产下载失败")
            
            # 按原始顺序合并
            ordered_frames = [frames[code] for code in codes if code in frames]
            price = pd.concat(ordered_frames, axis=1).sort_index()
        else:
            # 串行下载（用于单个资产或禁用并行时）
            frames = []
            for code in codes:
                code_name, df = self._fetch_single_code(code, start, end)
                if df is None:
                    raise RuntimeError(f"拉取 {code} 数据失败")
                frames.append(df)
            
            price = pd.concat(frames, axis=1).sort_index()
        
        # 去掉全空列与全空行，前向填充对齐交易日
        price = price.dropna(how="all").dropna(axis=1, how="all").ffill()
        
        # 数据质量验证
        if self.enable_validation:
            validation_result = DataValidator.validate_price_data(price, codes)
            
            if not validation_result['is_valid']:
                print("\n⚠️  数据质量检查发现问题:")
                for issue in validation_result['issues']:
                    print(f"  ❌ {issue}")
                raise RuntimeError(f"数据质量验证失败: {validation_result['issues']}")
            
            if validation_result['is_warning']:
                print("\n⚠️  数据质量提醒:")
                for warning in validation_result['warnings']:
                    print(f"  ⚠️  {warning}")
            
            print(f"✅ 数据验证通过: {validation_result['data_points']} 行, {validation_result['date_range']}")
        
        return price
    
    def __enter__(self):
        """上下文管理器入口"""
        self.login()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出"""
        self.logout()
