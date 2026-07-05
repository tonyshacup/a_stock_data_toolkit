"""
技术分析模块 - IMPLEMENTATION_PLAN.md
实现技术指标计算和交易信号分析
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import logging

from core.config import config
from collectors.market import MarketCollector

logger = logging.getLogger(__name__)

class TechnicalAnalyzer:
    """技术分析器"""

    def __init__(self):
        self.market_collector = MarketCollector()

    def calculate_technical_indicators(self, code: str, days: int = 60) -> Dict[str, Any]:
        """
        计算技术指标

        Args:
            code: 股票代码
            days: 计算天数

        Returns:
            包含所有技术指标的字典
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

            # 计算技术指标
            indicators = {}

            # 移动平均线
            indicators.update(self._calculate_moving_averages(stock_data))

            # MACD
            indicators.update(self._calculate_macd(stock_data))

            # RSI
            indicators.update(self._calculate_rsi(stock_data))

            # KDJ
            indicators.update(self._calculate_kdj(stock_data))

            # 布林带
            indicators.update(self._calculate_bollinger_bands(stock_data))

            # 成交量指标
            indicators.update(self._calculate_volume_indicators(stock_data))

            # 支撑阻力位
            indicators.update(self._calculate_support_resistance(stock_data))

            return {
                'code': code,
                'timestamp': datetime.now().isoformat(),
                'indicators': indicators,
                'signal': self._generate_trading_signal(indicators)
            }

        except Exception as e:
            logger.error(f"技术指标计算失败: {e}")
            return {'error': str(e)}

    def _calculate_moving_averages(self, data: pd.DataFrame) -> Dict[str, float]:
        """计算移动平均线"""
        ma_data = data.copy()
        ma_data['ma5'] = ma_data['close'].rolling(window=5).mean()
        ma_data['ma10'] = ma_data['close'].rolling(window=10).mean()
        ma_data['ma20'] = ma_data['close'].rolling(window=20).mean()
        ma_data['ma30'] = ma_data['close'].rolling(window=30).mean()
        ma_data['ma60'] = ma_data['close'].rolling(window=60).mean()

        latest = ma_data.iloc[-1]

        return {
            'ma5': latest['ma5'],
            'ma10': latest['ma10'],
            'ma20': latest['ma20'],
            'ma30': latest['ma30'],
            'ma60': latest['ma60'],
            'ma5_trend': '上涨' if latest['ma5'] > latest['ma5'].shift(1) else '下跌',
            'ma10_trend': '上涨' if latest['ma10'] > latest['ma10'].shift(1) else '下跌',
            'golden_cross': latest['ma5'] > latest['ma10'],
            'death_cross': latest['ma5'] < latest['ma10']
        }

    def _calculate_macd(self, data: pd.DataFrame) -> Dict[str, Any]:
        """计算MACD指标"""
        exp1 = data['close'].ewm(span=12, adjust=False).mean()
        exp2 = data['close'].ewm(span=26, adjust=False).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9, adjust=False).mean()
        histogram = macd - signal

        latest = pd.Series({
            'macd': macd.iloc[-1],
            'signal': signal.iloc[-1],
            'histogram': histogram.iloc[-1]
        })

        # MACD信号
        macd_signal = '中性'
        if latest['macd'] > latest['signal'] and latest['histogram'] > 0:
            macd_signal = '买入'
        elif latest['macd'] < latest['signal'] and latest['histogram'] < 0:
            macd_signal = '卖出'

        return {
            'macd': float(latest['macd']),
            'macd_signal': float(latest['signal']),
            'macd_histogram': float(latest['histogram']),
            'macd_signal_type': macd_signal
        }

    def _calculate_rsi(self, data: pd.DataFrame, periods: List[int] = [6, 12, 24]) -> Dict[str, float]:
        """计算RSI指标"""
        rsi_values = {}

        for period in periods:
            delta = data['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            rsi_values[f'rsi_{period}'] = rsi.iloc[-1]

        # RSI信号
        rsi_6 = rsi_values.get('rsi_6', 50)
        rsi_signal = '中性'
        if rsi_6 < 30:
            rsi_signal = '超卖'
        elif rsi_6 > 70:
            rsi_signal = '超买'

        rsi_values['rsi_signal'] = rsi_signal

        return rsi_values

    def _calculate_kdj(self, data: pd.DataFrame) -> Dict[str, float]:
        """计算KDJ指标"""
        low_9 = data['low'].rolling(window=9).min()
        high_9 = data['high'].rolling(window=9).max()

        rsv = (data['close'] - low_9) / (high_9 - low_9) * 100
        k = rsv.ewm(com=2).mean()
        d = k.ewm(com=2).mean()
        j = 3 * k - 2 * d

        latest = pd.Series({
            'k': k.iloc[-1],
            'd': d.iloc[-1],
            'j': j.iloc[-1]
        })

        # KDJ信号
        kd_signal = '中性'
        if latest['k'] < 20 and latest['j'] < 20:
            kd_signal = '超卖'
        elif latest['k'] > 80 and latest['j'] > 80:
            kd_signal = '超买'

        return {
            'kd_k': float(latest['k']),
            'kd_d': float(latest['d']),
            'kd_j': float(latest['j']),
            'kd_signal': kd_signal
        }

    def _calculate_bollinger_bands(self, data: pd.DataFrame, window: int = 20) -> Dict[str, float]:
        """计算布林带"""
        middle = data['close'].rolling(window=window).mean()
        std = data['close'].rolling(window=window).std()
        upper = middle + (std * 2)
        lower = middle - (std * 2)

        latest = pd.Series({
            'bb_upper': upper.iloc[-1],
            'bb_middle': middle.iloc[-1],
            'bb_lower': lower.iloc[-1],
            'bb_width': (upper.iloc[-1] - lower.iloc[-1]) / middle.iloc[-1]
        })

        current_price = data['close'].iloc[-1]

        # 布林带信号
        bb_signal = '中性'
        if current_price < latest['bb_lower']:
            bb_signal = '超卖'
        elif current_price > latest['bb_upper']:
            bb_signal = '超买'

        return {
            'bb_upper': float(latest['bb_upper']),
            'bb_middle': float(latest['bb_middle']),
            'bb_lower': float(latest['bb_lower']),
            'bb_width': float(latest['bb_width']),
            'bb_signal': bb_signal
        }

    def _calculate_volume_indicators(self, data: pd.DataFrame) -> Dict[str, float]:
        """计算成交量指标"""
        volume_ma5 = data['volume'].rolling(window=5).mean()
        volume_ma10 = data['volume'].rolling(window=10).mean()

        latest = pd.Series({
            'volume': data['volume'].iloc[-1],
            'volume_ma5': volume_ma5.iloc[-1],
            'volume_ma10': volume_ma10.iloc[-1],
            'volume_ratio': data['volume'].iloc[-1] / volume_ma5.iloc[-1] if volume_ma5.iloc[-1] != 0 else 1,
            'volume_trend': '放量' if data['volume'].iloc[-1] > volume_ma5.iloc[-1] else '缩量'
        })

        return {
            'volume': int(latest['volume']),
            'volume_ma5': int(latest['volume_ma5']),
            'volume_ma10': int(latest['volume_ma10']),
            'volume_ratio': float(latest['volume_ratio']),
            'volume_trend': latest['volume_trend']
        }

    def _calculate_support_resistance(self, data: pd.DataFrame, window: int = 20) -> Dict[str, float]:
        """计算支撑阻力位"""
        # 使用高低点作为支撑阻力位
        highs = data['high'].rolling(window=window).max()
        lows = data['low'].rolling(window=window).min()

        # 寻找局部极值点作为关键位
        resistance_levels = []
        support_levels = []

        # 简单的关键位识别
        for i in range(window, len(data)):
            # 检查是否是局部高点
            if (data['high'].iloc[i] == highs.iloc[i] and
                data['high'].iloc[i] > data['high'].iloc[i-1] and
                data['high'].iloc[i] > data['high'].iloc[i+1]):
                resistance_levels.append(data['high'].iloc[i])

            # 检查是否是局部低点
            if (data['low'].iloc[i] == lows.iloc[i] and
                data['low'].iloc[i] < data['low'].iloc[i-1] and
                data['low'].iloc[i] < data['low'].iloc[i+1]):
                support_levels.append(data['low'].iloc[i])

        # 取最近的几个关键位
        recent_resistance = sorted(resistance_levels, reverse=True)[:3]
        recent_support = sorted(support_levels)[:3]

        current_price = data['close'].iloc[-1]

        # 阻力位排序
        resistance_sorted = sorted(recent_resistance + [current_price], reverse=True)
        resistance1 = resistance_sorted[1] if len(resistance_sorted) > 1 else current_price * 1.05
        resistance2 = resistance_sorted[2] if len(resistance_sorted) > 2 else current_price * 1.1

        # 支撑位排序
        support_sorted = sorted(recent_support + [current_price])
        support1 = support_sorted[1] if len(support_sorted) > 1 else current_price * 0.95
        support2 = support_sorted[2] if len(support_sorted) > 2 else current_price * 0.9

        return {
            'resistance_1': float(resistance1),
            'resistance_2': float(resistance2),
            'support_1': float(support1),
            'support_2': float(support2)
        }

    def _generate_trading_signal(self, indicators: Dict) -> Dict[str, Any]:
        """生成交易信号"""
        signal = {
            'overall': '中性',
            'strength': 0,
            'signals': []
        }

        # 移动平均线信号
        if 'ma5' in indicators and 'ma10' in indicators:
            if indicators['ma5'] > indicators['ma10']:
                signal['signals'].append({
                    'indicator': 'MA',
                    'signal': '买入',
                    'strength': 1
                })
                signal['strength'] += 1
            elif indicators['ma5'] < indicators['ma10']:
                signal['signals'].append({
                    'indicator': 'MA',
                    'signal': '卖出',
                    'strength': -1
                })
                signal['strength'] -= 1

        # MACD信号
        if 'macd_signal_type' in indicators:
            macd_signal = indicators['macd_signal_type']
            if macd_signal == '买入':
                signal['signals'].append({
                    'indicator': 'MACD',
                    'signal': '买入',
                    'strength': 2
                })
                signal['strength'] += 2
            elif macd_signal == '卖出':
                signal['signals'].append({
                    'indicator': 'MACD',
                    'signal': '卖出',
                    'strength': -2
                })
                signal['strength'] -= 2

        # RSI信号
        if 'rsi_signal' in indicators:
            rsi_signal = indicators['rsi_signal']
            if rsi_signal == '超卖':
                signal['signals'].append({
                    'indicator': 'RSI',
                    'signal': '买入',
                    'strength': 1
                })
                signal['strength'] += 1
            elif rsi_signal == '超买':
                signal['signals'].append({
                    'indicator': 'RSI',
                    'signal': '卖出',
                    'strength': -1
                })
                signal['strength'] -= 1

        # 综合判断
        if signal['strength'] >= 3:
            signal['overall'] = '强烈买入'
        elif signal['strength'] >= 1:
            signal['overall'] = '买入'
        elif signal['strength'] <= -3:
            signal['overall'] = '强烈卖出'
        elif signal['strength'] <= -1:
            signal['overall'] = '卖出'

        return signal

    def analyze_price_pattern(self, code: str) -> Dict[str, Any]:
        """分析价格形态"""
        try:
            # 获取日线数据
            end_date = datetime.now()
            start_date = end_date - timedelta(days=100)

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

            # 计算价格形态
            patterns = {}

            # 趋势分析
            patterns.update(self._analyze_trend(stock_data))

            # 形态识别
            patterns.update(self._identify_patterns(stock_data))

            # 波动性分析
            patterns.update(self._analyze_volatility(stock_data))

            return {
                'code': code,
                'timestamp': datetime.now().isoformat(),
                'patterns': patterns
            }

        except Exception as e:
            logger.error(f"价格形态分析失败: {e}")
            return {'error': str(e)}

    def _analyze_trend(self, data: pd.DataFrame) -> Dict[str, str]:
        """分析趋势"""
        # 计算简单移动平均
        sma20 = data['close'].rolling(window=20).mean()
        sma50 = data['close'].rolling(window=50).mean()

        # 趋势判断
        current_price = data['close'].iloc[-1]
        ma20 = sma20.iloc[-1]
        ma50 = sma50.iloc[-1]

        if current_price > ma20 > ma50:
            trend = '上升趋势'
        elif current_price < ma20 < ma50:
            trend = '下降趋势'
        else:
            trend = '横盘整理'

        # 趋势强度
        trend_strength = abs(current_price - ma20) / ma20
        if trend_strength > 0.05:
            trend_strength = '强'
        elif trend_strength > 0.02:
            trend_strength = '中'
        else:
            trend_strength = '弱'

        return {
            'trend': trend,
            'trend_strength': trend_strength
        }

    def _identify_patterns(self, data: pd.DataFrame) -> Dict[str, Any]:
        """识别价格形态"""
        patterns = []

        # 双底形态
        if len(data) >= 30:
            lows = data['low'].tail(30)
            low1 = lows.nsmallest(1).iloc[0]
            low2 = lows.nsmallest(2).iloc[-1]
            high_between = data['high'].iloc[-20:-10].max()

            if abs(low1 - low2) / low1 < 0.02 and data['close'].iloc[-1] > high_between:
                patterns.append({
                    'pattern': '双底',
                    'strength': '强',
                    'signal': '买入'
                })

        # 双顶形态
        if len(data) >= 30:
            highs = data['high'].tail(30)
            high1 = highs.nlargest(1).iloc[0]
            high2 = highs.nlargest(2).iloc[-1]
            low_between = data['low'].iloc[-20:-10].min()

            if abs(high1 - high2) / high1 < 0.02 and data['close'].iloc[-1] < low_between:
                patterns.append({
                    'pattern': '双顶',
                    'strength': '强',
                    'signal': '卖出'
                })

        # 三角形整理
        if len(data) >= 20:
            highs = data['high'].tail(20)
            lows = data['low'].tail(20)

            # 检查高点逐渐降低，低点逐渐上升
            high_trend = highs.diff().iloc[-5:].mean()
            low_trend = lows.diff().iloc[-5:].mean()

            if high_trend < 0 and low_trend > 0:
                patterns.append({
                    'pattern': '三角形整理',
                    'strength': '中',
                    'signal': '观望'
                })

        return {
            'identified_patterns': patterns,
            'pattern_count': len(patterns)
        }

    def _analyze_volatility(self, data: pd.DataFrame) -> Dict[str, float]:
        """分析波动性"""
        # 计算波动率
        returns = data['close'].pct_change()
        volatility = returns.std() * np.sqrt(252)  # 年化波动率

        # ATR (平均真实波幅)
        high_low = data['high'] - data['low']
        high_close = abs(data['high'] - data['close'].shift())
        low_close = abs(data['low'] - data['close'].shift())

        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr = true_range.rolling(window=14).mean().iloc[-1]

        # 波动等级
        volatility_level = '低'
        if volatility > 0.3:
            volatility_level = '高'
        elif volatility > 0.15:
            volatility_level = '中'

        return {
            'volatility': float(volatility),
            'atr': float(atr),
            'volatility_level': volatility_level
        }

    def analyze_stock(self, code: str, days: int = 60) -> Dict[str, Any]:
        """
        股票技术分析（主入口）

        Args:
            code: 股票代码
            days: 分析天数

        Returns:
            技术分析结果
        """
        try:
            # 计算技术指标
            indicators = self.calculate_technical_indicators(code, days)

            # 价格形态分析
            pattern_analysis = self.analyze_price_pattern(code)

            # 趋势分析
            trend_analysis = self._analyze_trend(indicators['data'])

            # 交易信号
            trading_signal = self._generate_trading_signal(indicators)

            # 技术评分（0-100）
            technical_score = self._calculate_technical_score(indicators, trend_analysis, trading_signal)

            # 风险评估
            risk_assessment = self._assess_technical_risk(indicators)

            return {
                "stock_code": code,
                "analysis_time": datetime.now().isoformat(),
                "indicators": indicators,
                "pattern_analysis": pattern_analysis,
                "trend_analysis": trend_analysis,
                "trading_signal": trading_signal,
                "technical_score": technical_score,
                "risk_assessment": risk_assessment,
                "recommendation": trading_signal.get('recommendation', '观望')
            }

        except Exception as e:
            logger.error(f"分析股票 {code} 技术指标失败: {e}")
            return {
                "stock_code": code,
                "error": str(e),
                "analysis_time": datetime.now().isoformat()
            }

    def _calculate_technical_score(self, indicators: Dict, trend_analysis: Dict, trading_signal: Dict) -> int:
        """
        计算技术评分（0-100）

        Args:
            indicators: 技术指标
            trend_analysis: 趋势分析
            trading_signal: 交易信号

        Returns:
            技术评分
        """
        score = 0

        # MA趋势评分（25分）
        if trend_analysis.get('ma_trend') == '上涨':
            score += 25
        elif trend_analysis.get('ma_trend') == '震荡':
            score += 10

        # RSI评分（25分）
        rsi = indicators.get('rsi_14', 50)
        if 30 <= rsi <= 70:
            score += 25
        elif 20 <= rsi < 30 or 70 < rsi <= 80:
            score += 10

        # MACD评分（25分）
        macd_signal = trading_signal.get('macd_signal', '')
        if macd_signal == '金叉':
            score += 25
        elif macd_signal == '死叉':
            score -= 10
        else:
            score += 10

        # 成交量评分（25分）
        volume_signal = trading_signal.get('volume_signal', '')
        if volume_signal == '放量':
            score += 25
        elif volume_signal == '缩量':
            score += 5

        return min(max(score, 0), 100)

    def _assess_technical_risk(self, indicators: Dict) -> str:
        """
        评估技术风险

        Args:
            indicators: 技术指标

        Returns:
            风险水平
        """
        risk_score = 0

        # RSI过高或过低
        rsi = indicators.get('rsi_14', 50)
        if rsi > 80 or rsi < 20:
            risk_score += 3

        # MACD背离
        macd_hist = indicators.get('macd_hist', 0)
        if abs(macd_hist) > 0.5:
            risk_score += 2

        # 价格突破关键位
        bollinger_width = indicators.get('bollinger_width', 0)
        if bollinger_width > 0.1:  # 布林带过宽
            risk_score += 2

        # 高波动性
        atr = indicators.get('atr', 0)
        if atr > 0.05:  # ATR过高
            risk_score += 2

        # 确定风险等级
        if risk_score >= 8:
            return '高风险'
        elif risk_score >= 5:
            return '中等风险'
        elif risk_score >= 3:
            return '低风险'
        else:
            return '极低风险'

    def analyze_multiple_timeframes(self, code: str) -> Dict[str, Any]:
        """
        多时间周期分析

        Args:
            code: 股票代码

        Returns:
            多时间周期分析结果
        """
        try:
            timeframes = {
                'short': 20,   # 短期
                'medium': 60,  # 中期
                'long': 120    # 长期
            }

            analysis_results = {}

            for tf_name, days in timeframes.items():
                analysis_results[tf_name] = self.analyze_stock(code, days)

            # 综合判断
            overall_trend = self._determine_overall_trend(analysis_results)
            consensus_signal = self._determine_consensus_signal(analysis_results)

            return {
                "stock_code": code,
                "analysis_time": datetime.now().isoformat(),
                "timeframes": analysis_results,
                "overall_trend": overall_trend,
                "consensus_signal": consensus_signal,
                "signal_strength": self._calculate_signal_strength(analysis_results)
            }

        except Exception as e:
            logger.error(f"多时间周期分析失败: {e}")
            return {"error": str(e)}

    def _determine_overall_trend(self, analysis_results: Dict) -> str:
        """
        判断整体趋势

        Args:
            analysis_results: 各时间周期分析结果

        Returns:
            整体趋势
        """
        trend_counts = {'上涨': 0, '下跌': 0, '震荡': 0}

        for tf_name, result in analysis_results.items():
            if 'error' not in result:
                trend = result.get('trend_analysis', {}).get('ma_trend', '震荡')
                trend_counts[trend] += 1

        # 多数时间周期的趋势决定整体趋势
        if trend_counts['上涨'] > trend_counts['下跌'] and trend_counts['上涨'] > trend_counts['震荡']:
            return '上涨'
        elif trend_counts['下跌'] > trend_counts['上涨'] and trend_counts['下跌'] > trend_counts['震荡']:
            return '下跌'
        else:
            return '震荡'

    def _determine_consensus_signal(self, analysis_results: Dict) -> str:
        """
        判断综合信号

        Args:
            analysis_results: 各时间周期分析结果

        Returns:
            综合信号
        """
        buy_signals = 0
        sell_signals = 0
        hold_signals = 0

        for tf_name, result in analysis_results.items():
            if 'error' not in result:
                signal = result.get('recommendation', '观望')
                if signal in ['买入', '强烈买入']:
                    buy_signals += 1
                elif signal in ['卖出', '强烈卖出']:
                    sell_signals += 1
                else:
                    hold_signals += 1

        # 确定综合信号
        if buy_signals > sell_signals and buy_signals > hold_signals:
            return '买入'
        elif sell_signals > buy_signals and sell_signals > hold_signals:
            return '卖出'
        else:
            return '观望'

    def _calculate_signal_strength(self, analysis_results: Dict) -> int:
        """
        计算信号强度（0-100）

        Args:
            analysis_results: 各时间周期分析结果

        Returns:
            信号强度
        """
        strength = 0
        valid_count = 0

        for tf_name, result in analysis_results.items():
            if 'error' not in result:
                score = result.get('technical_score', 50)
                if result.get('recommendation') in ['买入', '强烈买入']:
                    strength += score
                elif result.get('recommendation') in ['卖出', '强烈卖出']:
                    strength += (100 - score)
                else:
                    strength += 50
                valid_count += 1

        return int(strength / valid_count) if valid_count > 0 else 0