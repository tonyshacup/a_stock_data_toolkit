"""
估值分析模块 - IMPLEMENTATION_PLAN.md
实现PE、PB、PEG等估值分析功能
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import logging
from pathlib import Path

from core.config import config
from collectors.market import MarketCollector
from collectors.financials import FinancialsCollector

logger = logging.getLogger(__name__)

class ValuationAnalyzer:
    """估值分析器"""

    def __init__(self):
        self.market_collector = MarketCollector()
        self.financials_collector = FinancialsCollector()

        # 行业PE分位数数据（模拟数据，实际应该从数据库获取）
        self.industry_pe_percentiles = {
            '银行': {'q25': 5.0, 'q50': 7.0, 'q75': 9.0},
            '房地产': {'q25': 8.0, 'q50': 12.0, 'q75': 16.0},
            '医药': {'q25': 25.0, 'q50': 35.0, 'q75': 45.0},
            '科技': {'q25': 30.0, 'q50': 45.0, 'q75': 60.0},
            '消费': {'q25': 20.0, 'q50': 30.0, 'q75': 40.0},
            '能源': {'q25': 10.0, 'q50': 15.0, 'q75': 20.0},
            '材料': {'q25': 15.0, 'q50': 20.0, 'q75': 25.0},
        }

    def analyze_pe_digestion(self, code: str, days: int = 60) -> Dict[str, Any]:
        """
        分析PE消化时间

        Args:
            code: 股票代码
            days: 分析天数

        Returns:
            包含PE消化分析结果的字典
        """
        try:
            # 获取历史行情数据
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            market_data = self.market_collector.collect_by_date_range(
                start_date.strftime('%Y-%m-%d'),
                end_date.strftime('%Y-%m-%d')
            )

            if market_data is None or market_data.empty:
                return {'error': '无法获取历史行情数据'}

            # 筛选目标股票
            stock_data = market_data[market_data['code'] == code]
            if stock_data.empty:
                return {'error': '找不到指定股票数据'}

            # 计算每日PE
            stock_data = stock_data.copy()
            stock_data['pe_ratio'] = stock_data['close'] / stock_data.get('eps', 1.0)

            # 计算PE消化
            current_pe = stock_data['pe_ratio'].iloc[-1]
            pe_history = stock_data['pe_ratio'].dropna()

            if len(pe_history) < 10:
                return {'error': 'PE历史数据不足'}

            # 计算PE分位数
            pe_percentile = (pe_history < current_pe).mean()

            # 计算PE消化天数
            digestion_days = 0
            pe_threshold = current_pe * 0.9  # 90%作为消化标准

            for pe in reversed(pe_history[:-1]):
                if pe <= pe_threshold:
                    break
                digestion_days += 1

            # 获取行业信息（模拟）
            industry = self._get_industry(code)

            # 估值状态判断
            valuation_status = self._determine_valuation_status(current_pe, industry, pe_percentile)

            return {
                'code': code,
                'current_pe': round(current_pe, 2),
                'pe_percentile': round(pe_percentile * 100, 1),
                'digestion_days': digestion_days,
                'industry': industry,
                'valuation_status': valuation_status,
                'pe_trend': '上升' if current_pe > pe_history.mean() else '下降',
                'pe_volatility': round(pe_history.std(), 2)
            }

        except Exception as e:
            logger.error(f"PE消化分析失败: {e}")
            return {'error': str(e)}

    def analyze_peg(self, code: str) -> Dict[str, Any]:
        """
        分析PEG比率

        Args:
            code: 股票代码

        Returns:
            包含PEG分析结果的字典
        """
        try:
            # 获取财务数据
            financials = self.financials_collector.collect_financials(code)
            if financials is None or financials.empty:
                return {'error': '无法获取财务数据'}

            # 获取行情数据
            market_data = self.market_collector.collect_latest()
            if market_data is None or market_data.empty:
                return {'error': '无法获取行情数据'}

            # 筛选目标股票
            stock_info = market_data[market_data['code'] == code]
            if stock_info.empty:
                return {'error': '找不到指定股票'}

            current_price = stock_info['close'].iloc[0]

            # 计算EPS
            latest_year = financials['year'].max()
            latest_quarter = financials[financials['year'] == latest_year]['quarter'].max()

            annual_eps = financials[
                (financials['year'] == latest_year) &
                (financials['quarter'] == latest_quarter)
            ]['eps'].iloc[0]

            # 计算PE
            pe_ratio = current_price / annual_eps if annual_eps != 0 else 0

            # 计算盈利增长率（模拟）
            # 实际应该从财务数据计算
            growth_rate = self._get_growth_rate(code)

            # 计算PEG
            peg_ratio = pe_ratio / growth_rate if growth_rate > 0 else 0

            # PEG评估
            peg_assessment = self._assess_peg(peg_ratio)

            return {
                'code': code,
                'current_price': round(current_price, 2),
                'eps': round(annual_eps, 4),
                'pe_ratio': round(pe_ratio, 2),
                'growth_rate': round(growth_rate, 2),
                'peg_ratio': round(peg_ratio, 2),
                'peg_assessment': peg_assessment,
                'industry_avg_peg': self._get_industry_avg_peg(code)
            }

        except Exception as e:
            logger.error(f"PEG分析失败: {e}")
            return {'error': str(e)}

    def analyze_pb_ratio(self, code: str) -> Dict[str, Any]:
        """
        分析PB比率

        Args:
            code: 股票代码

        Returns:
            包含PB分析结果的字典
        """
        try:
            # 获取财务数据
            financials = self.financials_collector.collect_financials(code)
            if financials is None or financials.empty:
                return {'error': '无法获取财务数据'}

            # 获取行情数据
            market_data = self.market_collector.collect_latest()
            if market_data is None or market_data.empty:
                return {'error': '无法获取行情数据'}

            # 筛选目标股票
            stock_info = market_data[market_data['code'] == code]
            if stock_info.empty:
                return {'error': '找不到指定股票'}

            current_price = stock_info['close'].iloc[0]
            market_cap = stock_info['market_cap'].iloc[0]

            # 计算每股净资产
            latest_year = financials['year'].max()
            latest_quarter = financials[financials['year'] == latest_year]['quarter'].max()

            book_value_per_share = financials[
                (financials['year'] == latest_year) &
                (financials['quarter'] == latest_quarter)
            ]['bps'].iloc[0]

            # 计算PB
            pb_ratio = current_price / book_value_per_share if book_value_per_share != 0 else 0

            # PB评估
            pb_assessment = self._assess_pb(pb_ratio, code)

            return {
                'code': code,
                'current_price': round(current_price, 2),
                'book_value_per_share': round(book_value_per_share, 2),
                'pb_ratio': round(pb_ratio, 2),
                'pb_assessment': pb_assessment,
                'industry_avg_pb': self._get_industry_avg_pb(code)
            }

        except Exception as e:
            logger.error(f"PB分析失败: {e}")
            return {'error': str(e)}

    def get_valuation_summary(self, code: str) -> Dict[str, Any]:
        """
        获取完整的估值摘要

        Args:
            code: 股票代码

        Returns:
            包含所有估值指标的摘要
        """
        try:
            # 并行获取各种估值分析
            pe_digestion = self.analyze_pe_digestion(code)
            peg_analysis = self.analyze_peg(code)
            pb_analysis = self.analyze_pb_ratio(code)

            # 检查是否有错误
            if any('error' in result for result in [pe_digestion, peg_analysis, pb_analysis]):
                # 返回第一个错误
                for result in [pe_digestion, peg_analysis, pb_analysis]:
                    if 'error' in result:
                        return result

            # 综合评估
            overall_assessment = self._comprehensive_valuation_assessment(
                pe_digestion, peg_analysis, pb_analysis
            )

            # 添加PS估值分析
            ps_analysis = self.analyze_ps_ratio(code)

            # 添加PCF估值分析
            pcf_analysis = self.analyze_pcf_ratio(code)

            # 添加股息率分析
            dividend_yield = self.analyze_dividend_yield(code)

            return {
                'code': code,
                'timestamp': datetime.now().isoformat(),
                'pe_digestion': pe_digestion,
                'peg_analysis': peg_analysis,
                'pb_analysis': pb_analysis,
                'ps_analysis': ps_analysis,
                'pcf_analysis': pcf_analysis,
                'dividend_yield': dividend_yield,
                'overall_assessment': overall_assessment,
                'recommendation': self._generate_investment_recommendation(
                    pe_digestion, peg_analysis, pb_analysis, ps_analysis,
                    pcf_analysis, dividend_yield, overall_assessment
                )
            }

        except Exception as e:
            logger.error(f"估值摘要生成失败: {e}")
            return {'error': str(e)}

    def _get_industry(self, code: str) -> str:
        """获取股票所属行业（模拟）"""
        # 实际应该从股票基本信息获取
        industry_map = {
            '000001': '银行',
            '000002': '房地产',
            '000858': '医药',
            '002415': '科技',
            '600519': '消费',
            '600028': '能源',
            '000063': '材料'
        }
        return industry_map.get(code[:6], '其他')

    def _get_growth_rate(self, code: str) -> float:
        """获取盈利增长率（模拟）"""
        # 实际应该从财务数据计算
        np.random.seed(int(code))
        return max(0, np.random.normal(0.15, 0.05))

    def _get_industry_avg_pe(self, code: str) -> float:
        """获取行业平均PE（模拟）"""
        industry = self._get_industry(code)
        if industry in self.industry_pe_percentiles:
            return self.industry_pe_percentiles[industry]['q50']
        return 25.0

    def _get_industry_avg_peg(self, code: str) -> float:
        """获取行业平均PEG（模拟）"""
        return 1.2

    def _get_industry_avg_pb(self, code: str) -> float:
        """获取行业平均PB（模拟）"""
        industry = self._get_industry(code)
        if industry == '银行':
            return 0.8
        elif industry == '房地产':
            return 1.2
        elif industry == '科技':
            return 3.0
        else:
            return 2.0

    def _determine_valuation_status(self, pe: float, industry: str, percentile: float) -> str:
        """判断估值状态"""
        industry_pe = self._get_industry_avg_pe(industry)

        if pe < industry_pe * 0.8:
            return '低估'
        elif pe > industry_pe * 1.2:
            return '高估'
        else:
            return '合理'

    def _assess_peg(self, peg: float) -> str:
        """评估PEG比率"""
        if peg < 0.5:
            return '极度低估'
        elif peg < 1.0:
            return '低估'
        elif peg < 1.5:
            return '合理'
        elif peg < 2.0:
            return '高估'
        else:
            return '极度高估'

    def _assess_pb(self, pb: float, code: str) -> str:
        """评估PB比率"""
        industry = self._get_industry(code)
        industry_avg = self._get_industry_avg_pb(code)

        if industry == '银行':
            if pb < industry_avg * 0.7:
                return '极度低估'
            elif pb < industry_avg:
                return '低估'
            elif pb < industry_avg * 1.3:
                return '合理'
            else:
                return '高估'
        else:
            if pb < industry_avg * 0.6:
                return '极度低估'
            elif pb < industry_avg:
                return '低估'
            elif pb < industry_avg * 1.5:
                return '合理'
            else:
                return '高估'

    def _comprehensive_valuation_assessment(self, pe_data: Dict, peg_data: Dict, pb_data: Dict) -> Dict:
        """综合估值评估"""
        assessment = {
            'valuation_level': '合理',
            'risk_level': '中等',
            'growth_potential': '中等',
            'metrics_count': 0,
            'positive_signals': 0,
            'negative_signals': 0
        }

        signals = []

        # PE分析信号
        if 'error' not in pe_data:
            assessment['metrics_count'] += 1
            signals.append(('PE', pe_data.get('valuation_status', '未知')))

            if pe_data.get('valuation_status') == '低估':
                assessment['positive_signals'] += 1
            elif pe_data.get('valuation_status') == '高估':
                assessment['negative_signals'] += 1

        # PEG分析信号
        if 'error' not in peg_data:
            assessment['metrics_count'] += 1
            peg_assessment = peg_data.get('peg_assessment', '未知')
            signals.append(('PEG', peg_assessment))

            if '低估' in peg_assessment:
                assessment['positive_signals'] += 1
            elif '高估' in peg_assessment:
                assessment['negative_signals'] += 1

        # PB分析信号
        if 'error' not in pb_data:
            assessment['metrics_count'] += 1
            pb_assessment = pb_data.get('pb_assessment', '未知')
            signals.append(('PB', pb_assessment))

            if '低估' in pb_assessment:
                assessment['positive_signals'] += 1
            elif '高估' in pb_assessment:
                assessment['negative_signals'] += 1

        # 综合判断
        if assessment['positive_signals'] > assessment['negative_signals']:
            assessment['valuation_level'] = '低估'
            assessment['growth_potential'] = '较高'
        elif assessment['negative_signals'] > assessment['positive_signals']:
            assessment['valuation_level'] = '高估'
            assessment['risk_level'] = '较高'

        assessment['signals'] = signals

        return assessment

    def _generate_investment_recommendation(self, pe_data: Dict, peg_data: Dict, pb_data: Dict, assessment: Dict) -> str:
        """生成投资建议"""
        if assessment['metrics_count'] == 0:
            return '数据不足，无法判断'

        positive_ratio = assessment['positive_signals'] / assessment['metrics_count']

        if positive_ratio >= 0.7:
            return '强烈买入'
        elif positive_ratio >= 0.5:
            return '买入'
        elif positive_ratio >= 0.3:
            return '持有'
        elif positive_ratio >= 0.1:
            return '减持'
        else:
            return '卖出'

    def analyze_stock(self, code: str) -> Dict[str, Any]:
        """
        股票估值分析（主入口）

        Args:
            code: 股票代码

        Returns:
            估值分析结果
        """
        try:
            # PE分析
            pe_data = self.analyze_pe_digestion(code)

            # PEG分析
            peg_data = self.analyze_peg(code)

            # PB分析
            pb_data = self.analyze_pb_ratio(code)

            # 综合评估
            assessment = self._comprehensive_valuation_assessment(pe_data, peg_data, pb_data)

            # 投资建议
            recommendation = self._generate_investment_recommendation(pe_data, peg_data, pb_data, assessment)

            # 估值评分（0-100）
            valuation_score = self._calculate_valuation_score(pe_data, peg_data, pb_data, assessment)

            return {
                "stock_code": code,
                "analysis_time": datetime.now().isoformat(),
                "pe_analysis": pe_data,
                "peg_analysis": peg_data,
                "pb_analysis": pb_data,
                "assessment": assessment,
                "recommendation": recommendation,
                "valuation_score": valuation_score,
                "risk_level": self._assess_risk_level(assessment)
            }

        except Exception as e:
            logger.error(f"分析股票 {code} 估值失败: {e}")
            return {
                "stock_code": code,
                "error": str(e),
                "analysis_time": datetime.now().isoformat()
            }

    def _calculate_valuation_score(self, pe_data: Dict, peg_data: Dict, pb_data: Dict, assessment: Dict) -> int:
        """
        计算估值评分（0-100）

        Args:
            pe_data: PE分析数据
            peg_data: PEG分析数据
            pb_data: PB分析数据
            assessment: 综合评估

        Returns:
            估值评分
        """
        score = 0

        # PE评分（30分）
        if pe_data.get('valuation_status') == '低估':
            score += 30
        elif pe_data.get('valuation_status') == '合理':
            score += 15

        # PEG评分（30分）
        if peg_data.get('assessment') == '低估':
            score += 30
        elif peg_data.get('assessment') == '合理':
            score += 15

        # PB评分（20分）
        if pb_data.get('assessment') == '低估':
            score += 20
        elif pb_data.get('assessment') == '合理':
            score += 10

        # 消化时间评分（20分）
        digestion_days = pe_data.get('digestion_days', 0)
        if digestion_days <= 10:
            score += 20
        elif digestion_days <= 30:
            score += 10
        elif digestion_days <= 60:
            score += 5

        return min(score, 100)

    def _assess_risk_level(self, assessment: Dict) -> str:
        """
        评估风险水平

        Args:
            assessment: 综合评估

        Returns:
            风险水平
        """
        positive_signals = assessment.get('positive_signals', 0)
        metrics_count = assessment.get('metrics_count', 1)
        positive_ratio = positive_signals / metrics_count

        if positive_ratio >= 0.8:
            return '低风险'
        elif positive_ratio >= 0.6:
            return '中等风险'
        elif positive_ratio >= 0.4:
            return '中高风险'
        else:
            return '高风险'

    def compare_with_industry(self, code: str) -> Dict[str, Any]:
        """
        与行业对比分析

        Args:
            code: 股票代码

        Returns:
            行业对比分析结果
        """
        try:
            # 获取分析数据
            analysis = self.analyze_stock(code)
            industry = self._get_industry(code)

            # 获取行业平均值
            industry_pe = self._get_industry_avg_pe(code)
            industry_pb = self._get_industry_avg_pb(code)

            # 计算相对估值
            pe_ratio = analysis.get('pe_analysis', {}).get('current_pe', 0)
            pb_ratio = analysis.get('pb_analysis', {}).get('current_pb', 0)

            pe_vs_industry = (pe_ratio - industry_pe) / industry_pe if industry_pe else 0
            pb_vs_industry = (pb_ratio - industry_pb) / industry_pb if industry_pb else 0

            return {
                "stock_code": code,
                "industry": industry,
                "industry_pe": industry_pe,
                "industry_pb": industry_pb,
                "stock_pe": pe_ratio,
                "stock_pb": pb_ratio,
                "pe_vs_industry": round(pe_vs_industry * 100, 2),
                "pb_vs_industry": round(pb_vs_industry * 100, 2),
                "relative_valuation": self._assess_relative_valuation(pe_vs_industry, pb_vs_industry),
                "analysis_time": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"行业对比分析失败: {e}")
            return {"error": str(e)}

    def _assess_relative_valuation(self, pe_vs_industry: float, pb_vs_industry: float) -> str:
        """
        评估相对估值水平

        Args:
            pe_vs_industry: PE相对于行业的差异
            pb_vs_industry: PB相对于行业的差异

        Returns:
            相对估值水平
        """
        avg_diff = (pe_vs_industry + pb_vs_industry) / 2

        if avg_diff < -20:
            return "显著低估"
        elif avg_diff < -10:
            return "相对低估"
        elif avg_diff <= 10:
            return "行业平均"
        elif avg_diff <= 20:
            return "相对高估"
        else:
            return "显著高估"