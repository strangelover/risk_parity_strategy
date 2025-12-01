"""数据存储模块 - 用于缓存和持久化回测数据（支持智能增量更新）"""
import os
import pickle
import json
from typing import Dict, Any, Optional, Tuple, cast
from datetime import datetime, timedelta
import pandas as pd


class DataStorage:
    """数据存储管理器"""
    
    def __init__(self, base_dir: str = "./data_cache"):
        """
        Args:
            base_dir: 数据存储根目录
        """
        # 如果是相对路径,转换为相对于当前文件所在目录的绝对路径
        if not os.path.isabs(base_dir):
            # 获取当前文件所在目录的上上级目录(项目根目录)
            current_file = os.path.abspath(__file__)
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_file)))
            base_dir = os.path.join(project_root, base_dir.lstrip('./'))
        
        self.base_dir = base_dir
        self._ensure_dir()
    
    def _ensure_dir(self):
        """确保存储目录存在"""
        os.makedirs(self.base_dir, exist_ok=True)
        os.makedirs(os.path.join(self.base_dir, "price"), exist_ok=True)
        os.makedirs(os.path.join(self.base_dir, "results"), exist_ok=True)
        os.makedirs(os.path.join(self.base_dir, "reports"), exist_ok=True)
    
    def save_price_data(self, data: pd.DataFrame, assets: list, start_date: str, end_date: str) -> str:
        """
        保存价格数据为CSV格式（统一格式化并验证）
        
        Args:
            data: 价格DataFrame
            assets: 资产代码列表
            start_date: 开始日期
            end_date: 结束日期
        
        Returns:
            保存的文件路径
        """
        filename = f"price_{'_'.join(assets)}_{start_date}_{end_date}.csv"
        filepath = os.path.join(self.base_dir, "price", filename)
        
        # 数据质量检查与清洗
        cleaned_data = data.copy()
        
        # 1. 统一小数位数（保疙4位，金融标准精度）
        cleaned_data = cleaned_data.round(4)
        
        # 2. 处理极小浮点误差（小于1e-10的值视0）- 使用map替代applymap
        cleaned_data = cleaned_data.map(lambda x: 0 if isinstance(x, (int, float)) and abs(x) < 1e-10 else x)
        
        # 3. 数据结构验证
        if not isinstance(cleaned_data.index, pd.DatetimeIndex):
            print("⚠️  警告: 索引不是日期类型，尝试转换...")
            try:
                cleaned_data.index = pd.to_datetime(cleaned_data.index)
            except Exception as e:
                print(f"❌ 索引转换失败: {e}")
        
        # 4. 检查列名是否匹配
        missing_assets = set(assets) - set(cleaned_data.columns)
        extra_assets = set(cleaned_data.columns) - set(assets)
        if missing_assets:
            print(f"⚠️  警告: 缺少资产 {missing_assets}")
        if extra_assets:
            print(f"⚠️  警告: 额外资产 {extra_assets}")
        
        # 5. 确保索引名称
        if cleaned_data.index.name is None:
            cleaned_data.index.name = 'time'
        
        # 6. 保存为CSV格式，统一格式
        cleaned_data.to_csv(
            filepath, 
            encoding='utf-8-sig',  # utf-8-sig支持Excel打开
            float_format='%.4f',   # 统一保疙4位小数
            na_rep='NaN'           # 缺失值统一表示为NaN
        )
        
        print(f"📁 价格数据已保存: {filepath}")
        print(f"   • 数据形状: {cleaned_data.shape[0]} 行 × {cleaned_data.shape[1]} 列")
        print(f"   • 日期范围: {str(cleaned_data.index[0])[:10]} ~ {str(cleaned_data.index[-1])[:10]}")
        print(f"   • 缺失值: {cleaned_data.isnull().sum().sum()} 个 ({cleaned_data.isnull().sum().sum() / cleaned_data.size * 100:.2f}%)")
        print(f"   • 数据格式: 统一保疙4位小数")
        
        return filepath
    
    def load_price_data(self, assets: list, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """
        加载已保存的价格数据
        
        Args:
            assets: 资产代码列表
            start_date: 开始日期
            end_date: 结束日期
        
        Returns:
            价格DataFrame，如果不存在则返回None
        """
        filename = f"price_{'_'.join(assets)}_{start_date}_{end_date}.csv"
        filepath = os.path.join(self.base_dir, "price", filename)
        
        if os.path.exists(filepath):
            print(f"📂 从本地加载价格数据: {filepath}")
            return pd.read_csv(filepath, index_col=0, parse_dates=True)
        return None
    
    def find_latest_price_data(self, assets: list) -> Optional[Tuple[pd.DataFrame, str, str]]:
        """
        查找最新的价格数据文件（用于增量更新）
        
        Args:
            assets: 资产代码列表
        
        Returns:
            (DataFrame, start_date, end_date) 或 None
        """
        price_dir = os.path.join(self.base_dir, "price")
        if not os.path.exists(price_dir):
            return None
        
        # 查找匹配资产的所有文件
        asset_pattern = '_'.join(assets)
        matching_files = []
        
        for filename in os.listdir(price_dir):
            if filename.startswith(f"price_{asset_pattern}_") and filename.endswith('.csv'):
                # 解析日期
                try:
                    parts = filename.replace('.csv', '').split('_')
                    # price_asset1_asset2_..._startdate_enddate.csv
                    start_idx = len(assets) + 1
                    start_date = parts[start_idx]
                    end_date = parts[start_idx + 1]
                    
                    filepath = os.path.join(price_dir, filename)
                    mtime = os.path.getmtime(filepath)
                    matching_files.append((filepath, start_date, end_date, mtime))
                except:
                    continue
        
        if not matching_files:
            return None
        
        # 选择最新的文件（按修改时间）
        matching_files.sort(key=lambda x: x[3], reverse=True)
        latest_file, start_date, end_date, _ = matching_files[0]
        
        df = pd.read_csv(latest_file, index_col=0, parse_dates=True)
        print(f"📂 找到最新数据文件: {os.path.basename(latest_file)}")
        return (df, start_date, end_date)
    
    def load_or_update_price_data(self, assets: list, start_date: str, end_date: str, 
                                   fetcher_callback: Any) -> pd.DataFrame:
        """
        智能加载或增量更新价格数据
        
        Args:
            assets: 资产代码列表
            start_date: 目标开始日期
            end_date: 目标结束日期
            fetcher_callback: 数据获取函数，签名为 (codes, start, end) -> DataFrame
        
        Returns:
            价格DataFrame
        """
        # 1. 先尝试精确匹配
        exact_data = self.load_price_data(assets, start_date, end_date)
        if exact_data is not None:
            print("✅ 使用本地缓存数据（精确匹配）")
            return exact_data
        
        # 2. 查找最新的数据文件
        latest_result = self.find_latest_price_data(assets)
        
        if latest_result is None:
            # 本地无数据，全量下载
            print("📡 本地无缓存，全量下载数据...")
            data = fetcher_callback(assets, start_date, end_date)
            self.save_price_data(data, assets, start_date, end_date)
            return data
        
        local_data, local_start, local_end = latest_result
        local_end_date = pd.to_datetime(local_end)
        target_end_date = pd.to_datetime(end_date)
        target_start_date = pd.to_datetime(start_date)
        
        # 3. 检查本地数据是否覆盖目标区间
        actual_end = local_data.index[-1]
        actual_start = local_data.index[0]
        
        if actual_start <= target_start_date and actual_end >= target_end_date:
            # 本地数据完全覆盖目标区间，直接使用
            print(f"✅ 本地数据已覆盖目标区间，直接使用 ({str(actual_start)[:10]} ~ {str(actual_end)[:10]})")
            return local_data.loc[start_date:end_date]
        
        elif actual_end >= target_start_date and actual_end < target_end_date:
            # 本地数据部分覆盖，需要增量更新
            days_diff = (target_end_date - actual_end).days
            
            if days_diff <= 3:
                # 仅差几天，值得增量更新
                next_day = (actual_end + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
                print(f"⚡ 增量更新: 下载 {next_day} ~ {end_date} ({days_diff}天)")
                
                try:
                    incremental_data = fetcher_callback(assets, next_day, end_date)
                    
                    # 合并数据
                    updated_data = pd.concat([local_data, incremental_data])
                    # 确保是DataFrame类型
                    if not isinstance(updated_data, pd.DataFrame):
                        updated_data = pd.DataFrame(updated_data)
                    updated_data = updated_data[~updated_data.index.duplicated(keep='last')].sort_index()
                    
                    # 保存更新后的完整数据
                    new_start = str(min(actual_start, updated_data.index[0]))[:10]
                    new_end = str(updated_data.index[-1])[:10]
                    # 类型断言确保是DataFrame
                    self.save_price_data(cast(pd.DataFrame, updated_data), assets, new_start, new_end)
                    
                    print(f"✅ 增量更新完成，节省 {len(local_data)}/{len(updated_data)} = {len(local_data)/len(updated_data):.1%} 下载量")
                    return updated_data.loc[start_date:end_date]
                    
                except Exception as e:
                    print(f"⚠️ 增量更新失败: {e}，转为全量下载")
                    data = fetcher_callback(assets, start_date, end_date)
                    self.save_price_data(data, assets, start_date, end_date)
                    return data
            else:
                # 差距太大，直接全量下载
                print(f"📡 本地数据过旧({days_diff}天)，全量下载...")
                data = fetcher_callback(assets, start_date, end_date)
                self.save_price_data(data, assets, start_date, end_date)
                return data
        
        else:
            # 本地数据不匹配，全量下载
            print("📡 本地数据不匹配，全量下载...")
            data = fetcher_callback(assets, start_date, end_date)
            self.save_price_data(data, assets, start_date, end_date)
            return data
    
    def save_backtest_results(self, results: Dict[str, Any], strategy_name: str, auto_export_csv: bool = True) -> str:
        """
        保存回测结果（PKL格式）并自动导出为CSV
        
        Args:
            results: 回测结果字典
            strategy_name: 策略名称
            auto_export_csv: 是否自动导出为CSV（默认True）
        
        Returns:
            保存的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{strategy_name}_{timestamp}.pkl"
        filepath = os.path.join(self.base_dir, "results", filename)
        
        # 保存PKL文件
        with open(filepath, 'wb') as f:
            pickle.dump(results, f)
        
        print(f"📁 回测结果已保存: {filepath}")
        
        # 自动导出为CSV
        if auto_export_csv:
            csv_dir = self.export_results_to_csv(filepath, strategy_name, timestamp)
            print(f"✅ CSV文件已导出到: {csv_dir}")
        
        return filepath
    
    def load_backtest_results(self, filepath: str) -> Dict[str, Any]:
        """
        加载回测结果
        
        Args:
            filepath: 结果文件路径
        
        Returns:
            回测结果字典
        """
        with open(filepath, 'rb') as f:
            results = pickle.load(f)
        print(f"回测结果已加载: {filepath}")
        return results
    
    def save_report(self, report_data: Dict[str, Any], report_name: str) -> str:
        """
        保存报告数据（JSON格式）
        
        Args:
            report_data: 报告数据
            report_name: 报告名称
        
        Returns:
            保存的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{report_name}_{timestamp}.json"
        filepath = os.path.join(self.base_dir, "reports", filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2, default=str)
        
        print(f"报告已保存: {filepath}")
        return filepath
    
    def list_cached_prices(self) -> list:
        """列出所有保存的价格数据"""
        price_dir = os.path.join(self.base_dir, "price")
        if not os.path.exists(price_dir):
            return []
        return [f for f in os.listdir(price_dir) if f.endswith('.csv')]
    
    def list_backtest_results(self) -> list:
        """列出所有回测结果"""
        results_dir = os.path.join(self.base_dir, "results")
        if not os.path.exists(results_dir):
            return []
        return [f for f in os.listdir(results_dir) if f.endswith('.pkl')]
    
    def list_reports(self) -> list:
        """列出所有报告"""
        reports_dir = os.path.join(self.base_dir, "reports")
        if not os.path.exists(reports_dir):
            return []
        return [f for f in os.listdir(reports_dir) if f.endswith('.json')]
    
    def export_results_to_csv(self, pkl_filepath: str, strategy_name: Optional[str] = None, timestamp: Optional[str] = None) -> str:
        """
        将PKL回测结果导出为CSV文件
        
        Args:
            pkl_filepath: PKL文件路径
            strategy_name: 策略名称（可选，从文件名提取）
            timestamp: 时间戳（可选，从文件名提取）
        
        Returns:
            CSV导出目录路径
        """
        # 创建CSV导出目录
        csv_base_dir = os.path.join(self.base_dir, "csv_exports")
        os.makedirs(csv_base_dir, exist_ok=True)
        
        # 从文件名提取信息（如果未提供）
        if strategy_name is None or timestamp is None:
            basename = os.path.basename(pkl_filepath)
            name_parts = basename.replace('.pkl', '').split('_')
            if len(name_parts) >= 3:
                strategy_name = '_'.join(name_parts[:-2])
                timestamp = '_'.join(name_parts[-2:])
            else:
                strategy_name = name_parts[0] if name_parts else 'backtest'
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 为每次回测创建独立子目录
        csv_export_dir = os.path.join(csv_base_dir, f"{strategy_name}_{timestamp}")
        os.makedirs(csv_export_dir, exist_ok=True)
        
        # 加载PKL数据
        try:
            with open(pkl_filepath, 'rb') as f:
                results = pickle.load(f)
        except Exception as e:
            print(f"❌ 加载PKL文件失败: {e}")
            return csv_export_dir
        
        # 导出各项数据为CSV
        exported_files = []
        
        # 1. 导出价格数据
        if 'price' in results and isinstance(results['price'], pd.DataFrame):
            price_file = os.path.join(csv_export_dir, 'price.csv')
            results['price'].to_csv(price_file, encoding='utf-8-sig', float_format='%.4f')
            exported_files.append('price.csv')
        
        # 2. 导出权重数据
        if 'weights' in results and isinstance(results['weights'], pd.DataFrame):
            weights_file = os.path.join(csv_export_dir, 'weights.csv')
            results['weights'].to_csv(weights_file, encoding='utf-8-sig', float_format='%.6f')
            exported_files.append('weights.csv')
        
        # 3. 导出收益数据
        if 'returns' in results:
            returns_data = results['returns']
            if isinstance(returns_data, pd.DataFrame):
                returns_file = os.path.join(csv_export_dir, 'returns.csv')
                returns_data.to_csv(returns_file, encoding='utf-8-sig', float_format='%.6f')
                exported_files.append('returns.csv')
        
        # 4. 导出净值数据
        if 'equity' in results:
            equity_data = results['equity']
            if isinstance(equity_data, pd.DataFrame):
                equity_file = os.path.join(csv_export_dir, 'equity.csv')
                equity_data.to_csv(equity_file, encoding='utf-8-sig', float_format='%.6f')
                exported_files.append('equity.csv')
        
        # 输出导出摘要
        print(f"\n📊 CSV导出摘要:")
        print(f"   • 导出目录: {csv_export_dir}")
        print(f"   • 导出文件数: {len(exported_files)}")
        for filename in exported_files:
            filepath = os.path.join(csv_export_dir, filename)
            if os.path.exists(filepath):
                # 读取文件获取行数
                df = pd.read_csv(filepath, index_col=0)
                print(f"   • {filename}: {df.shape[0]} 行 × {df.shape[1]} 列")
        
        return csv_export_dir
