"""
数据分析模块 - 提供各种A股数据分析功能
包含：估值计算、技术分析、板块分析、市场情绪等
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

from api import normalize_code
from enhanced_api import (
    get_industry_comparison,
    get_enhanced_stock_data,
    market_sentiment_analysis,
    get_stock_fund_flow_120d,
    get_zhangting_pool,
    get_dragon_tiger_board
)
from query import get_market_query, get_financials_query

plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

class ValuationAnalyzer:
    """估值分析器"""

    def __init__(self):
        self.market_data = get_market_query().latest()
        self.financial_data = get_financials_query().latest()

    def calculate_pe_digestion(self, pe: float, eps_next: float, eps_cur: float) -> float:
        """计算PE消化时间（年）"""
        if pe <= 30 or eps_next <= eps_cur:
            return 0.0
        cagr = (eps_next / eps_cur - 1) if eps_cur > 0 else 0
        if cagr <= 0:
            return float('inf')
        import math
        return math.log(pe / 30) / math.log(1 + cagr)

    def calculate_peg(self, pe: float, cagr: float) -> float:
        """计算PEG"""
        if cagr <= 0:
            return float('inf')
        return pe / (cagr * 100)

    def valuation_framework(self, code: str) -> Dict:
        """
        基本面投资框架分析
        壁垒 → 增速 → PE消化 → PEG校验
        """
        result = {
            'code': code,
            'name': '',
            'valuation_status': '',
            'recommendation': '',
            'analysis': []
        }

        try:
            # 基础数据
            stock_info = self.market_data[self.market_data['code'] == code]
            if stock_info.empty:
                result['valuation_status'] = '未找到股票'
                return result

            row = stock_info.iloc[0]
            result['name'] = row['name']
            price = row['price']
            pe = row['pe_ttm'] if 'pe_ttm' in row and row['pe_ttm'] > 0 else 0

            # 财务数据
            fin = self.financial_data[self.financial_data['code'] == code]
            eps_cur = fin['eps'].iloc[0] if not fin.empty and 'eps' in fin.columns else 0
            eps_next = fin['eps_next'].iloc[0] if not fin.empty and 'eps_next' in fin.columns else 0
            revenue = fin['revenue_yi'].iloc[0] if not fin.empty and 'revenue_yi' in fin.columns else 0

            # 计算增长率
            cagr = (eps_next / eps_cur - 1) if eps_cur > 0 and eps_next > 0 else 0

            # 估值指标
            if pe > 0 and eps_cur > 0:
                pe_digestion = self.calculate_pe_digestion(pe, eps_next, eps_cur)
                peg = self.calculate_peg(pe, cagr)

                # 判断投资价值
                if pe <= 30 and peg <= 1.5:
                    status = "便宜"
                    recommendation = "买入"
                elif pe <= 50 and peg <= 2.5:
                    status = "合理"
                    recommendation = "持有"
                else:
                    status = "贵"
                    recommendation = "谨慎"

                result['valuation_status'] = status
                result['recommendation'] = recommendation

                # 分析过程
                result['analysis'].append(f"PE(TTM): {pe:.1f}x")
                result['analysis'].append(f"PEG: {peg:.2f}")
                result['analysis'].append(f"PE消化时间: {pe_digestion:.1f}年")
                result['analysis'].append(f"营收增速: {cagr*100:.1f}%")

                # 估值锚点
                if pe > 30:
                    target_price = 30 * eps_next
                    result['analysis'].append(f"目标价: {target_price:.2f}元")

        except Exception as e:
            result['valuation_status'] = f"分析失败: {e}"

        return result

    def screen_high_roe_stocks(self, min_roe: float = 15, min_revenue: float = 10) -> pd.DataFrame:
        """筛选高ROE股票"""
        if self.financial_data.empty:
            return pd.DataFrame()

        df = self.financial_data[
            (self.financial_data['roe_pct'] >= min_roe) &
            (self.financial_data['revenue_yi'] >= min_revenue)
        ].copy()

        # 计算PE（使用最新市值）
        df = df.merge(
            self.market_data[['code', 'price', 'mcap_yi']],
            on='code',
            how='left'
        )

        df['pe'] = df['price'] / (df['eps'] + 1e-6)
        df['peg'] = self.calculate_peg(df['pe'], df['roe_pct']/100)

        return df.sort_values('roe_pct', ascending=False)

    def screen_growth_stocks(self, min_cagr: float = 0.3, min_revenue: float = 5) -> pd.DataFrame:
        """筛选高增长股票"""
        if self.financial_data.empty:
            return pd.DataFrame()

        # 这里简化处理，实际需要EPS增长率
        df = self.financial_data[
            (self.financial_data['revenue_yi'] >= min_revenue)
        ].copy()

        # 估算增长率（ROE作为代理变量）
        df['estimated_cagr'] = df['roe_pct'] / 100

        df = df[df['estimated_cagr'] >= min_cagr].sort_values('estimated_cagr', ascending=False)

        return df[['code', 'name', 'revenue_yi', 'profit_yi', 'roe_pct', 'estimated_cagr']]

class SectorAnalyzer:
    """板块分析器"""

    def __init__(self):
        self.market_data = get_market_query().latest()

    def analyze_sector_strength(self, sector_name: str) -> Dict:
        """分析板块强度"""
        result = {
            'sector': sector_name,
            'strength': '',
            'leading_stocks': [],
            'industry_flow': {},
            'sentiment': {}
        }

        # 获取板块资金流
        # 这里简化处理，实际需要从板块资金流数据中筛选
        try:
            # 获取行业板块
            industries = get_industry_comparison(50)
            target_industry = industries[industries['name'].str.contains(sector_name, case=False)]

            if not target_industry.empty:
                # 计算板块强度
                change_pct = target_industry.iloc[0]['change_pct']
                if change_pct > 3:
                    strength = "强势"
                elif change_pct > 0:
                    strength = "温和"
                else:
                    strength = "弱势"

                result['strength'] = strength

                # 模拟获取板块内股票（实际需要板块归属数据）
                # 这里简单返回前几只
                result['leading_stocks'] = self.market_data.head(5)[['code', 'name', 'price', 'change_pct']].to_dict('records')

                # 资金流分析
                result['industry_flow'] = {
                    'net_inflow': 0,  # 实际需要从板块资金流获取
                    'up_count': target_industry.iloc[0]['up_count'],
                    'down_count': target_industry.iloc[0]['down_count']
                }

        except Exception as e:
            result['strength'] = f"分析失败: {e}"

        return result

    def get_sector_rotation_signal(self) -> pd.DataFrame:
        """行业轮动信号"""
        # 获取行业板块
        industries = get_industry_comparison(50)

        # 计算动量信号（前5日涨幅）
        industries['momentum_score'] = industries['change_pct'] * industries['up_count'] / (industries['up_count'] + industries['down_count'] + 1)

        # 排序
        rotation = industries.sort_values('momentum_score', ascending=False)

        return rotation

    def analyze_industry_chain(self) -> Dict:
        """产业链分析"""
        # 这里简化处理，实际需要构建产业链数据
        result = {
            'hot_industries': [],
            'chain_analysis': {}
        }

        # 热门行业
        industries = get_industry_comparison(10)

        for _, ind in industries.iterrows():
            result['hot_industries'].append({
                'name': ind['name'],
                'change_pct': ind['change_pct'],
                'leader': ind['leader'],
                'up_count': ind['up_count'],
                'down_count': ind['down_count']
            })

        # 产业链分析（简化版）
        result['chain_analysis'] = {
            '新能源': {
                'upstream': ['锂矿', '硅料'],
                'midstream': ['电池', '组件'],
                'downstream': ['光伏发电', '新能源汽车']
            },
            '半导体': {
                'design': ['芯片设计'],
                'manufacturing': ['晶圆制造'],
                'packaging': ['封装测试']
            }
        }

        return result

class TechnicalAnalyzer:
    """技术分析器"""

    def __init__(self):
        from api import get_all_stocks_quotes
        self.market_data = get_market_query().latest()

    def calculate_moving_average(self, df: pd.DataFrame, window: int = 20) -> pd.Series:
        """计算移动平均线"""
        return df['close'].rolling(window=window).mean()

    def calculate_rsi(self, df: pd.DataFrame, window: int = 14) -> pd.Series:
        """计算RSI指标"""
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def analyze_support_resistance(self, df: pd.DataFrame) -> Dict:
        """分析支撑阻力位"""
        if len(df) < 20:
            return {}

        # 简单的高低点识别
        highs = df['high'].rolling(window=5, center=True).max()
        lows = df['low'].rolling(window=5, center=True).min()

        # 获取最近的高点和低点
        recent_high = df['high'].iloc[-20:].max()
        recent_low = df['low'].iloc[-20:].min()

        return {
            'resistance': recent_high,
            'support': recent_low,
            'resistance_range': (recent_high * 0.98, recent_high * 1.02),
            'support_range': (recent_low * 0.98, recent_low * 1.02)
        }

    def volume_analysis(self, df: pd.DataFrame) -> Dict:
        """成交量分析"""
        if df.empty:
            return {}

        # 量比（当前成交量/平均成交量）
        avg_vol = df['volume'].rolling(window=20).mean()
        vol_ratio = df['volume'] / avg_vol

        # 量价关系
        price_change = df['close'].pct_change()
        volume_price_corr = df[['volume', 'close']].corr().iloc[0, 1]

        return {
            'volume_ratio': vol_ratio.iloc[-1] if not vol_ratio.empty else 1,
            'avg_volume': avg_vol.iloc[-1] if not avg_vol.empty else 0,
            'volume_price_corr': volume_price_corr,
            'volume_trend': 'increasing' if vol_ratio.iloc[-1] > 1.5 else 'decreasing'
        }

class MarketMoodAnalyzer:
    """市场情绪分析器"""

    def __init__(self):
        self.sentiment = market_sentiment_analysis()

    def analyze_market_mood(self) -> Dict:
        """市场情绪分析"""
        mood = {
            'overall': 'unknown',
            'breadth': {},
            'sentiment_indicators': {},
            'risk_level': 'medium'
        }

        try:
            # 涨跌停分析
            zt_count = self.sentiment.get('zt_count', 0)
            # dtb_count = len(self.sentiment.get('dragon_tiger', []))  # 龙虎榜数量

            # 计算市场广度
            if self.sentiment.get('industry_top'):
                up_industries = sum(1 for ind in self.sentiment['industry_top'] if ind['change_pct'] > 0)
                total_industries = len(self.sentiment['industry_top'])
                breadth_ratio = up_industries / total_industries

                if breadth_ratio > 0.7:
                    mood['breadth']['status'] = '强势'
                elif breadth_ratio > 0.4:
                    mood['breadth']['status'] = '震荡'
                else:
                    mood['breadth']['status'] = '弱势'

                mood['breadth']['ratio'] = breadth_ratio

            # 情绪指标
            mood['sentiment_indicators'] = {
                'zt_count': zt_count,
                'market_status': 'normal' if zt_count < 50 else 'hot',
                'risk_level': self._assess_risk_level()
            }

            # 整体情绪
            if mood['breadth']['status'] == '强势' and mood['sentiment_indicators']['market_status'] == 'hot':
                mood['overall'] = '乐观'
            elif mood['breadth']['status'] == '弱势':
                mood['overall'] = '悲观'
            else:
                mood['overall'] = '中性'

        except Exception as e:
            mood['overall'] = f"分析失败: {e}"

        return mood

    def _assess_risk_level(self) -> str:
        """评估风险水平"""
        zt_count = self.sentiment.get('zt_count', 0)

        if zt_count > 100:
            return 'high'
        elif zt_count > 50:
            return 'medium'
        else:
            return 'low'

    def generate_investment_suggestion(self) -> str:
        """生成投资建议"""
        mood = self.analyze_market_mood()

        if mood['overall'] == '乐观':
            return "市场情绪乐观，可适当积极布局，注意控制仓位"
        elif mood['overall'] == '悲观':
            return "市场情绪悲观，建议谨慎观望，关注防御性板块"
        else:
            return "市场情绪中性，结构性机会，注意板块轮动"

class ComprehensiveAnalyzer:
    """综合分析器"""

    def __init__(self):
        self.valuation = ValuationAnalyzer()
        self.sector = SectorAnalyzer()
        self.technical = TechnicalAnalyzer()
        self.mood = MarketMoodAnalyzer()

    def generate_daily_report(self, date: str = None) -> Dict:
        """生成每日分析报告"""
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        report = {
            'date': date,
            'market_overview': {},
            'valuation_analysis': {},
            'sector_rotation': {},
            'market_sentiment': {},
            'investment_strategy': '',
            'risk_alert': []
        }

        try:
            # 市场概览
            market = get_market_query().latest()
            if not market.empty:
                report['market_overview'] = {
                    'total_stocks': len(market),
                    'up_count': (market['change_pct'] > 0).sum(),
                    'down_count': (market['change_pct'] < 0).sum(),
                    'limit_up_count': (market['change_pct'] >= 9.8).sum(),
                    'limit_down_count': (market['change_pct'] <= -9.8).sum()
                }

            # 估值分析
            # 筛选有PE数据的股票
            valid_pe = market[market['pe_ttm'] > 0]
            if not valid_pe.empty:
                report['valuation_analysis'] = {
                    'avg_pe': valid_pe['pe_ttm'].mean(),
                    'pe_distribution': {
                        'under_15': (valid_pe['pe_ttm'] < 15).sum(),
                        '15_30': ((valid_pe['pe_ttm'] >= 15) & (valid_pe['pe_ttm'] <= 30)).sum(),
                        'over_30': (valid_pe['pe_ttm'] > 30).sum()
                    }
                }

            # 板块轮动
            rotation = self.sector.get_sector_rotation_signal()
            report['sector_rotation'] = {
                'top_sectors': rotation.head(5)['name'].tolist(),
                'bottom_sectors': rotation.tail(3)['name'].tolist()
            }

            # 市场情绪
            sentiment = self.mood.analyze_market_mood()
            report['market_sentiment'] = sentiment

            # 投资策略
            report['investment_strategy'] = self.mood.generate_investment_suggestion()

            # 风险提示
            if sentiment['overall'] == '悲观':
                report['risk_alert'].append("市场情绪低迷，注意风险控制")
            if report['market_overview'].get('limit_down_count', 0) > 50:
                report['risk_alert'].append("跌停股票较多，市场风险较大")

        except Exception as e:
            report['error'] = str(e)

        return report

    def export_report_to_html(self, report: Dict, filename: str = None) -> str:
        """导出报告为HTML"""
        if filename is None:
            filename = f"market_report_{datetime.now().strftime('%Y%m%d')}.html"

        html_template = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>A股市场分析报告 - {report['date']}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                h1, h2 {{ color: #333; }}
                .section {{ margin-bottom: 30px; }}
                .stat {{ display: inline-block; margin: 10px; padding: 10px; background: #f5f5f5; }}
                .alert {{ color: red; }}
            </style>
        </head>
        <body>
            <h1>A股市场分析报告 - {report['date']}</h1>

            <div class="section">
                <h2>市场概览</h2>
                <div class="stat">总股票数: {report['market_overview'].get('total_stocks', 0)}</div>
                <div class="stat">上涨: {report['market_overview'].get('up_count', 0)}</div>
                <div class="stat">下跌: {report['market_overview'].get('down_count', 0)}</div>
                <div class="stat">涨停: {report['market_overview'].get('limit_up_count', 0)}</div>
                <div class="stat">跌停: {report['market_overview'].get('limit_down_count', 0)}</div>
            </div>

            <div class="section">
                <h2>估值分析</h2>
                <p>平均PE: {report['valuation_analysis'].get('avg_pe', 0):.1f}x</p>
                <p>PE分布:</p>
                <ul>
                    <li>PE<15: {report['valuation_analysis']['pe_distribution']['under_15']} 只</li>
                    <li>15-30: {report['valuation_analysis']['pe_distribution']['15_30']} 只</li>
                    <li>PE>30: {report['valuation_analysis']['pe_distribution']['over_30']} 只</li>
                </ul>
            </div>

            <div class="section">
                <h2>板块轮动</h2>
                <p>领涨板块: {', '.join(report['sector_rotation']['top_sectors'])}</p>
                <p>领跌板块: {', '.join(report['sector_rotation']['bottom_sectors'])}</p>
            </div>

            <div class="section">
                <h2>市场情绪</h2>
                <p>整体情绪: {report['market_sentiment']['overall']}</p>
                <p>风险水平: {report['market_sentiment']['risk_level']}</p>
            </div>

            <div class="section">
                <h2>投资策略</h2>
                <p>{report['investment_strategy']}</p>
            </div>

            <div class="section">
                <h2>风险提示</h2>
                {' '.join([f'<div class="alert">{alert}</div>' for alert in report['risk_alert']])}
            </div>
        </body>
        </html>
        """

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html_template)

        return filename

# === 便捷函数 ===

def generate_daily_analysis():
    """生成每日分析"""
    analyzer = ComprehensiveAnalyzer()
    report = analyzer.generate_daily_report()

    # 导出HTML
    html_file = analyzer.export_report_to_html(report)
    print(f"分析报告已保存: {html_file}")

    return report

def analyze_stock_valuation(code: str):
    """分析单只股票估值"""
    analyzer = ValuationAnalyzer()
    return analyzer.valuation_framework(code)

def find_high_roe_stocks(min_roe: float = 15, min_revenue: float = 10):
    """查找高ROE股票"""
    analyzer = ValuationAnalyzer()
    return analyzer.screen_high_roe_stocks(min_roe, min_revenue)

def get_sector_rotation_signal():
    """获取板块轮动信号"""
    analyzer = SectorAnalyzer()
    return analyzer.get_sector_rotation_signal()