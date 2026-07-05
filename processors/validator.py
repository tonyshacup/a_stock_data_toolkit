"""
数据验证器 - IMPLEMENTATION_PLAN.md
验证数据质量和完整性，确保采集的数据符合预期格式
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Union
from datetime import datetime
import logging
from pathlib import Path

from core.config import config
from core.rate_limiter import get_request_counter

logger = logging.getLogger(__name__)

class DataValidator:
    """数据验证器"""

    def __init__(self):
        self.request_counter = get_request_counter()

    def validate_market_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        验证市场行情数据

        Args:
            data: 市场行情数据

        Returns:
            Dict: 验证结果
        """
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 检查基本结构
        if data is None or data.empty:
            validation_result['valid'] = False
            validation_result['errors'].append("数据为空")
            return validation_result

        # 必需字段检查
        required_fields = ['code', 'name', 'price', 'change_pct', 'volume', 'amount']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # 数据类型检查
        type_checks = {
            'code': lambda x: x.dtype == 'object' or np.issubdtype(x.dtype, np.integer),
            'price': lambda x: np.issubdtype(x.dtype, np.number),
            'change_pct': lambda x: np.issubdtype(x.dtype, np.number),
            'volume': lambda x: np.issubdtype(x.dtype, np.number),
            'amount': lambda x: np.issubdtype(x.dtype, np.number)
        }

        for field, check_func in type_checks.items():
            if field in data.columns:
                if not check_func(data[field]):
                    validation_result['valid'] = False
                    validation_result['errors'].append(f"字段 {field} 类型错误")

        # 业务规则检查
        # 价格应该大于0
        if 'price' in data.columns:
            invalid_prices = data[data['price'] <= 0]
            if not invalid_prices.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_prices)} 只股票价格<=0"
                )

        # 涨跌幅应该在合理范围内（-100%到+1000%）
        if 'change_pct' in data.columns:
            invalid_changes = data[~data['change_pct'].between(-100, 1000)]
            if not invalid_changes.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_changes)} 只股票涨跌幅异常"
                )

        # 成交量和成交额应该非负
        volume_fields = ['volume', 'amount']
        for field in volume_fields:
            if field in data.columns:
                invalid_values = data[data[field] < 0]
                if not invalid_values.empty:
                    validation_result['warnings'].append(
                        f"发现 {len(invalid_values)} 只股票{field}<0"
                    )

        # 重复数据检查
        if len(data) > len(data.drop_duplicates(subset=['code'])):
            validation_result['warnings'].append("存在重复的股票代码")

        # 统计信息
        validation_result['stats'] = {
            'total_stocks': len(data),
            'unique_stocks': data['code'].nunique(),
            'price_range': {
                'min': float(data['price'].min()) if 'price' in data.columns else None,
                'max': float(data['price'].max()) if 'price' in data.columns else None,
                'avg': float(data['price'].mean()) if 'price' in data.columns else None
            },
            'change_stats': {
                'up_count': int(len(data[data['change_pct'] > 0])) if 'change_pct' in data.columns else 0,
                'down_count': int(len(data[data['change_pct'] < 0])) if 'change_pct' in data.columns else 0,
                'flat_count': int(len(data[data['change_pct'] == 0])) if 'change_pct' in data.columns else 0
            }
        }

        return validation_result

    def validate_sector_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        验证板块资金流数据

        Args:
            data: 板块资金流数据

        Returns:
            Dict: 验证结果
        """
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 基本检查
        if data is None or data.empty:
            validation_result['valid'] = False
            validation_result['errors'].append("数据为空")
            return validation_result

        # 必需字段
        required_fields = ['name', 'change_pct', 'inflow', 'outflow', 'net_inflow']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # 资金流检查
        if 'net_inflow' in data.columns and 'inflow' in data.columns and 'outflow' in data.columns:
            # 净流入应该等于流入-流出
            calculated_net = data['inflow'] - data['outflow']
            mismatch = ~np.isclose(data['net_inflow'], calculated_net, rtol=1e-3)
            if mismatch.any():
                validation_result['warnings'].append(
                    f"发现 {mismatch.sum()} 个板块净流入计算错误"
                )

        # 异常值检查
        if 'inflow' in data.columns:
            invalid_inflow = data[data['inflow'] < 0]
            if not invalid_inflow.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_inflow)} 个板块流入为负"
                )

        if 'outflow' in data.columns:
            invalid_outflow = data[data['outflow'] < 0]
            if not invalid_outflow.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_outflow)} 个板块流出为负"
                )

        # 统计信息
        validation_result['stats'] = {
            'total_sectors': len(data),
            'sectors_with_inflow': int((data['net_inflow'] > 0).sum()) if 'net_inflow' in data.columns else 0,
            'sectors_with_outflow': int((data['net_inflow'] < 0).sum()) if 'net_inflow' in data.columns else 0,
            'total_inflow': float(data['inflow'].sum()) if 'inflow' in data.columns else 0,
            'total_outflow': float(data['outflow'].sum()) if 'outflow' in data.columns else 0,
            'top_inflow': data.nlargest(5, 'inflow')['name'].tolist() if 'inflow' in data.columns else [],
            'top_outflow': data.nlargest(5, 'outflow')['name'].tolist() if 'outflow' in data.columns else []
        }

        return validation_result

    def validate_northbound_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        验证北向资金数据

        Args:
            data: 北向资金数据

        Returns:
            Dict: 验证结果
        """
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 基本检查
        if data is None or data.empty:
            validation_result['valid'] = False
            validation_result['errors'].append("数据为空")
            return validation_result

        # 必需字段
        required_fields = ['code', 'name', 'northbound_shares', 'northbound_amount']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # 北向持股量应该非负
        if 'northbound_shares' in data.columns:
            invalid_shares = data[data['northbound_shares'] < 0]
            if not invalid_shares.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_shares)} 只股票北向持股为负"
                )

        # 北向金额应该非负
        if 'northbound_amount' in data.columns:
            invalid_amount = data[data['northbound_amount'] < 0]
            if not invalid_amount.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_amount)} 只股票北向金额为负"
                )

        # 统计信息
        validation_result['stats'] = {
            'total_stocks': len(data),
            'total_shares': float(data['northbound_shares'].sum()) if 'northbound_shares' in data.columns else 0,
            'total_amount': float(data['northbound_amount'].sum()) if 'northbound_amount' in data.columns else 0,
            'avg_shares': float(data['northbound_shares'].mean()) if 'northbound_shares' in data.columns else 0,
            'top_amount': data.nlargest(5, 'northbound_amount')[['name', 'northbound_amount']].to_dict('records') if 'northbound_amount' in data.columns else []
        }

        return validation_result

    def validate_financials_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        验证财报数据

        Args:
            data: 财报数据

        Returns:
            Dict: 验证结果
        """
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 基本检查
        if data is None or data.empty:
            validation_result['valid'] = False
            validation_result['errors'].append("数据为空")
            return validation_result

        # 必需字段
        required_fields = ['code', 'name', 'report_date', 'eps', 'revenue', 'net_profit']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # EPS应该大于0
        if 'eps' in data.columns:
            invalid_eps = data[data['eps'] <= 0]
            if not invalid_eps.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_eps)} 只股票EPS<=0"
                )

        # 营收和净利润应该非负
        financial_fields = ['revenue', 'net_profit']
        for field in financial_fields:
            if field in data.columns:
                invalid_values = data[data[field] < 0]
                if not invalid_values.empty:
                    validation_result['warnings'].append(
                        f"发现 {len(invalid_values)} 只股票{field}<0"
                    )

        # 报告日期应该有效
        if 'report_date' in data.columns:
            try:
                pd.to_datetime(data['report_date'])
            except:
                validation_result['warnings'].append("报告日期格式无效")

        # 统计信息
        validation_result['stats'] = {
            'total_records': len(data),
            'unique_stocks': data['code'].nunique(),
            'report_date_range': {
                'min': data['report_date'].min() if 'report_date' in data.columns else None,
                'max': data['report_date'].max() if 'report_date' in data.columns else None
            },
            'stats_summary': {
                'avg_eps': float(data['eps'].mean()) if 'eps' in data.columns else 0,
                'total_revenue': float(data['revenue'].sum()) if 'revenue' in data.columns else 0,
                'total_net_profit': float(data['net_profit'].sum()) if 'net_profit' in data.columns else 0
            }
        }

        return validation_result

    def validate_enhanced_data(self, data: pd.DataFrame, data_type: str) -> Dict[str, Any]:
        """
        验证增强数据

        Args:
            data: 增强数据
            data_type: 数据类型（dragon_tiger, zhangting, fund_flow等）

        Returns:
            Dict: 验证结果
        """
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 基本检查
        if data is None or data.empty:
            validation_result['valid'] = False
            validation_result['errors'].append("数据为空")
            return validation_result

        # 根据不同数据类型进行验证
        if data_type == 'dragon_tiger':
            return self._validate_dragon_tiger_data(data)
        elif data_type == 'zhangting':
            return self._validate_zhangting_data(data)
        elif data_type == 'fund_flow':
            return self._validate_fund_flow_data(data)
        else:
            validation_result['warnings'].append(f"未验证的数据类型: {data_type}")

        return validation_result

    def _validate_dragon_tiger_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """验证龙虎榜数据"""
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 必需字段
        required_fields = ['stock_code', 'stock_name', 'buyer_name', 'net_buy_amount']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # 净买入金额应该非负
        if 'net_buy_amount' in data.columns:
            invalid_amounts = data[data['net_buy_amount'] < 0]
            if not invalid_amounts.empty:
                validation_result['warnings'].append(
                    f"发现 {len(invalid_amounts)} 条记录净买入金额为负"
                )

        return validation_result

    def _validate_zhangting_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """验证涨停板数据"""
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 必需字段
        required_fields = ['code', 'name', 'change_pct', 'limit_times']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # 涨幅应该是10%或20%
        if 'change_pct' in data.columns:
            invalid_pct = ~data['change_pct'].isin([10, 20])
            if invalid_pct.any():
                validation_result['warnings'].append(
                    f"发现 {invalid_pct.sum()} 只股票涨停幅度异常"
                )

        return validation_result

    def _validate_fund_flow_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """验证资金流数据"""
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'stats': {}
        }

        # 必需字段
        required_fields = ['code', 'name', 'main_net_inflow_120d', 'retail_net_inflow_120d']
        for field in required_fields:
            if field not in data.columns:
                validation_result['valid'] = False
                validation_result['errors'].append(f"缺少必需字段: {field}")

        # 资金流数据应该合理
        flow_fields = ['main_net_inflow_120d', 'retail_net_inflow_120d']
        for field in flow_fields:
            if field in data.columns:
                invalid_values = data[data[field] < -1e9]  # -10亿以下视为异常
                if not invalid_values.empty:
                    validation_result['warnings'].append(
                        f"发现 {len(invalid_values)} 只股票{field}异常"
                    )

        return validation_result

    def validate_data_range(self, data: pd.DataFrame, field: str,
                          min_value: float, max_value: float) -> List[str]:
        """
        验证数值字段的范围

        Args:
            data: 数据
            field: 字段名
            min_value: 最小值
            max_value: 最大值

        Returns:
            List: 错误信息列表
        """
        errors = []

        if field not in data.columns:
            errors.append(f"字段 {field} 不存在")
            return errors

        # 检查超出范围的值
        out_of_range = data[(data[field] < min_value) | (data[field] > max_value)]
        if not out_of_range.empty:
            errors.append(
                f"字段 {field} 有 {len(out_of_range)} 个值超出范围 [{min_value}, {max_value}]"
            )

        # 检查无穷大
        if np.isinf(data[field]).any():
            errors.append(f"字段 {field} 包含无穷大值")

        # 检查NaN
        if data[field].isna().any():
            errors.append(f"字段 {field} 包含NaN值")

        return errors

    def validate_data_types(self, data: pd.DataFrame, schema: Dict[str, str]) -> Dict[str, Any]:
        """
        验证数据类型

        Args:
            data: 数据
            schema: 类型定义

        Returns:
            Dict: 验证结果
        """
        validation_result = {
            'valid': True,
            'errors': [],
            'mismatches': {}
        }

        for field, expected_type in schema.items():
            if field not in data.columns:
                continue

            actual_type = str(data[field].dtype)

            # 简化的类型匹配
            type_mapping = {
                'int64': ['int', 'int64'],
                'float64': ['float', 'float64', 'double'],
                'object': ['object', 'string'],
                'datetime64[ns]': ['datetime', 'timestamp']
            }

            matched = False
            for expected in type_mapping.get(expected_type, []):
                if expected in actual_type:
                    matched = True
                    break

            if not matched:
                validation_result['valid'] = False
                validation_result['mismatches'][field] = {
                    'expected': expected_type,
                    'actual': actual_type
                }
                validation_result['errors'].append(
                    f"字段 {field} 类型不匹配，期望 {expected_type}，实际 {actual_type}"
                )

        return validation_result

    def get_validation_summary(self, validation_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        获取验证摘要

        Args:
            validation_results: 验证结果列表

        Returns:
            Dict: 摘要信息
        """
        summary = {
            'total_validations': len(validation_results),
            'valid_count': sum(1 for r in validation_results if r['valid']),
            'invalid_count': sum(1 for r in validation_results if not r['valid']),
            'total_errors': sum(len(r.get('errors', [])) for r in validation_results),
            'total_warnings': sum(len(r.get('warnings', [])) for r in validation_results),
            'error_rate': sum(1 for r in validation_results if not r['valid']) / len(validation_results) if validation_results else 0
        }

        return summary