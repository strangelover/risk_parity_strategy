"""策略对比报告生成器"""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
from typing import Dict, Any
import os
import json


class ComparisonReportGenerator:
    """策略对比报告生成器"""
    
    def __init__(self, comparator):
        """
        Args:
            comparator: StrategyComparator 对象
        """
        self.comparator = comparator
        self.results = comparator.results
    
    def generate_html_report(self, output_dir: str = "./reports/comparison") -> str:
        """
        生成HTML对比报告
        
        Args:
            output_dir: 输出目录
        
        Returns:
            报告文件路径
        """
        # 如果是相对路径,转换为相对于当前文件所在目录的绝对路径
        if not os.path.isabs(output_dir):
            current_file = os.path.abspath(__file__)
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_file)))
            output_dir = os.path.join(project_root, output_dir.lstrip('./'))
        
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"comparison_{timestamp}.html"
        filepath = os.path.join(output_dir, filename)
        
        # 生成各部分内容
        summary_table = self._generate_summary_table_html()
        equity_chart = self._generate_equity_comparison_chart()
        drawdown_chart = self._generate_drawdown_comparison_chart()
        annual_returns_chart = self._generate_annual_returns_chart()
        
        # HTML模板
        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>策略对比报告</title>
    <script src="https://cdn.plot.ly/plotly-2.26.0.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f7fa;
            color: #333;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            border-radius: 10px;
            text-align: center;
            margin-bottom: 30px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.2);
        }}
        .header h1 {{
            font-size: 32px;
            margin-bottom: 10px;
        }}
        .section {{
            background: white;
            padding: 30px;
            margin-bottom: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .section h2 {{
            color: #2c3e50;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #667eea;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        table thead {{
            background: #34495e;
            color: white;
        }}
        table th, table td {{
            padding: 12px;
            text-align: center;
            border-bottom: 1px solid #ecf0f1;
        }}
        table tbody tr:hover {{
            background: #f8f9fa;
        }}
        .positive {{
            color: #27ae60;
            font-weight: bold;
        }}
        .negative {{
            color: #e74c3c;
            font-weight: bold;
        }}
        .chart-container {{
            margin: 20px 0;
            min-height: 400px;
        }}
        .footer {{
            background: #2c3e50;
            color: white;
            padding: 20px;
            text-align: center;
            border-radius: 10px;
            margin-top: 30px;
        }}
        .winner-badge {{
            display: inline-block;
            background: #f39c12;
            color: white;
            padding: 5px 15px;
            border-radius: 20px;
            font-size: 14px;
            margin-left: 10px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- 头部 -->
        <div class="header">
            <h1>📊 策略对比报告</h1>
            <p>生成时间：{datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}</p>
            <p style="margin-top: 10px;">对比策略数量：{len(self.results)} 个</p>
        </div>
        
        <!-- 绩效指标对比 -->
        <div class="section">
            <h2>🎯 绩效指标对比</h2>
            {summary_table}
        </div>
        
        <!-- 净值曲线对比 -->
        <div class="section">
            <h2>📈 净值曲线对比</h2>
            <p style="color: #7f8c8d; margin-bottom: 20px;">鼠标悬停查看详细数值，可放大缩小、拖动查看</p>
            <div id="equity_chart" class="chart-container"></div>
        </div>
        
        <!-- 回撤对比 -->
        <div class="section">
            <h2>📉 回撤对比</h2>
            <div id="drawdown_chart" class="chart-container"></div>
        </div>
        
        <!-- 年度收益对比 -->
        <div class="section">
            <h2>📊 年度收益对比</h2>
            <div id="annual_returns_chart" class="chart-container"></div>
        </div>
        
        <!-- 对比结论 -->
        <div class="section">
            <h2>💡 对比结论</h2>
            {self._generate_conclusion_html()}
        </div>
        
        <!-- 页脚 -->
        <div class="footer">
            <p>量化策略对比系统 v1.0.0 | 生成于 {datetime.now().year} 年</p>
        </div>
    </div>
    
    <script>
        {equity_chart}
        {drawdown_chart}
        {annual_returns_chart}
    </script>
</body>
</html>
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"✅ HTML对比报告已生成: {filepath}")
        return filepath
    
    def _generate_summary_table_html(self) -> str:
        """生成绩效指标对比表HTML"""
        summary_df = self.comparator.get_comparison_summary()
        
        # 找出各指标最优策略
        best_return = summary_df['累计收益'].idxmax()
        best_sharpe = summary_df['夏普比率'].idxmax()
        best_dd = summary_df['最大回撤'].idxmax()  # 回撤是负值,max是最小回撤
        
        html = '<table>\n<thead>\n<tr>\n'
        html += '<th>策略名称</th>\n'
        for col in summary_df.columns:
            html += f'<th>{col}</th>\n'
        html += '</tr>\n</thead>\n<tbody>\n'
        
        for strategy_name, row in summary_df.iterrows():
            html += '<tr>\n'
            # 策略名称（标记最优）
            badges = []
            if strategy_name == best_return:
                badges.append('🏆收益最优')
            if strategy_name == best_sharpe:
                badges.append('🏆夏普最优')
            if strategy_name == best_dd:
                badges.append('🏆回撤最小')
            
            badge_html = ''.join([f'<span class="winner-badge">{b}</span>' for b in badges])
            html += f'<td><strong>{strategy_name}</strong>{badge_html}</td>\n'
            
            # 各项指标
            for col, val in row.items():
                if col in ['累计收益', '年化收益', '年化波动率', '最大回撤', '胜率']:
                    val_str = f'{val:.2%}'
                else:
                    val_str = f'{val:.3f}'
                
                # 根据正负值设置颜色
                if col in ['累计收益', '年化收益', '夏普比率', '索提诺比率', '卡玛比率', '胜率']:
                    css_class = 'positive' if val > 0 else 'negative'
                elif col == '最大回撤':
                    css_class = 'positive' if val > -0.10 else 'negative'
                else:
                    css_class = ''
                
                html += f'<td class="{css_class}">{val_str}</td>\n'
            
            html += '</tr>\n'
        
        html += '</tbody>\n</table>'
        return html
    
    def _generate_equity_comparison_chart(self) -> str:
        """生成净值曲线对比图"""
        equity_df = self.comparator.get_equity_curves()
        
        fig = go.Figure()
        
        colors = ['#667eea', '#f39c12', '#e74c3c', '#27ae60', '#3498db']
        
        for idx, (strategy_name, equity_series) in enumerate(equity_df.items()):
            fig.add_trace(go.Scatter(
                x=[d.strftime('%Y-%m-%d') for d in equity_series.index],
                y=equity_series.values.tolist(),
                mode='lines',
                name=strategy_name,
                line=dict(width=2, color=colors[idx % len(colors)]),
                hovertemplate='%{y:.4f}<extra></extra>'
            ))
        
        fig.update_layout(
            title='策略净值曲线对比',
            xaxis_title='日期',
            yaxis_title='净值',
            hovermode='x unified',
            template='plotly_white',
            height=500,
            legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
        )
        
        return f"Plotly.newPlot('equity_chart', {json.dumps(fig.to_dict())});"
    
    def _generate_drawdown_comparison_chart(self) -> str:
        """生成回撤对比图"""
        equity_df = self.comparator.get_equity_curves()
        
        fig = go.Figure()
        colors = ['#667eea', '#f39c12', '#e74c3c', '#27ae60', '#3498db']
        
        for idx, (strategy_name, equity_series) in enumerate(equity_df.items()):
            # 计算回撤
            cummax = equity_series.cummax()
            drawdown = (equity_series - cummax) / cummax
            
            fig.add_trace(go.Scatter(
                x=[d.strftime('%Y-%m-%d') for d in drawdown.index],
                y=drawdown.values.tolist(),
                mode='lines',
                name=strategy_name,
                line=dict(width=2, color=colors[idx % len(colors)]),
                fill='tozeroy',
                fillcolor=colors[idx % len(colors)],
                opacity=0.3,
                hovertemplate='%{y:.2%}<extra></extra>'
            ))
        
        fig.update_layout(
            title='策略回撤对比',
            xaxis_title='日期',
            yaxis_title='回撤',
            hovermode='x unified',
            template='plotly_white',
            height=500,
            yaxis=dict(tickformat='.1%'),
            legend=dict(yanchor="bottom", y=0.01, xanchor="left", x=0.01)
        )
        
        return f"Plotly.newPlot('drawdown_chart', {json.dumps(fig.to_dict())});"
    
    def _generate_annual_returns_chart(self) -> str:
        """生成年度收益对比柱状图"""
        returns_df = self.comparator.get_returns_series()
        
        # 按年分组计算收益
        annual_returns = {}
        for strategy_name, returns_series in returns_df.items():
            yearly = returns_series.groupby(returns_series.index.year).apply(
                lambda x: (1 + x).prod() - 1
            )
            annual_returns[strategy_name] = yearly
        
        annual_df = pd.DataFrame(annual_returns)
        
        fig = go.Figure()
        colors = ['#667eea', '#f39c12', '#e74c3c', '#27ae60', '#3498db']
        
        for idx, strategy_name in enumerate(annual_df.columns):
            fig.add_trace(go.Bar(
                x=annual_df.index.tolist(),
                y=annual_df[strategy_name].values.tolist(),
                name=strategy_name,
                marker_color=colors[idx % len(colors)],
                hovertemplate='%{y:.2%}<extra></extra>'
            ))
        
        fig.update_layout(
            title='年度收益对比',
            xaxis_title='年份',
            yaxis_title='年度收益率',
            barmode='group',
            template='plotly_white',
            height=500,
            yaxis=dict(tickformat='.1%'),
            legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
        )
        
        return f"Plotly.newPlot('annual_returns_chart', {json.dumps(fig.to_dict())});"
    
    def _generate_conclusion_html(self) -> str:
        """生成对比结论"""
        summary_df = self.comparator.get_comparison_summary()
        
        # 找出各指标最优策略
        best_return = summary_df['累计收益'].idxmax()
        best_annual = summary_df['年化收益'].idxmax()
        best_sharpe = summary_df['夏普比率'].idxmax()
        best_dd = summary_df['最大回撤'].idxmax()
        best_sortino = summary_df['索提诺比率'].idxmax()
        
        # 计算差异
        returns_diff = summary_df.loc[best_return, '累计收益'] - summary_df['累计收益'].min()
        sharpe_diff = summary_df.loc[best_sharpe, '夏普比率'] - summary_df['夏普比率'].min()
        
        html = '<ul style="line-height: 2;">'
        html += f'<li><strong>累计收益最优：</strong>{best_return} ({summary_df.loc[best_return, "累计收益"]:.2%})，领先{returns_diff:.2%}</li>'
        html += f'<li><strong>年化收益最优：</strong>{best_annual} ({summary_df.loc[best_annual, "年化收益"]:.2%})</li>'
        html += f'<li><strong>夏普比率最优：</strong>{best_sharpe} ({summary_df.loc[best_sharpe, "夏普比率"]:.3f})，领先{sharpe_diff:.3f}</li>'
        html += f'<li><strong>最大回撤最小：</strong>{best_dd} ({summary_df.loc[best_dd, "最大回撤"]:.2%})</li>'
        html += f'<li><strong>索提诺比率最优：</strong>{best_sortino} ({summary_df.loc[best_sortino, "索提诺比率"]:.3f})</li>'
        
        # 综合推荐（简单计分法）
        scores = {}
        for strategy in summary_df.index:
            score = 0
            if strategy == best_return: score += 3
            if strategy == best_sharpe: score += 3
            if strategy == best_dd: score += 2
            if strategy == best_sortino: score += 1
            scores[strategy] = score
        
        recommended = max(scores, key=lambda x: scores[x])
        html += f'<li style="margin-top: 20px; padding: 15px; background: #e8f5e9; border-left: 4px solid #27ae60;">'
        html += f'<strong style="font-size: 18px;">🎯 综合推荐：{recommended}</strong><br>'
        html += f'该策略在多个关键指标上表现优异，风险收益比更佳。</li>'
        
        html += '</ul>'
        return html
    
    def export_comparison_csv(self, output_dir: str = "./data_cache/csv_exports/comparison") -> str:
        """
        导出对比数据为CSV
        
        Args:
            output_dir: 输出目录
        
        Returns:
            导出目录路径
        """
        # 如果是相对路径,转换为相对于当前文件所在目录的绝对路径
        if not os.path.isabs(output_dir):
            current_file = os.path.abspath(__file__)
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_file)))
            output_dir = os.path.join(project_root, output_dir.lstrip('./'))
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_dir = os.path.join(output_dir, f"comparison_{timestamp}")
        os.makedirs(export_dir, exist_ok=True)
        
        # 1. 导出指标对比表
        summary_df = self.comparator.get_comparison_summary()
        summary_df.to_csv(os.path.join(export_dir, 'metrics_comparison.csv'), 
                         encoding='utf-8-sig', float_format='%.6f')
        
        # 2. 导出净值曲线
        equity_df = self.comparator.get_equity_curves()
        equity_df.to_csv(os.path.join(export_dir, 'equity_comparison.csv'), 
                        encoding='utf-8-sig', float_format='%.6f')
        
        # 3. 导出收益序列
        returns_df = self.comparator.get_returns_series()
        returns_df.to_csv(os.path.join(export_dir, 'returns_comparison.csv'), 
                         encoding='utf-8-sig', float_format='%.6f')
        
        print(f"✅ CSV文件已导出到: {export_dir}")
        return export_dir
