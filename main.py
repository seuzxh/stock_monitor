# main.py - 同花顺SuperMind策略框架
from mindgo_api import *
from config import *
from indicators.market_strength import calculate_3m_lsi_mindgo
from indicators.limit_up_detector import detect_limit_up_mindgo

def init(context):
    """
    策略初始化函数
    """
    # 设置基准收益
    set_benchmark(BENCHMARK)
    
    # 设置交易手续费
    set_commission(PerShare(type='stock', cost=COMMISSION_RATE))
    
    # 设置滑点
    set_slippage(PriceSlippage(SLIPPAGE_RATE))
    
    # 初始化全局变量
    context.lsi_threshold = LSI_THRESHOLD
    context.limit_up_threshold = LIMIT_UP_THRESHOLD
    context.stock_pool = STOCK_POOL if STOCK_POOL else []
    context.alert_stocks = []
    context.monitor_count = 0
    
    # 设置定时执行函数 - 每3分钟执行一次监控
    run_daily(func=monitor_market_strength, time_rule='every_bar')
    
    log.info("异动盯盘策略初始化完成")
    log.info(f"LSI预警阈值: {context.lsi_threshold}")
    log.info(f"涨停阈值: {context.limit_up_threshold}%")

def handle_bar(context, bar_dict):
    """
    主要交易逻辑函数 - 每个交易频率调用一次
    """
    # 每3分钟执行一次完整的市场监控
    if context.monitor_count % MONITOR_INTERVAL == 0:
        monitor_market_strength(context, bar_dict)
    
    context.monitor_count += 1

def before_trading(context):
    """
    开盘前执行 - 准备当日监控
    """
    log.info("=" * 50)
    log.info(f"开始新的交易日监控 - {get_datetime()}")
    
    # 如果没有指定股票池，获取全市场股票
    if not context.stock_pool:
        context.stock_pool = list(all_instruments(type='CS').order_book_id)
        log.info(f"监控全市场股票数量: {len(context.stock_pool)}")
    else:
        log.info(f"监控指定股票池数量: {len(context.stock_pool)}")
    
    # 重置当日监控数据
    context.alert_stocks = []
    context.monitor_count = 0

def after_trading(context):
    """
    收盘后执行 - 总结当日监控结果
    """
    log.info("=" * 50)
    log.info(f"交易日结束 - {get_datetime()}")
    log.info(f"今日预警股票数量: {len(context.alert_stocks)}")
    
    if context.alert_stocks:
        log.info("今日预警股票列表:")
        for stock in context.alert_stocks:
            log.info(f"  {stock}")

def monitor_market_strength(context, bar_dict):
    """
    市场强度监控函数
    """
    try:
        current_time = get_datetime()
        log.info(f"执行市场监控 - {current_time}")
        
        # 获取股票池
        stock_list = context.stock_pool[:1000]  # 限制数量避免请求过大
        
        # 计算全市场LSI
        lsi_values = calculate_3m_lsi_mindgo(stock_list)
        if lsi_values and len(lsi_values) > 0:
            avg_lsi = sum(lsi_values.values()) / len(lsi_values)
            log.info(f"全市场3m-LSI均值: {avg_lsi:.4f}")
        
        # 检测涨停股
        limit_up_stocks = detect_limit_up_mindgo(stock_list, context.limit_up_threshold)
        
        if limit_up_stocks:
            log.info(f"当前涨停股数量: {len(limit_up_stocks)}")
            log.info(f"涨停股: {limit_up_stocks[:10]}")  # 显示前10只
            
            # 分析涨停龙头股
            if len(limit_up_stocks) > 0:
                analyze_concept_strength(context, limit_up_stocks[0], lsi_values)
        else:
            log.info("当前无涨停股")
            
    except Exception as e:
        log.error(f"监控市场强度时出错: {e}")

def analyze_concept_strength(context, lead_stock, lsi_values):
    """
    分析概念板块强度
    """
    try:
        # 获取龙头股所属概念（这里需要根据实际可用的API调整）
        # 注意：同花顺API可能没有直接的概念查询接口，需要使用其他方式
        log.info(f"分析龙头股 {lead_stock} 的概念强度")
        
        # 根据LSI值筛选强势概念
        strong_stocks = []
        for stock, lsi in lsi_values.items():
            if lsi > context.lsi_threshold:
                strong_stocks.append((stock, lsi))
                
        if strong_stocks:
            strong_stocks.sort(key=lambda x: x[1], reverse=True)
            log.info("强势股票（LSI > 阈值）:")
            for stock, lsi in strong_stocks[:10]:
                log.info(f"  {stock}: LSI={lsi:.4f}")
                if stock not in context.alert_stocks:
                    context.alert_stocks.append(stock)
                    log.info(f"!!! {stock} 触发LSI预警 !!!")
                    
    except Exception as e:
        log.error(f"分析概念强度时出错: {e}")

# 策略入口点
if __name__ == "__main__":
    # 在本地测试时的入口
    print("同花顺SuperMind异动盯盘策略")
    print("请在SuperMind平台中运行此策略")