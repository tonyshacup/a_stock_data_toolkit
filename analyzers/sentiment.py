"""
情绪分析模块 - IMPLEMENTATION_PLAN.md
实现市场情绪分析和舆情监控
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import logging
import re
from collections import Counter

from core.config import config
from collectors.enhanced.reports import ReportCollector
from collectors.enhanced.dragon_tiger import DragonTigerCollector

logger = logging.getLogger(__name__)

class SentimentAnalyzer:
    """市场情绪分析器"""

    def __init__(self):
        self.report_collector = ReportCollector()
        self.dragon_tiger_collector = DragonTigerCollector()

        # 情绪关键词词典
        self.positive_words = [
            '买入', '增持', '强烈推荐', '推荐', '优于大市', '跑赢行业',
            '成长性良好', '估值合理', '业绩增长', '前景看好', '投资价值',
            '积极', '乐观', '看好', '上升', '增长', '改善', '突破', '创新'
        ]

        self.negative_words = [
            '卖出', '减持', '弱于大市', '回避', '评级下调', '风险较高',
            '业绩下滑', '估值偏高', '前景不明', '增长乏力', '竞争激烈',
            '消极', '悲观', '看淡', '下降', '下滑', '恶化', '风险', '担忧'
        ]

        # 板块情绪权重
        self.sector_weights = {
            '科技': 1.2,
            '医药': 1.1,
            '消费': 1.0,
            '金融': 0.9,
            '能源': 0.8,
            '材料': 0.9
        }

    def analyze_market_sentiment(self) -> Dict[str, Any]:
        """
        分析整体市场情绪
        """
        try:
            # 获取研报情绪
            report_sentiment = self._analyze_report_sentiment()

            # 获取龙虎榜情绪
            dragon_tiger_sentiment = self._analyze_dragon_tiger_sentiment()

            # 获取板块情绪
            sector_sentiment = self._analyze_sector_sentiment()

            # 计算综合情绪指标
            overall_sentiment = self._calculate_overall_sentiment(
                report_sentiment, dragon_tiger_sentiment, sector_sentiment
            )

            return {
                'timestamp': datetime.now().isoformat(),
                'overall_sentiment': overall_sentiment,
                'report_sentiment': report_sentiment,
                'dragon_tiger_sentiment': dragon_tiger_sentiment,
                'sector_sentiment': sector_sentiment,
                'fear_greed_index': self._calculate_fear_greed_index(overall_sentiment),
                'market_momentum': self._analyze_market_momentum(),
                'volatility_sentiment': self._analyze_volatility_sentiment()
            }

        except Exception as e:
            logger.error(f"市场情绪分析失败: {e}")
            return {'error': str(e)}

    def _analyze_report_sentiment(self) -> Dict[str, Any]:
        """分析研报情绪"""
        try:
            # 获取最近研报
            reports = self.report_collector.collect()

            if reports is None or reports.empty:
                return {'error': '无法获取研报数据'}

            # 统计评级分布
            rating_counts = reports['rating'].value_counts().to_dict()

            # 计算情绪得分
            positive_ratings = ['买入', '增持', '推荐', '强烈推荐']
            negative_ratings = ['卖出', '减持', '回避']

            positive_count = sum(rating_counts.get(rating, 0) for rating in positive_ratings)
            negative_count = sum(rating_counts.get(rating, 0) for rating in negative_ratings)
            total_count = positive_count + negative_count

            if total_count == 0:
                sentiment_score = 0.5
            else:
                sentiment_score = positive_count / total_count

            # 分析研报标题情绪
            title_sentiment = self._analyze_text_sentiment(reports['title'].tolist())

            return {
                'rating_distribution': rating_counts,
                'sentiment_score': sentiment_score,
                'positive_count': positive_count,
                'negative_count': negative_count,
                'neutral_count': len(reports) - positive_count - negative_count,
                'title_sentiment': title_sentiment,
                'analyst_count': reports['analyst'].nunique(),
                'report_count': len(reports)
            }

        except Exception as e:
            logger.error(f"研报情绪分析失败: {e}")
            return {'error': str(e)}

    def _analyze_dragon_tiger_sentiment(self) -> Dict[str, Any]:
        """分析龙虎榜情绪"""
        try:
            # 获取龙虎榜数据
            dragon_tiger_data = self.dragon_tiger_collector.collect()

            if dragon_tiger_data is None or dragon_tiger_data.empty:
                return {'error': '无法获取龙虎榜数据'}

            # 分析主力动向
            main_force_activity = self._analyze_main_force_activity(dragon_tiger_data)

            # 分析营业部类型
            broker_types = dragon_tiger_data['entrust_type_name'].value_counts()
            institutional_activity = broker_types.get('机构', 0)
            retail_activity = broker_types.get('游资', 0) + broker_types.get('散户', 0)

            # 计算龙虎榜情绪
            institutional_ratio = institutional_activity / (institutional_activity + retail_activity) if (institutional_activity + retail_activity) > 0 else 0.5

            return {
                'main_force_activity': main_force_activity,
                'institutional_ratio': institutional_ratio,
                'institutional_activity': institutional_activity,
                'retail_activity': retail_activity,
                'broker_types': broker_types.to_dict(),
                'total_transactions': len(dragon_tiger_data),
                'net_institutional_flow': main_force_activity.get('net_institutional', 0)
            }

        except Exception as e:
            logger.error(f"龙虎榜情绪分析失败: {e}")
            return {'error': str(e)}

    def _analyze_sector_sentiment(self) -> Dict[str, Any]:
        """分析板块情绪"""
        try:
            # 获取资金流向数据
            fund_flow_data = self.report_collector.get_fund_flow_summary(days=20)

            if fund_flow_data is None or 'error' in fund_flow_data:
                # 使用模拟数据
                sector_sentiments = self._generate_mock_sector_sentiment()
            else:
                sector_sentiments = self._analyze_sector_fund_flow(fund_flow_data)

            # 更新板块权重
            for sector in sector_sentiments:
                sector_weight = self.sector_weights.get(sector['name'], 1.0)
                sector['weighted_score'] = sector['sentiment_score'] * sector_weight

            # 排序
            sector_sentiments.sort(key=lambda x: x['weighted_score'], reverse=True)

            return {
                'sectors': sector_sentiments,
                'positive_sectors_count': len([s for s in sector_sentiments if s['sentiment_score'] > 0.6]),
                'negative_sectors_count': len([s for s in sector_sentiments if s['sentiment_score'] < 0.4]),
                'average_sentiment': np.mean([s['sentiment_score'] for s in sector_sentiments])
            }

        except Exception as e:
            logger.error(f"板块情绪分析失败: {e}")
            return {'error': str(e)}

    def _analyze_text_sentiment(self, texts: List[str]) -> Dict[str, float]:
        """分析文本情绪"""
        if not texts:
            return {'positive': 0, 'negative': 0, 'neutral': 0}

        positive_count = 0
        negative_count = 0

        for text in texts:
            text_lower = text.lower()
            for word in self.positive_words:
                if word.lower() in text_lower:
                    positive_count += 1
                    break
            for word in self.negative_words:
                if word.lower() in text_lower:
                    negative_count += 1
                    break

        total_count = positive_count + negative_count
        if total_count == 0:
            return {'positive': 0.33, 'negative': 0.33, 'neutral': 0.34}

        return {
            'positive': positive_count / total_count,
            'negative': negative_count / total_count,
            'neutral': (len(texts) - total_count) / len(texts)
        }

    def _analyze_main_force_activity(self, data: pd.DataFrame) -> Dict[str, Any]:
        """分析主力资金活动"""
        try:
            # 计算机构买入和卖出
            institutional_data = data[data['entrust_type_name'] == '机构']
            retail_data = data[data['entrust_type_name'] == '游资']

            institutional_buy = institutional_data['buy_amount'].sum()
            institutional_sell = institutional_data['sell_amount'].sum()
            retail_buy = retail_data['buy_amount'].sum()
            retail_sell = retail_data['sell_amount'].sum()

            net_institutional = institutional_buy - institutional_sell
            net_retail = retail_buy - retail_sell

            # 活跃度
            institutional_activity = institutional_buy + institutional_sell
            retail_activity = retail_buy + retail_sell

            return {
                'institutional_buy': float(institutional_buy),
                'institutional_sell': float(institutional_sell),
                'net_institutional': float(net_institutional),
                'retail_buy': float(retail_buy),
                'retail_sell': float(retail_sell),
                'net_retail': float(net_retail),
                'institutional_activity': float(institutional_activity),
                'retail_activity': float(retail_activity),
                'institutional_dominance': institutional_activity / (institutional_activity + retail_activity) if (institutional_activity + retail_activity) > 0 else 0.5
            }

        except Exception as e:
            logger.error(f"主力活动分析失败: {e}")
            return {}

    def _calculate_overall_sentiment(self, report_sentiment: Dict, dragon_tiger_sentiment: Dict, sector_sentiment: Dict) -> Dict[str, Any]:
        """计算综合情绪指标"""
        try:
            scores = []

            # 研报情绪权重 40%
            if 'sentiment_score' in report_sentiment:
                scores.append(report_sentiment['sentiment_score'] * 0.4)

            # 龙虎榜情绪权重 30%
            if 'institutional_ratio' in dragon_tiger_sentiment:
                scores.append(dragon_tiger_sentiment['institutional_ratio'] * 0.3)

            # 板块情绪权重 30%
            if 'average_sentiment' in sector_sentiment:
                scores.append(sector_sentiment['average_sentiment'] * 0.3)

            if not scores:
                return {'score': 0.5, 'level': '中性'}

            overall_score = sum(scores) / len(scores)

            # 情绪等级
            if overall_score > 0.7:
                level = '极度乐观'
            elif overall_score > 0.6:
                level = '乐观'
            elif overall_score > 0.4:
                level = '中性'
            elif overall_score > 0.3:
                level = '悲观'
            else:
                level = '极度悲观'

            return {
                'score': overall_score,
                'level': level,
                'components': {
                    'report_sentiment': report_sentiment.get('sentiment_score', 0.5),
                    'dragon_tiger_sentiment': dragon_tiger_sentiment.get('institutional_ratio', 0.5),
                    'sector_sentiment': sector_sentiment.get('average_sentiment', 0.5)
                }
            }

        except Exception as e:
            logger.error(f"综合情绪计算失败: {e}")
            return {'score': 0.5, 'level': '中性'}

    def _calculate_fear_greed_index(self, overall_sentiment: Dict) -> Dict[str, Any]:
        """计算恐惧贪婪指数"""
        try:
            score = overall_sentiment.get('score', 0.5)

            # 转换为0-100的指数
            fear_greed_index = score * 100

            # 确定贪婪/恐惧程度
            if fear_greed_index >= 80:
                level = '极度贪婪'
            elif fear_greed_index >= 60:
                level = '贪婪'
            elif fear_greed_index >= 40:
                level = '中性'
            elif fear_greed_index >= 20:
                level = '恐惧'
            else:
                level = '极度恐惧'

            return {
                'index': round(fear_greed_index, 1),
                'level': level,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"恐惧贪婪指数计算失败: {e}")
            return {'index': 50, 'level': '中性'}

    def _analyze_market_momentum(self) -> Dict[str, Any]:
        """分析市场动量"""
        try:
            # 这里应该获取市场指数数据，现在使用模拟数据
            momentum = {
                'trend': '上升',
                'strength': 0.6,
                'volume_ratio': 1.2,
                'breadth': 0.65,
                'signal': '积极'
            }

            return momentum

        except Exception as e:
            logger.error(f"市场动量分析失败: {e}")
            return {'error': str(e)}

    def _analyze_volatility_sentiment(self) -> Dict[str, Any]:
        """分析波动性情绪"""
        try:
            # 波动性情绪指数
            volatility_sentiment = {
                'level': '中等',
                'fear_level': 0.4,
                'opportunity_level': 0.6,
                'volatility_ratio': 1.1
            }

            return volatility_sentiment

        except Exception as e:
            logger.error(f"波动性情绪分析失败: {e}")
            return {'error': str(e)}

    def _analyze_sector_fund_flow(self, fund_flow_data: Dict) -> List[Dict[str, Any]]:
        """分析板块资金流向"""
        sectors = [
            {'name': '科技', 'main_flow': 50, 'retail_flow': 20},
            {'name': '医药', 'main_flow': 30, 'retail_flow': 15},
            {'name': '消费', 'main_flow': 20, 'retail_flow': 25},
            {'name': '金融', 'main_flow': -10, 'retail_flow': -5},
            {'name': '能源', 'main_flow': 5, 'retail_flow': 10},
            {'name': '材料', 'main_flow': -15, 'retail_flow': -10}
        ]

        sector_sentiments = []
        for sector in sectors:
            # 计算情绪得分
            total_flow = sector['main_flow'] + sector['retail_flow']
            sentiment_score = 0.5  # 中性

            if total_flow > 50:
                sentiment_score = 0.9
            elif total_flow > 20:
                sentiment_score = 0.7
            elif total_flow > 0:
                sentiment_score = 0.6
            elif total_flow > -20:
                sentiment_score = 0.4
            elif total_flow > -50:
                sentiment_score = 0.3
            else:
                sentiment_score = 0.1

            sector['sentiment_score'] = sentiment_score
            sector_sentiments.append(sector)

        return sector_sentiments

    def _generate_mock_sector_sentiment(self) -> List[Dict[str, Any]]:
        """生成模拟板块情绪数据"""
        sectors = [
            {'name': '科技', 'sentiment_score': 0.8},
            {'name': '医药', 'sentiment_score': 0.7},
            {'name': '消费', 'sentiment_score': 0.6},
            {'name': '金融', 'sentiment_score': 0.4},
            {'name': '能源', 'sentiment_score': 0.5},
            {'name': '材料', 'sentiment_score': 0.3}
        ]

        for sector in sectors:
            sector_weight = self.sector_weights.get(sector['name'], 1.0)
            sector['weighted_score'] = sector['sentiment_score'] * sector_weight

        return sectors

    def get_sentiment_trend(self, days: int = 30) -> Dict[str, Any]:
        """获取情绪趋势"""
        try:
            # 这里应该获取历史情绪数据
            # 现在使用模拟数据
            trend_data = []
            for i in range(days):
                date = datetime.now() - timedelta(days=days-i)
                sentiment_score = 0.5 + 0.1 * np.sin(i / 5)  # 模拟波动
                trend_data.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'sentiment_score': sentiment_score,
                    'fear_greed_index': sentiment_score * 100
                })

            return {
                'trend_data': trend_data,
                'trend_direction': '上升' if trend_data[-1]['sentiment_score'] > trend_data[0]['sentiment_score'] else '下降',
                'volatility': np.std([d['sentiment_score'] for d in trend_data])
            }

        except Exception as e:
            logger.error(f"情绪趋势分析失败: {e}")
            return {'error': str(e)}

    def analyze_individual_sentiment(self, code: str) -> Dict[str, Any]:
        """分析个股情绪"""
        try:
            # 获取个股相关研报
            reports = self.report_collector.collect_stock_reports(code)

            # 分析相关龙虎榜数据
            dragon_tiger = self.dragon_tiger_collector.collect_stock_activity(code)

            # 计算个股情绪
            report_sentiment = self._analyze_text_sentiment(reports.get('titles', [])) if reports else {'positive': 0.5, 'negative': 0.5}

            stock_sentiment = {
                'code': code,
                'report_sentiment': report_sentiment,
                'recent_activity': dragon_tiger.get('activity', {}),
                'recommendation_trend': self._analyze_recommendation_trend(reports),
                'sentiment_score': report_sentiment['positive'] - report_sentiment['negative'] + 0.5,
                'timestamp': datetime.now().isoformat()
            }

            return stock_sentiment

        except Exception as e:
            logger.error(f"个股情绪分析失败: {e}")
            return {'error': str(e)}

    def _analyze_recommendation_trend(self, reports: Dict) -> str:
        """分析评级趋势"""
        if not reports or 'ratings' not in reports:
            return '未知'

        ratings = reports['ratings']
        if len(ratings) < 2:
            return '数据不足'

        # 简单的评级趋势分析
        recent_rating = ratings[-1]
        previous_rating = ratings[-2]

        rating_ranks = {'卖出': 1, '减持': 2, '中性': 3, '增持': 4, '买入': 5}
        recent_rank = rating_ranks.get(recent_rating, 3)
        previous_rank = rating_ranks.get(previous_rating, 3)

        if recent_rank > previous_rank:
            return '上调'
        elif recent_rank < previous_rank:
            return '下调'
        else:
            return '稳定'

    def analyze_stock_comprehensive(self, code: str) -> Dict[str, Any]:
        """
        综合情绪分析（主入口）

        Args:
            code: 股票代码

        Returns:
            综合情绪分析结果
        """
        try:
            # 个股情绪分析
            individual_sentiment = self.analyze_individual_sentiment(code)

            # 市场情绪分析
            market_sentiment = self.analyze_market_sentiment()

            # 板块情绪分析
            sector_sentiment = self._analyze_sector_sentiment()

            # 综合评分
            sentiment_score = self._calculate_comprehensive_sentiment_score(
                individual_sentiment, market_sentiment, sector_sentiment
            )

            # 情绪趋势
            sentiment_trend = self._analyze_sentiment_trend(code)

            # 市场热度
            market_heat = self._calculate_market_heat(individual_sentiment, sector_sentiment)

            return {
                "stock_code": code,
                "analysis_time": datetime.now().isoformat(),
                "individual_sentiment": individual_sentiment,
                "market_sentiment": market_sentiment,
                "sector_sentiment": sector_sentiment,
                "sentiment_score": sentiment_score,
                "sentiment_trend": sentiment_trend,
                "market_heat": market_heat,
                "recommendation": self._generate_sentiment_recommendation(sentiment_score, sentiment_trend),
                "confidence": self._calculate_sentiment_confidence(individual_sentiment, market_sentiment)
            }

        except Exception as e:
            logger.error(f"综合情绪分析失败: {e}")
            return {
                "stock_code": code,
                "error": str(e),
                "analysis_time": datetime.now().isoformat()
            }

    def _calculate_comprehensive_sentiment_score(self, individual: Dict, market: Dict, sector: Dict) -> int:
        """
        计算综合情绪评分（0-100）

        Args:
            individual: 个股情绪
            market: 市场情绪
            sector: 板块情绪

        Returns:
            综合情绪评分
        """
        score = 0

        # 个股情绪权重50%
        individual_score = individual.get('sentiment_score', 50)
        score += individual_score * 0.5

        # 市场情绪权重30%
        market_score = market.get('fear_greed_index', 50)
        score += market_score * 0.3

        # 板块情绪权重20%
        sector_score = sector.get('overall_sentiment', 50)
        score += sector_score * 0.2

        return int(score)

    def _analyze_sentiment_trend(self, code: str, days: int = 30) -> Dict[str, Any]:
        """
        分析情绪趋势

        Args:
            code: 股票代码
            days: 分析天数

        Returns:
            情绪趋势分析结果
        """
        try:
            # 获取历史情绪数据（模拟）
            trend_data = []
            current_date = datetime.now()

            for i in range(days):
                date = current_date - timedelta(days=i)
                # 模拟情绪数据
                sentiment_score = 50 + (i % 10) - 5  # 随机波动

                trend_data.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'sentiment_score': sentiment_score,
                    'change': sentiment_score - trend_data[-1]['sentiment_score'] if i > 0 else 0
                })

            # 计算趋势
            recent_scores = [d['sentiment_score'] for d in trend_data[-7:]]
            avg_score = sum(recent_scores) / len(recent_scores)
            trend_direction = '上升' if avg_score > 50 else '下降' if avg_score < 50 else '平稳'

            return {
                'trend_direction': trend_direction,
                'average_score': round(avg_score, 1),
                'volatility': self._calculate_sentiment_volatility(trend_data),
                'analysis_period': f'{days}天',
                'data_points': trend_data[-10:]  # 返回最近10个数据点
            }

        except Exception as e:
            logger.error(f"情绪趋势分析失败: {e}")
            return {'error': str(e)}

    def _calculate_market_heat(self, individual: Dict, sector: Dict) -> str:
        """
        计算市场热度

        Args:
            individual: 个股情绪
            sector: 板块情绪

        Returns:
            市场热度级别
        """
        # 计算综合热度
        individual_heat = individual.get('attention_level', 50)
        sector_heat = sector.get('fund_flow_sentiment', 50)

        combined_heat = (individual_heat + sector_heat) / 2

        if combined_heat >= 80:
            return '极度火热'
        elif combined_heat >= 60:
            return '热度较高'
        elif combined_heat >= 40:
            return '热度适中'
        elif combined_heat >= 20:
            return '热度较低'
        else:
            return '极度冷清'

    def _generate_sentiment_recommendation(self, sentiment_score: int, sentiment_trend: Dict) -> str:
        """
        生成基于情绪的投资建议

        Args:
            sentiment_score: 情绪评分
            sentiment_trend: 情绪趋势

        Returns:
            投资建议
        """
        trend_direction = sentiment_trend.get('trend_direction', '平稳')

        # 结合评分和趋势给出建议
        if sentiment_score >= 70:
            if trend_direction == '上升':
                return '强烈买入'
            elif trend_direction == '平稳':
                return '买入'
            else:
                return '谨慎持有'
        elif sentiment_score >= 50:
            if trend_direction == '上升':
                return '适度买入'
            else:
                return '持有观望'
        elif sentiment_score >= 30:
            if trend_direction == '下降':
                return '谨慎减仓'
            else:
                return '减持观望'
        else:
            if trend_direction == '下降':
                return '强烈卖出'
            else:
                return '减持'

    def _calculate_sentiment_confidence(self, individual: Dict, market: Dict) -> str:
        """
        计算情绪分析可信度

        Args:
            individual: 个股情绪
            market: 市场情绪

        Returns:
            可信度级别
        """
        # 评估数据质量
        data_factors = []

        # 个股数据质量
        if individual.get('reports_count', 0) > 10:
            data_factors.append(True)
        else:
            data_factors.append(False)

        # 市场数据质量
        if market.get('report_count', 0) > 5:
            data_factors.append(True)
        else:
            data_factors.append(False)

        # 计算可信度
        confidence_ratio = sum(data_factors) / len(data_factors) if data_factors else 0

        if confidence_ratio >= 0.8:
            return '高'
        elif confidence_ratio >= 0.5:
            return '中等'
        else:
            return '低'

    def _calculate_sentiment_volatility(self, trend_data: List[Dict]) -> float:
        """
        计算情绪波动性

        Args:
            trend_data: 情绪趋势数据

        Returns:
            波动性指标
        """
        if len(trend_data) < 2:
            return 0.0

        scores = [d['sentiment_score'] for d in trend_data]
        mean_score = sum(scores) / len(scores)

        # 计算标准差
        variance = sum((score - mean_score) ** 2 for score in scores) / len(scores)
        volatility = (variance ** 0.5) / mean_score if mean_score > 0 else 0

        return round(volatility * 100, 2)  # 转换为百分比