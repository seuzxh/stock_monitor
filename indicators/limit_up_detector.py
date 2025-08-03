# indicators/limit_up_detector.py - 涨停检测模块（同花顺API版本）
from mindgo_api import *

def detect_limit_up_mindgo(order_book_ids, threshold=9.95):
    """
    使用同花顺API检测涨停股票
    
    参数:
        order_book_ids: 股票代码列表
        threshold: 涨停阈值（默认9.95%）
        
    返回:
        list: 涨停股票代码列表
    """
    try:
        if not order_book_ids:
            return []
            
        limit_up_stocks = []
        current_time = get_datetime()
        
        # 分批处理，避免单次请求过多股票
        batch_size = 100
        for i in range(0, len(order_book_ids), batch_size):
            batch_stocks = order_book_ids[i:i+batch_size]
            
            try:
                # 获取当日开盘价和当前价
                today_data = get_price(
                    order_book_ids=batch_stocks,
                    start_date=current_time.date(),
                    end_date=current_time,
                    frequency='1d',
                    fields=['open', 'close', 'high', 'low']
                )
                
                # 获取前一交易日收盘价
                prev_data = get_price(
                    order_book_ids=batch_stocks,
                    count=2,
                    end_date=current_time,
                    frequency='1d',
                    fields=['close']
                )
                
                for stock in batch_stocks:
                    try:
                        if stock not in today_data.minor_axis or stock not in prev_data.minor_axis:
                            continue
                            
                        # 获取前一日收盘价
                        prev_close_data = prev_data['close'][stock]
                        if len(prev_close_data) >= 2:
                            prev_close = prev_close_data.iloc[-2]  # 前一交易日收盘价
                        else:
                            continue
                        
                        # 获取当前价格（使用当日最高价作为当前价的近似）
                        today_stock_data = today_data.minor_xs(stock)
                        if today_stock_data.empty:
                            continue
                            
                        current_price = today_stock_data['high'].iloc[-1]
                        
                        # 计算涨跌幅
                        if prev_close > 0:
                            pct_change = (current_price - prev_close) / prev_close * 100
                            
                            # 判断是否涨停
                            if pct_change >= threshold:
                                limit_up_stocks.append(stock)
                                
                    except Exception as e:
                        log.debug(f"检测股票 {stock} 涨停时出错: {e}")
                        continue
                        
            except Exception as e:
                log.debug(f"处理批次数据时出错: {e}")
                continue
        
        return limit_up_stocks
        
    except Exception as e:
        log.error(f"检测涨停时出错: {e}")
        return []

def get_limit_up_analysis(limit_up_stocks):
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

def detect_continuous_limit_up(order_book_ids, days=2):
    """
    检测连续涨停股票
    
    参数:
        order_book_ids: 股票代码列表
        days: 连续涨停天数阈值
        
    返回:
        list: 连续涨停股票代码列表
    """
    try:
        if not order_book_ids:
            return []
            
        continuous_limit_stocks = []
        current_time = get_datetime()
        
        # 分批处理
        batch_size = 50
        for i in range(0, len(order_book_ids), batch_size):
            batch_stocks = order_book_ids[i:i+batch_size]
            
            try:
                # 获取近期价格数据
                price_data = get_price(
                    order_book_ids=batch_stocks,
                    count=days + 5,
                    end_date=current_time,
                    frequency='1d',
                    fields=['close', 'high', 'low']
                )
                
                for stock in batch_stocks:
                    try:
                        if stock not in price_data.minor_axis:
                            continue
                            
                        stock_data = price_data.minor_xs(stock)
                        if len(stock_data) < days + 1:
                            continue
                        
                        # 检查连续涨停
                        continuous_count = 0
                        for j in range(1, min(days + 1, len(stock_data))):
                            prev_close = stock_data['close'].iloc[-(j+1)]
                            current_high = stock_data['high'].iloc[-j]
                            
                            if prev_close > 0:
                                pct_change = (current_high - prev_close) / prev_close * 100
                                if pct_change >= 9.95:
                                    continuous_count += 1
                                else:
                                    break
                        
                        if continuous_count >= days:
                            continuous_limit_stocks.append(stock)
                            
                    except Exception as e:
                        log.debug(f"检测股票 {stock} 连续涨停时出错: {e}")
                        continue
                        
            except Exception as e:
                log.debug(f"处理连续涨停批次数据时出错: {e}")
                continue
        
        return continuous_limit_stocks
        
    except Exception as e:
        log.error(f"检测连续涨停时出错: {e}")
        return []