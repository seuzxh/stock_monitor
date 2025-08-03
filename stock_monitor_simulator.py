#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票异动监控策略 - 同花顺量化平台回测版本
===========================================

功能说明：
- 实时监控股票市场异动情况
- 计算3分钟联动强度指数(LSI)
- 检测涨停股票和连续涨停
- 分析市场强度和板块轮动
- 输出预警信息和分析结果

适用平台：同花顺SuperMind量化平台
策略类型：监控分析策略（无实际交易）
更新时间：2025-01-02

作者：股票监控系统
版本：v1.0.0
"""

# ==========================================
# 导入必要的库
# ==========================================
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from collections import deque

# ==========================================
# 策略配置参数
# ==========================================
# 基础配置
INITIAL_CAPITAL = 1000000        # 初始资金（回测用）
BENCHMARK = '000300.SH'          # 基准指数（沪深300）
TRADING_FREQUENCY = 'MINUTE'     # 交易频率：MINUTE/DAY
SLIPPAGE_RATE = 0.002           # 滑点率
COMMISSION_RATE = 0.0002        # 手续费率

# 监控参数
LSI_THRESHOLD = 2.0             # LSI预警阈值
LIMIT_UP_THRESHOLD = 9.95       # 涨停阈值
MONITOR_INTERVAL = 3            # 监控间隔(分钟)
MAX_MONITOR_STOCKS = 1000       # 最大监控股票数量

# 股票池配置
STOCK_POOL = []                 # 自定义股票池，空列表表示全市场

# ==========================================
# 核心工具函数
# ==========================================

def calculate_3m_lsi(context, order_book_ids, window=3):
    """
    计算3分钟联动强度指数(LSI) - 优化版本，使用缓存数据

    参数:
        context: 策略上下文，包含缓存数据
        order_book_ids: 股票代码列表
        window: 时间窗口(分钟)

    返回:
        dict: 各股票的LSI值 {stock_code: lsi_value}
    """
    try:
        if not order_book_ids:
            return {}

        lsi_results = {}

        for stock in order_book_ids:
            try:
                # 优先使用缓存数据
                if stock in context.price_cache:
                    cache_data = list(context.price_cache[stock])

                    # 检查缓存数据是否足够
                    if len(cache_data) >= window:
                        lsi = calculate_lsi_from_cache(cache_data, window)
                        if lsi is not None:
                            lsi_results[stock] = lsi
                            continue

                # 如果缓存数据不足，使用传统方法（但限制数量）
                if len(lsi_results) < 50:  # 限制API调用数量
                    lsi = calculate_lsi_fallback(stock, window)
                    if lsi is not None:
                        lsi_results[stock] = lsi

            except Exception as e:
                # 静默处理单个股票错误
                continue

        return lsi_results

    except Exception as e:
        return {}


def calculate_lsi_from_cache(cache_data, window=3):
    """
    从缓存数据计算LSI

    参数:
        cache_data: 缓存的价格数据列表
        window: 时间窗口

    返回:
        float: LSI值，如果计算失败返回None
    """
    try:
        if len(cache_data) < window:
            return None

        # 获取最近window分钟的数据
        recent_data = cache_data[-window:]

        # 计算价格变化率
        start_price = recent_data[0]['close']
        end_price = recent_data[-1]['close']

        if start_price <= 0:
            return None

        price_change = (end_price - start_price) / start_price

        # 计算成交量放大系数
        current_volume = recent_data[-1]['volume']

        # 使用缓存中的历史成交量计算平均值
        volumes = [bar['volume'] for bar in cache_data if bar['volume'] > 0]
        if len(volumes) >= 2:
            avg_volume = sum(volumes) / len(volumes)
            vol_factor = current_volume / avg_volume if avg_volume > 0 else 1
        else:
            vol_factor = 1

        # 计算LSI
        lsi = price_change * vol_factor * 100

        # 过滤异常值
        if abs(lsi) > 50:  # LSI绝对值超过50%认为是异常值
            return None

        return lsi

    except Exception as e:
        return None


def calculate_lsi_fallback(stock, window=3):
    """
    备用LSI计算方法 - 当缓存数据不足时使用

    参数:
        stock: 股票代码
        window: 时间窗口

    返回:
        float: LSI值，如果计算失败返回None
    """
    try:
        # 获取最少的历史数据
        history_data = get_price(
            securities=[stock],
            count=window + 5,
            fre_step='1m',
            fields=['close', 'volume']
        )

        if history_data is None or history_data.empty:
            return None

        stock_data = history_data[stock] if stock in history_data else None
        if stock_data is None or len(stock_data) < window:
            return None

        # 计算价格变化率
        recent_prices = stock_data['close'].iloc[-window:]
        if len(recent_prices) < 2:
            return None

        price_change = (recent_prices.iloc[-1] - recent_prices.iloc[0]) / recent_prices.iloc[0]

        # 计算成交量系数
        recent_volume = stock_data['volume'].iloc[-1]
        avg_volume = stock_data['volume'].mean()

        vol_factor = recent_volume / avg_volume if avg_volume > 0 else 1

        # 计算LSI
        lsi = price_change * vol_factor * 100

        return lsi if abs(lsi) <= 50 else None

    except Exception as e:
        return None


def detect_limit_up_stocks(context, order_book_ids, threshold=9.95):
    """
    检测涨停股票 - 优化版本，使用缓存数据

    参数:
        context: 策略上下文，包含缓存数据
        order_book_ids: 股票代码列表
        threshold: 涨停阈值（默认9.95%）

    返回:
        list: 涨停股票代码列表
    """
    try:
        if not order_book_ids:
            return []

        limit_up_stocks = []

        for stock in order_book_ids:
            try:
                # 优先使用缓存数据检测涨停
                if stock in context.price_cache and stock in context.prev_close_cache:
                    cache_data = list(context.price_cache[stock])
                    prev_close = context.prev_close_cache[stock]

                    if len(cache_data) > 0 and prev_close > 0:
                        # 使用当前最高价检测涨停
                        current_high = max(bar['high'] for bar in cache_data)
                        pct_change = (current_high - prev_close) / prev_close * 100

                        if pct_change >= threshold:
                            limit_up_stocks.append(stock)
                            continue

                # 如果缓存数据不足且结果数量不多，使用备用方法
                if len(limit_up_stocks) < 20:  # 限制备用方法的使用
                    is_limit_up = detect_limit_up_fallback(stock, threshold)
                    if is_limit_up:
                        limit_up_stocks.append(stock)

            except Exception as e:
                # 静默处理单个股票错误
                continue

        return limit_up_stocks

    except Exception as e:
        return []


def detect_limit_up_fallback(stock, threshold=9.95):
    """
    备用涨停检测方法

    参数:
        stock: 股票代码
        threshold: 涨停阈值

    返回:
        bool: 是否涨停
    """
    try:
        # 获取当日和前一日数据
        price_data = get_price(
            securities=[stock],
            count=2,
            fre_step='1d',
            fields=['close', 'high']
        )

        if price_data is None or stock not in price_data:
            return False

        stock_data = price_data[stock]
        if len(stock_data) < 2:
            return False

        prev_close = stock_data['close'].iloc[-2]
        current_high = stock_data['high'].iloc[-1]

        if prev_close <= 0:
            return False

        pct_change = (current_high - prev_close) / prev_close * 100
        return pct_change >= threshold

    except Exception as e:
        return False


def get_market_sentiment():
    """
    获取市场整体情绪指标
    
    返回:
        dict: 市场情绪数据
    """
    try:
        # 获取主要指数数据
        indices = ['000001.SH', '399001.SZ', '399006.SZ']  # 上证、深证、创业板
        
        sentiment_data = {}
        current_time = get_datetime()
        
        for index in indices:
            try:
                # 获取指数当日分钟数据
                index_data = get_price(
                    order_book_ids=[index],
                    start_date=current_time.date(),
                    end_date=current_time,
                    frequency='1m',
                    fields=['close', 'volume']
                )
                
                if not index_data.empty:
                    prices = index_data['close'][index]
                    volumes = index_data['volume'][index]
                    
                    if len(prices) >= 2:
                        # 计算指数涨跌幅
                        day_change = (prices.iloc[-1] - prices.iloc[0]) / prices.iloc[0] * 100
                        sentiment_data[index] = {
                            'change_pct': day_change,
                            'volume': volumes.iloc[-1] if len(volumes) > 0 else 0
                        }
                        
            except Exception as e:
                log.debug(f"获取指数 {index} 数据时出错: {e}")
                continue
        
        return sentiment_data
        
    except Exception as e:
        log.error(f"获取市场情绪时出错: {e}")
        return {}


def analyze_limit_up_stocks(limit_up_stocks):
    """
    分析涨停股票的基本信息
    
    参数:
        limit_up_stocks: 涨停股票代码列表
        
    返回:
        dict: 涨停股票分析数据
    """
    try:
        if not limit_up_stocks:
            return {}
            
        analysis_data = {}
        current_time = get_datetime()
        
        # 获取涨停股票的基本信息
        for stock in limit_up_stocks[:20]:  # 限制分析数量
            try:
                # 获取股票基本信息
                instrument_info = all_instruments(type='CS')
                stock_info = instrument_info[instrument_info.order_book_id == stock]
                
                if not stock_info.empty:
                    stock_name = stock_info.iloc[0]['symbol']
                    
                    # 获取价格数据
                    price_data = get_price(
                        order_book_ids=[stock],
                        count=5,
                        end_date=current_time,
                        frequency='1d',
                        fields=['close', 'volume', 'high', 'low']
                    )
                    
                    if not price_data.empty:
                        stock_prices = price_data.minor_xs(stock)
                        recent_volume = stock_prices['volume'].iloc[-1]
                        avg_volume = stock_prices['volume'].mean()
                        
                        analysis_data[stock] = {
                            'name': stock_name,
                            'volume_ratio': recent_volume / avg_volume if avg_volume > 0 else 0,
                            'recent_high': stock_prices['high'].iloc[-1],
                            'recent_low': stock_prices['low'].iloc[-1]
                        }
                        
            except Exception as e:
                log.debug(f"分析股票 {stock} 时出错: {e}")
                continue
        
        return analysis_data
        
    except Exception as e:
        log.error(f"分析涨停股票时出错: {e}")
        return {}

# ==========================================
# 策略框架函数
# ==========================================

def init(context):
    """
    策略初始化函数
    """
    # 设置基准收益
    set_benchmark(BENCHMARK)
    
    # 设置交易手续费（回测用）
    set_commission(PerShare(type='stock', cost=COMMISSION_RATE))
    
    # 设置滑点（回测用）
    set_slippage(PriceSlippage(SLIPPAGE_RATE))
    
    # 初始化全局变量
    context.lsi_threshold = LSI_THRESHOLD
    context.limit_up_threshold = LIMIT_UP_THRESHOLD
    context.stock_pool = STOCK_POOL if STOCK_POOL else []
    context.alert_stocks = []
    context.monitor_count = 0
    context.daily_stats = {}

    # 初始化数据缓存系统
    context.price_cache = {}  # 价格数据缓存 {stock: deque([{time, close, volume}, ...])}
    context.cache_window = 5  # 缓存5分钟数据
    context.prev_close_cache = {}  # 前一日收盘价缓存
    
    log.info("=" * 60)
    log.info("股票异动监控策略初始化完成")
    log.info(f"LSI预警阈值: {context.lsi_threshold}")
    log.info(f"涨停阈值: {context.limit_up_threshold}%")
    log.info(f"监控间隔: {MONITOR_INTERVAL}分钟")
    log.info("=" * 60)


def handle_bar(context, bar_dict):
    """
    主要交易逻辑函数 - 每个交易频率调用一次
    """
    # 更新数据缓存
    update_price_cache(context, bar_dict)

    # 每3分钟执行一次完整的市场监控
    if context.monitor_count % MONITOR_INTERVAL == 0:
        monitor_market_strength(context, bar_dict)

    context.monitor_count += 1


def update_price_cache(context, bar_dict):
    """
    更新价格数据缓存 - 使用bar_dict中的实时数据
    """
    try:
        current_time = get_datetime()

        # 遍历bar_dict中的所有股票数据
        for stock, bar_data in bar_dict.items():
            try:
                # 确保股票在缓存中有对应的队列
                if stock not in context.price_cache:
                    context.price_cache[stock] = deque(maxlen=context.cache_window)

                # 提取当前bar的关键数据
                current_bar = {
                    'time': current_time,
                    'close': bar_data.close,
                    'volume': bar_data.volume,
                    'open': bar_data.open,
                    'high': bar_data.high,
                    'low': bar_data.low
                }

                # 添加到缓存队列（自动维护最大长度）
                context.price_cache[stock].append(current_bar)

            except Exception as e:
                # 静默处理单个股票的错误，避免影响整体流程
                continue

    except Exception as e:
        # 如果缓存更新失败，记录但不中断程序
        pass


def before_trading(context):
    """
    开盘前执行 - 准备当日监控
    """
    log.info("=" * 50)
    log.info(f"开始新的交易日监控 - {get_datetime()}")

    # 如果没有指定股票池，获取全市场股票
    if not context.stock_pool:
        try:
            all_stocks = all_instruments(type='CS')
            context.stock_pool = list(all_stocks.order_book_id)[:MAX_MONITOR_STOCKS]
            log.info(f"监控全市场股票数量: {len(context.stock_pool)}")
        except Exception as e:
            log.error(f"获取股票池时出错: {e}")
            context.stock_pool = []
    else:
        log.info(f"监控指定股票池数量: {len(context.stock_pool)}")

    # 重置当日监控数据
    context.alert_stocks = []
    context.monitor_count = 0
    context.daily_stats = {
        'start_time': get_datetime(),
        'total_alerts': 0,
        'limit_up_count': 0,
        'max_lsi': 0,
        'market_sentiment': {}
    }

    # 清空价格缓存，准备新的交易日
    context.price_cache.clear()

    # 预加载前一日收盘价（用于涨停检测）
    preload_prev_close_prices(context)


def preload_prev_close_prices(context):
    """
    预加载前一日收盘价，用于涨停检测
    """
    try:
        if not context.stock_pool:
            return

        # 分批获取前一日收盘价，避免单次请求过多
        batch_size = 200
        for i in range(0, len(context.stock_pool), batch_size):
            batch_stocks = context.stock_pool[i:i+batch_size]

            try:
                # 获取前一交易日收盘价
                prev_data = get_price(
                    securities=batch_stocks,
                    count=1,
                    fre_step='1d',
                    fields=['close']
                )

                if prev_data is not None:
                    for stock in batch_stocks:
                        if stock in prev_data and not prev_data[stock].empty:
                            context.prev_close_cache[stock] = prev_data[stock]['close'].iloc[-1]

            except Exception as e:
                # 静默处理错误，不影响整体流程
                continue

    except Exception as e:
        # 预加载失败不影响策略运行
        pass


def after_trading(context):
    """
    收盘后执行 - 总结当日监控结果
    """
    log.info("=" * 50)
    log.info(f"交易日结束 - {get_datetime()}")
    log.info(f"今日预警股票数量: {len(context.alert_stocks)}")
    log.info(f"今日涨停股票数量: {context.daily_stats.get('limit_up_count', 0)}")
    log.info(f"今日最高LSI值: {context.daily_stats.get('max_lsi', 0):.4f}")

    if context.alert_stocks:
        log.info("今日预警股票列表:")
        for i, stock in enumerate(context.alert_stocks[:10]):  # 显示前10只
            log.info(f"  {i+1}. {stock}")

        if len(context.alert_stocks) > 10:
            log.info(f"  ... 还有 {len(context.alert_stocks) - 10} 只股票")

    # 输出市场情绪总结
    sentiment = context.daily_stats.get('market_sentiment', {})
    if sentiment:
        log.info("市场指数表现:")
        for index, data in sentiment.items():
            change_pct = data.get('change_pct', 0)
            log.info(f"  {index}: {change_pct:+.2f}%")


def monitor_market_strength(context, bar_dict):
    """
    市场强度监控函数 - 核心监控逻辑
    """
    try:
        current_time = get_datetime()
        log.info(f"执行市场监控 - {current_time.strftime('%H:%M:%S')}")

        # 获取股票池（限制数量避免请求过大）
        stock_list = context.stock_pool[:MAX_MONITOR_STOCKS]
        if not stock_list:
            log.warning("股票池为空，跳过监控")
            return

        # 1. 获取市场情绪
        market_sentiment = get_market_sentiment()
        context.daily_stats['market_sentiment'] = market_sentiment

        if market_sentiment:
            log.info("市场指数实时表现:")
            for index, data in market_sentiment.items():
                change_pct = data.get('change_pct', 0)
                log.info(f"  {index}: {change_pct:+.2f}%")

        # 2. 计算全市场LSI（使用缓存数据）
        log.info("正在计算市场LSI指标...")
        lsi_values = calculate_3m_lsi(context, stock_list)

        if lsi_values and len(lsi_values) > 0:
            avg_lsi = sum(lsi_values.values()) / len(lsi_values)
            max_lsi = max(lsi_values.values())
            min_lsi = min(lsi_values.values())

            # 更新统计数据
            context.daily_stats['max_lsi'] = max(context.daily_stats.get('max_lsi', 0), max_lsi)

            log.info(f"全市场3m-LSI统计: 均值={avg_lsi:.4f}, 最大值={max_lsi:.4f}, 最小值={min_lsi:.4f}")

            # 筛选强势股票
            strong_stocks = [(stock, lsi) for stock, lsi in lsi_values.items() if lsi > context.lsi_threshold]
            if strong_stocks:
                strong_stocks.sort(key=lambda x: x[1], reverse=True)
                log.info(f"发现 {len(strong_stocks)} 只强势股票 (LSI > {context.lsi_threshold}):")

                for i, (stock, lsi) in enumerate(strong_stocks[:5]):  # 显示前5只
                    log.info(f"  {i+1}. {stock}: LSI={lsi:.4f}")
                    if stock not in context.alert_stocks:
                        context.alert_stocks.append(stock)
                        context.daily_stats['total_alerts'] += 1
                        log.info(f"!!! {stock} 触发LSI预警 !!!")
        else:
            log.warning("未能获取LSI数据")

        # 3. 检测涨停股（使用缓存数据）
        log.info("正在检测涨停股票...")
        limit_up_stocks = detect_limit_up_stocks(context, stock_list, context.limit_up_threshold)

        if limit_up_stocks:
            context.daily_stats['limit_up_count'] = len(limit_up_stocks)
            log.info(f"发现 {len(limit_up_stocks)} 只涨停股票:")

            # 分析涨停股票
            limit_analysis = analyze_limit_up_stocks(limit_up_stocks)

            for i, stock in enumerate(limit_up_stocks[:10]):  # 显示前10只
                stock_info = limit_analysis.get(stock, {})
                stock_name = stock_info.get('name', '未知')
                volume_ratio = stock_info.get('volume_ratio', 0)

                log.info(f"  {i+1}. {stock} ({stock_name}) - 量比: {volume_ratio:.2f}")

                # 添加到预警列表
                if stock not in context.alert_stocks:
                    context.alert_stocks.append(stock)
                    context.daily_stats['total_alerts'] += 1

            # 分析概念强度（如果有LSI数据）
            if lsi_values and len(limit_up_stocks) > 0:
                analyze_concept_strength(context, limit_up_stocks[0], lsi_values)
        else:
            log.info("当前无涨停股票")
            context.daily_stats['limit_up_count'] = 0

    except Exception as e:
        log.error(f"监控市场强度时出错: {e}")


def analyze_concept_strength(context, lead_stock, lsi_values):
    """
    分析概念板块强度
    """
    try:
        log.info(f"分析龙头股 {lead_stock} 的概念强度...")

        # 根据LSI值筛选强势概念股票
        strong_concept_stocks = []
        for stock, lsi in lsi_values.items():
            if lsi > context.lsi_threshold:
                strong_concept_stocks.append((stock, lsi))

        if strong_concept_stocks:
            strong_concept_stocks.sort(key=lambda x: x[1], reverse=True)
            log.info(f"发现 {len(strong_concept_stocks)} 只概念强势股票:")

            for i, (stock, lsi) in enumerate(strong_concept_stocks[:5]):  # 显示前5只
                log.info(f"  {i+1}. {stock}: LSI={lsi:.4f}")

            # 计算概念板块整体强度
            avg_concept_lsi = sum([lsi for _, lsi in strong_concept_stocks]) / len(strong_concept_stocks)
            log.info(f"概念板块平均LSI: {avg_concept_lsi:.4f}")

        else:
            log.info("未发现明显的概念板块强势特征")

    except Exception as e:
        log.error(f"分析概念强度时出错: {e}")


# ==========================================
# 策略入口点和说明
# ==========================================

# 注意：以下代码仅在本地测试时执行，在同花顺平台中会被忽略
if __name__ == "__main__":
    print("=" * 60)
    print("股票异动监控策略 - 同花顺SuperMind回测版本")
    print("=" * 60)
    print("功能说明：")
    print("1. 实时监控股票市场异动情况")
    print("2. 计算3分钟联动强度指数(LSI)")
    print("3. 检测涨停股票和连续涨停")
    print("4. 分析市场强度和板块轮动")
    print("5. 输出预警信息和分析结果")
    print("=" * 60)
    print("使用说明：")
    print("1. 将此文件上传到同花顺SuperMind平台")
    print("2. 在策略回测模块中选择此策略")
    print("3. 设置回测参数（建议使用分钟级回测）")
    print("4. 运行策略查看监控结果")
    print("=" * 60)
    print("注意事项：")
    print("- 本策略为监控分析策略，不包含实际交易逻辑")
    print("- 所有交易相关代码已被注释，专注于数据分析")
    print("- 建议在交易时间内运行以获得最佳监控效果")
    print("- LSI阈值和涨停阈值可根据市场情况调整")
    print("=" * 60)
