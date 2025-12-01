"""评价报告模块 - 生成HTML综合报告（支持交互式图表）"""
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.io as pio
from typing import Dict, Any, Optional
from datetime import datetime
import json
import base64
from io import BytesIO


class ReportGenerator:
    """报告生成器"""
    
    def __init__(self, results: Dict[str, Any], metrics: Dict[str, float]):
        """
        Args:
            results: 回测结果字典
            metrics: 绩效指标字典
        """
        self.results = results
        self.metrics = metrics
        self.report_data = {}
    
    def generate_text_report(self) -> str:
        """生成文本报告"""
        from ..config.params import get_asset_name
        
        report = "=" * 80 + "\n"
        report += f"量化策略回测报告\n"
        report += f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        report += "=" * 80 + "\n\n"
        
        # 基本信息
        report += "【回测基本信息】\n"
        price = self.results.get('price')
        if price is not None:
            report += f"  回测区间: {price.index.min().date()} ~ {price.index.max().date()}\n"
            report += f"  交易日数: {len(price)}\n"
            report += f"  资产数量: {len(price.columns)}\n"
            report += f"  资产列表:\n"
            for asset in price.columns:
                asset_name = get_asset_name(asset)
                report += f"    - {asset} ({asset_name})\n"
            report += "\n"
        
        # 调仓动作统计
        report += self._generate_rebalance_summary()
        
        # 收益指标
        report += "【收益指标】\n"
        report += f"  累计收益率: {self.metrics.get('total_return', 0):.2%}\n"
        report += f"  年化收益率: {self.metrics.get('annual_return', 0):.2%}\n\n"
        
        # 风险指标
        report += "【风险指标】\n"
        report += f"  年化波动率: {self.metrics.get('annual_volatility', 0):.2%}\n"
        report += f"  下行波动率: {self.metrics.get('downside_volatility', 0):.2%}\n"
        report += f"  最大回撤: {self.metrics.get('max_drawdown', 0):.2%}\n"
        report += f"  最大回撤持续期: {self.metrics.get('max_drawdown_duration', 0)} 天\n"
        report += f"  平均回撤: {self.metrics.get('average_drawdown', 0):.2%}\n"
        report += f"  95% VaR: {self.metrics.get('daily_var_95', 0):.4f}\n"
        report += f"  95% CVaR: {self.metrics.get('daily_cvar_95', 0):.4f}\n\n"
        
        # 风险调整收益
        report += "【风险调整收益指标】\n"
        report += f"  夏普比率: {self.metrics.get('sharpe_ratio', 0):.3f}\n"
        report += f"  索提诺比率: {self.metrics.get('sortino_ratio', 0):.3f}\n"
        report += f"  卡玛比率: {self.metrics.get('calmar_ratio', 0):.3f}\n\n"
        
        # 交易统计
        report += "【交易统计】\n"
        report += f"  胜率: {self.metrics.get('win_rate', 0):.2%}\n"
        report += f"  盈亏比: {self.metrics.get('profit_factor', 0):.3f}\n"
        report += f"  平均盈利: {self.metrics.get('average_win', 0):.4f}\n"
        report += f"  平均亏损: {self.metrics.get('average_loss', 0):.4f}\n\n"
        
        # 相对基准指标
        if 'beta' in self.metrics:
            report += "【相对基准指标】\n"
            report += f"  Beta: {self.metrics.get('beta', 0):.3f}\n"
            report += f"  Alpha: {self.metrics.get('alpha', 0):.2%}\n"
            report += f"  信息比率: {self.metrics.get('information_ratio', 0):.3f}\n"
            report += f"  跟踪误差: {self.metrics.get('tracking_error', 0):.2%}\n\n"
        
        # 最新持仓权重
        weights = self.results.get('weights')
        if weights is not None and not weights.empty:
            report += "【最新持仓权重】\n"
            latest_weights = weights.iloc[-1]
            for asset, weight in latest_weights.items():
                asset_name = get_asset_name(asset)
                report += f"  {asset} ({asset_name}): {weight:.2%}\n"
        
        report += "\n" + "=" * 80 + "\n"
        
        return report
    
    def _generate_rebalance_summary(self) -> str:
        """生成调仓动作摘要"""
        from ..config.params import get_asset_name
        
        summary = "【调仓动作统计】\n"
        
        weights = self.results.get('weights')
        if weights is None or weights.empty:
            summary += "  无调仓数据\n\n"
            return summary
        
        # 检测调仓点（权重发生变化的日期）
        rebalance_dates = self._detect_rebalance_dates(weights)
        
        summary += f"  调仓次数: {len(rebalance_dates)}\n"
        if len(rebalance_dates) > 0:
            avg_interval = (weights.index[-1] - weights.index[0]).days / len(rebalance_dates)
            summary += f"  平均调仓间隔: {avg_interval:.1f} 天\n"
        summary += f"  首次调仓: {rebalance_dates[0].date() if len(rebalance_dates) > 0 else 'N/A'}\n"
        summary += f"  最后调仓: {rebalance_dates[-1].date() if len(rebalance_dates) > 0 else 'N/A'}\n\n"
        
        # 调仓明细（显示最近5次）
        summary += "  近期调仓记录（最近5次）：\n"
        recent_rebalances = rebalance_dates[-5:] if len(rebalance_dates) > 5 else rebalance_dates
        
        for i, date in enumerate(recent_rebalances, 1):
            summary += f"\n  [{i}] {date.date()}\n"
            current_weights = weights.loc[date]
            for asset, weight in current_weights.items():
                asset_name = get_asset_name(asset)
                summary += f"      {asset} ({asset_name}): {weight:.2%}\n"
        
        summary += "\n"
        return summary
    
    def _detect_rebalance_dates(self, weights: pd.DataFrame) -> list:
        """检测调仓日期（权重变化的日子）"""
        rebalance_dates = [weights.index[0]]  # 首日为第一次调仓
        
        for i in range(1, len(weights)):
            # 比较前后两天的权重，如果有明显变化（>0.001）则认为是调仓
            prev_weights = weights.iloc[i-1]
            curr_weights = weights.iloc[i]
            
            if ((curr_weights - prev_weights).abs() > 0.001).any():
                rebalance_dates.append(weights.index[i])
        
        return rebalance_dates
    
    def _get_rebalance_details(self, weights: pd.DataFrame, dates: list) -> list:
        """获取调仓详细信息"""
        details = []
        for date in dates:
            action = {
                "date": str(date.date()),
                "positions": {}
            }
            current_weights = weights.loc[date]
            for asset, weight in current_weights.items():
                action["positions"][asset] = float(weight)
            details.append(action)
        return details
    
    def generate_json_report(self) -> Dict[str, Any]:
        """生成JSON格式报告"""
        price = self.results.get('price')
        weights = self.results.get('weights')
        
        report = {
            "meta": {
                "report_type": "backtest_performance",
                "generated_at": datetime.now().isoformat(),
            },
            "basic_info": {},
            "metrics": self.metrics,
            "rebalance_actions": {},
            "latest_positions": {},
        }
        
        if price is not None:
            report["basic_info"] = {
                "start_date": str(price.index.min().date()),
                "end_date": str(price.index.max().date()),
                "trading_days": len(price),
                "num_assets": len(price.columns),
                "assets": price.columns.tolist(),
            }
        
        if weights is not None and not weights.empty:
            latest_weights = weights.iloc[-1].to_dict()
            report["latest_positions"] = {k: float(v) for k, v in latest_weights.items()}
            
            # 添加调仓记录
            rebalance_dates = self._detect_rebalance_dates(weights)
            report["rebalance_actions"] = {
                "total_rebalances": len(rebalance_dates),
                "rebalance_dates": [str(d.date()) for d in rebalance_dates],
                "recent_actions": self._get_rebalance_details(weights, rebalance_dates[-5:] if len(rebalance_dates) > 5 else rebalance_dates)
            }
        
        return report
    
    def plot_equity_curve(self, save_path: Optional[str] = None):
        """
        绘制净值曲线
        
        Args:
            save_path: 保存路径，如果为None则显示
        """
        plt.rcParams['font.sans-serif'] = ['SimHei']  # 中文字体
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        equity = self.results['equity']['equity']
        ax.plot(equity.index, equity.values, label='策略净值', linewidth=2)
        ax.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5, label='初始净值')
        
        ax.set_xlabel('日期')
        ax.set_ylabel('净值')
        ax.set_title('策略净值曲线')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"净值曲线已保存: {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_drawdown(self, save_path: Optional[str] = None):
        """
        绘制回撤曲线
        
        Args:
            save_path: 保存路径
        """
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        equity = self.results['equity']['equity']
        cummax = equity.cummax()
        drawdown = (equity - cummax) / cummax
        
        ax.fill_between(drawdown.index, drawdown.values, 0, alpha=0.3, color='red', label='回撤')
        ax.plot(drawdown.index, drawdown.values, color='red', linewidth=1)
        
        ax.set_xlabel('日期')
        ax.set_ylabel('回撤比例')
        ax.set_title('策略回撤曲线')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # 格式化y轴为百分比
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f'{y:.1%}'))
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"回撤曲线已保存: {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_returns_distribution(self, save_path: Optional[str] = None):
        """
        绘制收益分布图
        
        Args:
            save_path: 保存路径
        """
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        returns = self.results['returns']['portfolio']
        
        ax.hist(returns.values, bins=50, alpha=0.7, edgecolor='black')
        ax.axvline(x=returns.mean(), color='red', linestyle='--', label=f'均值: {returns.mean():.4f}')
        ax.axvline(x=0, color='gray', linestyle='-', alpha=0.5)
        
        ax.set_xlabel('日收益率')
        ax.set_ylabel('频数')
        ax.set_title('收益率分布')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"收益分布图已保存: {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_rebalance_timeline(self, save_path: Optional[str] = None):
        """
        绘制调仓时间线图
        
        Args:
            save_path: 保存路径
        """
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10), height_ratios=[2, 1])
        
        weights = self.results['weights']
        equity = self.results['equity']['equity']
        
        # 上图：权重变化曲线
        for col in weights.columns:
            ax1.plot(weights.index, weights[col], label=col, linewidth=2)
        
        # 标记调仓点
        rebalance_dates = self._detect_rebalance_dates(weights)
        for date in rebalance_dates:
            ax1.axvline(x=date, color='gray', linestyle='--', alpha=0.3)
        
        ax1.set_ylabel('权重比例')
        ax1.set_title('策略权重变化 & 调仓时间点')
        ax1.legend(loc='upper left')
        ax1.grid(True, alpha=0.3)
        ax1.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f'{y:.0%}'))
        
        # 下图：净值曲线 + 调仓标记
        ax2.plot(equity.index, equity.values, linewidth=2, color='blue', label='策略净值')
        
        # 在调仓点添加标记
        for date in rebalance_dates:
            if date in equity.index:
                ax2.scatter(date, equity.loc[date], color='red', s=50, zorder=5)
        
        ax2.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5)
        ax2.set_xlabel('日期')
        ax2.set_ylabel('净值')
        ax2.set_title(f'净值曲线及调仓点 (共{len(rebalance_dates)}次调仓)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"调仓时间线图已保存: {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def _fig_to_base64(self, fig) -> str:
        """将matplotlib图表转换为base64编码"""
        buf = BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        return f"data:image/png;base64,{img_base64}"
    
    def _generate_chart_base64(self) -> Dict[str, str]:
        """生成所有图表的base64编码（使用matplotlib）"""
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        charts = {}
        
        # 净值曲线
        fig1, ax1 = plt.subplots(figsize=(12, 5))
        equity = self.results['equity']['equity']
        ax1.plot(equity.index, equity.values, label='策略净值', linewidth=2, color='#2E86C1')
        ax1.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5, label='初始净值')
        ax1.set_xlabel('日期')
        ax1.set_ylabel('净值')
        ax1.set_title('策略净值曲线')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        charts['equity'] = self._fig_to_base64(fig1)
        plt.close(fig1)
        
        # 回撤曲线
        fig2, ax2 = plt.subplots(figsize=(12, 5))
        cummax = equity.cummax()
        drawdown = (equity - cummax) / cummax
        ax2.fill_between(drawdown.index, drawdown.values, 0, alpha=0.3, color='red', label='回撤')
        ax2.plot(drawdown.index, drawdown.values, color='red', linewidth=1)
        ax2.set_xlabel('日期')
        ax2.set_ylabel('回撤比例')
        ax2.set_title('策略回撤曲线')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f'{y:.1%}'))
        charts['drawdown'] = self._fig_to_base64(fig2)
        plt.close(fig2)
        
        # 收益分布
        fig3, ax3 = plt.subplots(figsize=(10, 5))
        returns = self.results['returns']['portfolio']
        ax3.hist(returns.values, bins=50, alpha=0.7, edgecolor='black', color='#27AE60')
        ax3.axvline(x=returns.mean(), color='red', linestyle='--', label=f'均值: {returns.mean():.4f}')
        ax3.axvline(x=0, color='gray', linestyle='-', alpha=0.5)
        ax3.set_xlabel('日收益率')
        ax3.set_ylabel('频数')
        ax3.set_title('收益率分布')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        charts['returns_dist'] = self._fig_to_base64(fig3)
        plt.close(fig3)
        
        # 调仓时间线
        fig4, (ax4_1, ax4_2) = plt.subplots(2, 1, figsize=(14, 8), height_ratios=[2, 1])
        weights = self.results['weights']
        
        for col in weights.columns:
            ax4_1.plot(weights.index, weights[col], label=col, linewidth=2)
        
        rebalance_dates = self._detect_rebalance_dates(weights)
        for date in rebalance_dates:
            ax4_1.axvline(x=date, color='gray', linestyle='--', alpha=0.3)
        
        ax4_1.set_ylabel('权重比例')
        ax4_1.set_title('策略权重变化 & 调仓时间点')
        ax4_1.legend(loc='upper left')
        ax4_1.grid(True, alpha=0.3)
        ax4_1.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f'{y:.0%}'))
        
        ax4_2.plot(equity.index, equity.values, linewidth=2, color='blue', label='策略净值')
        for date in rebalance_dates:
            if date in equity.index:
                ax4_2.scatter(date, equity.loc[date], color='red', s=50, zorder=5)
        ax4_2.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5)
        ax4_2.set_xlabel('日期')
        ax4_2.set_ylabel('净值')
        ax4_2.set_title(f'净值曲线及调仓点 (共{len(rebalance_dates)}次调仓)')
        ax4_2.legend()
        ax4_2.grid(True, alpha=0.3)
        charts['rebalance'] = self._fig_to_base64(fig4)
        plt.close(fig4)
        
        return charts
    
    def _generate_interactive_charts(self) -> str:
        """生成Plotly交互式图表HTML"""
        equity = self.results['equity']['equity']
        weights = self.results['weights']
        returns = self.results['returns']['portfolio']
        rebalance_dates = self._detect_rebalance_dates(weights)
        
        # 创建子图：2行2列
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('净值曲线 (鼠标悬停查看数值)', '回撤曲线', '收益分布', '资产权重变化'),
            specs=[[{}, {}], [{}, {}]],
            vertical_spacing=0.12,
            horizontal_spacing=0.10
        )
        
        # 1. 净值曲线
        fig.add_trace(
            go.Scatter(
                x=equity.index, y=equity.values,
                mode='lines', name='策略净值',
                line=dict(color='#2E86C1', width=2),
                hovertemplate='<b>日期</b>: %{x|%Y-%m-%d}<br><b>净值</b>: %{y:.4f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        # 标记调仓点
        rebalance_equity = [equity.loc[d] if d in equity.index else None for d in rebalance_dates]
        fig.add_trace(
            go.Scatter(
                x=rebalance_dates, y=rebalance_equity,
                mode='markers', name='调仓点',
                marker=dict(color='red', size=8, symbol='diamond'),
                hovertemplate='<b>调仓日</b>: %{x|%Y-%m-%d}<br><b>净值</b>: %{y:.4f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        # 2. 回撤曲线
        cummax = equity.cummax()
        drawdown = (equity - cummax) / cummax
        fig.add_trace(
            go.Scatter(
                x=drawdown.index, y=drawdown.values * 100,
                fill='tozeroy', name='回撤',
                line=dict(color='red'),
                hovertemplate='<b>日期</b>: %{x|%Y-%m-%d}<br><b>回撤</b>: %{y:.2f}%<extra></extra>'
            ),
            row=1, col=2
        )
        
        # 3. 收益分布直方图
        fig.add_trace(
            go.Histogram(
                x=returns.values * 100, name='收益分布',
                nbinsx=50, marker_color='#27AE60',
                hovertemplate='<b>收益区间</b>: %{x:.2f}%<br><b>频数</b>: %{y}<extra></extra>'
            ),
            row=2, col=1
        )
        
        # 4. 资产权重堆叠图
        for col in weights.columns:
            fig.add_trace(
                go.Scatter(
                    x=weights.index, y=weights[col] * 100,
                    mode='lines', name=col,
                    stackgroup='one',
                    hovertemplate='<b>%{fullData.name}</b><br>日期: %{x|%Y-%m-%d}<br>权重: %{y:.2f}%<extra></extra>'
                ),
                row=2, col=2
            )
        
        # 更新布局
        fig.update_xaxes(title_text="日期", row=1, col=1)
        fig.update_xaxes(title_text="日期", row=1, col=2)
        fig.update_xaxes(title_text="收益率 (%)", row=2, col=1)
        fig.update_xaxes(title_text="日期", row=2, col=2)
        
        fig.update_yaxes(title_text="净值", row=1, col=1)
        fig.update_yaxes(title_text="回撤 (%)", row=1, col=2)
        fig.update_yaxes(title_text="频数", row=2, col=1)
        fig.update_yaxes(title_text="权重 (%)", row=2, col=2)
        
        fig.update_layout(
            height=800,
            showlegend=True,
            hovermode='closest',
            template='plotly_white',
            font=dict(family="Microsoft YaHei, Arial", size=12)
        )
        
        # 转为HTML（使用CDN加载plotly.js）
        return fig.to_html(include_plotlyjs='cdn', div_id='interactive-charts')
    
    def generate_html_report(self, output_dir: str = "./reports") -> str:
        """
        生成单个HTML综合报告
        
        Args:
            output_dir: 输出目录
            
        Returns:
            HTML文件路径
        """
        import os
        
        # 如果是相对路径,转换为相对于当前文件所在目录的绝对路径
        if not os.path.isabs(output_dir):
            current_file = os.path.abspath(__file__)
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_file)))
            output_dir = os.path.join(project_root, output_dir.lstrip('./'))
        
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        html_path = os.path.join(output_dir, f"backtest_report_{timestamp}.html")
        
        # 生成交互式图表（Plotly）
        interactive_charts_html = self._generate_interactive_charts()
        
        # 获取基本信息
        price = self.results.get('price')
        weights = self.results.get('weights')
        rebalance_dates = self._detect_rebalance_dates(weights) if weights is not None else []
        
        # 生成HTML
        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>量化策略回测报告</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #2E86C1 0%, #1F618D 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        .header h1 {{ font-size: 32px; margin-bottom: 10px; }}
        .header p {{ font-size: 14px; opacity: 0.9; }}
        
        .section {{
            padding: 30px;
            border-bottom: 1px solid #ecf0f1;
        }}
        .section:last-child {{ border-bottom: none; }}
        .section h2 {{
            color: #2c3e50;
            font-size: 24px;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #3498db;
        }}
        
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }}
        .info-item {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            border-left: 4px solid #3498db;
        }}
        .info-label {{
            font-size: 12px;
            color: #7f8c8d;
            margin-bottom: 5px;
        }}
        .info-value {{
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
        }}
        .info-value.positive {{ color: #27ae60; }}
        .info-value.negative {{ color: #e74c3c; }}
        
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }}
        .metric-card {{
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .metric-card h3 {{
            font-size: 14px;
            color: #7f8c8d;
            margin-bottom: 10px;
        }}
        .metric-card .value {{
            font-size: 28px;
            font-weight: bold;
            color: #2c3e50;
        }}
        .metric-card .value.green {{ color: #27ae60; }}
        .metric-card .value.red {{ color: #e74c3c; }}
        
        .chart {{
            width: 100%;
            margin: 20px 0;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        table th {{
            background: #34495e;
            color: white;
            padding: 12px;
            text-align: left;
        }}
        table td {{
            padding: 10px;
            border-bottom: 1px solid #ecf0f1;
        }}
        table tr:hover {{
            background: #f8f9fa;
        }}
        
        .footer {{
            background: #2c3e50;
            color: white;
            padding: 20px;
            text-align: center;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- 头部 -->
        <div class="header">
            <h1>📊 量化策略回测报告</h1>
            <p>生成时间：{datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}</p>
        </div>
        
        <!-- 基本信息 -->
        <div class="section">
            <h2>📈 回测基本信息</h2>
            <div class="info-grid">
                <div class="info-item">
                    <div class="info-label">回测区间</div>
                    <div class="info-value">{price.index.min().date() if price is not None else 'N/A'} ~ {price.index.max().date() if price is not None else 'N/A'}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">交易日数</div>
                    <div class="info-value">{len(price) if price is not None else 0} 天</div>
                </div>
                <div class="info-item">
                    <div class="info-label">资产数量</div>
                    <div class="info-value">{len(price.columns) if price is not None else 0} 个</div>
                </div>
                <div class="info-item">
                    <div class="info-label">调仓次数</div>
                    <div class="info-value">{len(rebalance_dates)} 次</div>
                </div>
            </div>
            {self._generate_html_assets_table()}
        </div>
        
        <!-- 核心指标 -->
        <div class="section">
            <h2>🎯 核心绩效指标</h2>
            <div class="metrics-grid">
                <div class="metric-card">
                    <h3>累计收益率</h3>
                    <div class="value {self._get_color_class(self.metrics.get('total_return', 0))}">
                        {self.metrics.get('total_return', 0):.2%}
                    </div>
                </div>
                <div class="metric-card">
                    <h3>年化收益率</h3>
                    <div class="value {self._get_color_class(self.metrics.get('annual_return', 0))}">
                        {self.metrics.get('annual_return', 0):.2%}
                    </div>
                </div>
                <div class="metric-card">
                    <h3>年化波动率</h3>
                    <div class="value">{self.metrics.get('annual_volatility', 0):.2%}</div>
                </div>
                <div class="metric-card">
                    <h3>夏普比率</h3>
                    <div class="value {self._get_color_class(self.metrics.get('sharpe_ratio', 0))}">
                        {self.metrics.get('sharpe_ratio', 0):.3f}
                    </div>
                </div>
                <div class="metric-card">
                    <h3>最大回撤</h3>
                    <div class="value red">{self.metrics.get('max_drawdown', 0):.2%}</div>
                </div>
                <div class="metric-card">
                    <h3>胜率</h3>
                    <div class="value">{self.metrics.get('win_rate', 0):.2%}</div>
                </div>
            </div>
        </div>
        
        <!-- 交互式图表展示 (Plotly) -->
        <div class="section">
            <h2>📉 策略综合分析 (支持鼠标交互)</h2>
            <p style="color: #7f8c8d; margin-bottom: 20px; font-size: 14px;">
                👆 鼠标悬停在图表上查看详细数值，可以放大缩小、拖动查看，点击图例隐藏/显示资产
            </p>
            {interactive_charts_html}
        </div>
        
        <!-- 详细指标 -->
        <div class="section">
            <h2>📊 详细指标</h2>
            {self._generate_html_metrics_table()}
        </div>
        
        <!-- 页脚 -->
        <div class="footer">
            <p>量化交易策略回测系统 v1.0.0 | 生成于 {datetime.now().year} 年</p>
            <p style="margin-top: 10px; font-size: 12px; opacity: 0.8;">免责声明：本报告仅供学习研究使用，不构成任何投资建议。</p>
        </div>
    </div>
</body>
</html>
"""
        
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"✅ HTML报告已生成: {html_path}")
        return html_path
    
    def _get_color_class(self, value: float) -> str:
        """根据数值返回颜色类名"""
        if value > 0:
            return "green"
        elif value < 0:
            return "red"
        return ""
    
    def _generate_html_assets_table(self) -> str:
        """生成资产列表表格"""
        from ..config.params import get_asset_name
        
        price = self.results.get('price')
        if price is None:
            return ""
        
        table_html = '<h3 style="margin-top: 20px;">资产列表</h3><table><tr><th>序号</th><th>资产代码</th><th>资产名称</th></tr>'
        for idx, asset in enumerate(price.columns, 1):
            asset_name = get_asset_name(asset)
            table_html += f'<tr><td>{idx}</td><td>{asset}</td><td>{asset_name}</td></tr>'
        table_html += '</table>'
        return table_html
    
    def _generate_html_metrics_table(self) -> str:
        """生成指标表格"""
        metrics_map = [
            ('收益指标', [
                ('累计收益率', 'total_return', '%'),
                ('年化收益率', 'annual_return', '%'),
            ]),
            ('风险指标', [
                ('年化波动率', 'annual_volatility', '%'),
                ('下行波动率', 'downside_volatility', '%'),
                ('最大回撤', 'max_drawdown', '%'),
                ('平均回撤', 'average_drawdown', '%'),
                ('95% VaR', 'daily_var_95', 'f'),
                ('95% CVaR', 'daily_cvar_95', 'f'),
            ]),
            ('风险调整收益', [
                ('夏普比率', 'sharpe_ratio', 'f'),
                ('索提诺比率', 'sortino_ratio', 'f'),
                ('卡马比率', 'calmar_ratio', 'f'),
            ]),
            ('交易统计', [
                ('胜率', 'win_rate', '%'),
                ('盈亏比', 'profit_factor', 'f'),
                ('平均盈利', 'average_win', 'f'),
                ('平均亏损', 'average_loss', 'f'),
            ]),
        ]
        
        html = '<table><tr><th>类别</th><th>指标名称</th><th>数值</th></tr>'
        for category, items in metrics_map:
            for idx, (name, key, fmt) in enumerate(items):
                value = self.metrics.get(key, 0)
                if fmt == '%':
                    value_str = f"{value:.2%}"
                else:
                    value_str = f"{value:.4f}"
                
                if idx == 0:
                    html += f'<tr><td rowspan="{len(items)}">{category}</td><td>{name}</td><td>{value_str}</td></tr>'
                else:
                    html += f'<tr><td>{name}</td><td>{value_str}</td></tr>'
        html += '</table>'
        return html
    
    def generate_full_report(self, output_dir: str = "./reports"):
        """
        生成单个HTML综合报告
        
        Args:
            output_dir: 输出目录
        """
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        # 生成HTML报告
        html_path = self.generate_html_report(output_dir)
        
        return {
            "html_report": html_path,
        }
