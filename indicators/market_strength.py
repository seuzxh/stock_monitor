# indicators/market_strength.py - 市场强度指标（同花顺API版本）
from mindgo_api import *

def calculate_3m_lsi_mindgo(order_book_ids, window=3):
    """
    使用同花顺API计算3分钟联动强度指数
    
    参数:
        order_book_ids: 股票代码列表
        window: 时间窗口(分钟)
        
    返回:
        dict: 各股票的LSI值 {stock_code: lsi_value}
    """
    try:
        if not order_book_ids:
            return {}
            
        lsi_results = {}
        current_time = get_datetime()
        
        # 分批处理，避免单次请求过多股票
        batch_size = 100
        for i in range(0, len(order_book_ids), batch_size):
            batch_stocks = order_book_ids[i:i+batch_size]
            
            try:
                # 获取当前价格数据
                current_prices = get_price(
                    order_book_ids=batch_stocks,
                    start_date=current_time,
                    end_date=current_time,
                    frequency='1m',
                    fields=['close', 'volume']
                )
                
                # 获取历史价格用于计算涨跌幅
                history_data = get_price(
                    order_book_ids=batch_stocks,
                    count=window + 20,  # 多获取一些数据用于计算均值
                    end_date=current_time,
                    frequency='1m',
                    fields=['close', 'volume']
                )
                
                for stock in batch_stocks:
                    try:
                        if stock not in history_data.minor_axis:
                            continue
                            
                        # 获取该股票的历史数据
                        stock_data = history_data.minor_xs(stock)
                        
                        if len(stock_data) < window + 5:
                            continue
                            
                        # 计算价格变化率（最近window分钟）
                        recent_prices = stock_data['close'].iloc[-window:]
                        if len(recent_prices) >= 2:
                            price_change = (recent_prices.iloc[-1] - recent_prices.iloc[0]) / recent_prices.iloc[0]
                        else:
                            price_change = 0
                        
                        # 计算成交量放大系数
                        recent_volume = stock_data['volume'].iloc[-1]
                        avg_volume = stock_data['volume'].iloc[-20:].mean() if len(stock_data) >= 20 else recent_volume
                        
                        if avg_volume > 0:
                            vol_factor = recent_volume / avg_volume
                        else:
                            vol_factor = 1
                        
                        # 计算LSI = 涨跌幅 * 成交量系数
                        lsi = price_change * vol_factor * 100  # 乘以100转换为百分比
                        lsi_results[stock] = lsi
                        
                    except Exception as e:
                        log.debug(f"计算股票 {stock} LSI时出错: {e}")
                        continue
                        
            except Exception as e:
                log.debug(f"处理批次数据时出错: {e}")
                continue
        
        return lsi_results
        
    except Exception as e:
        log.error(f"计算LSI时出错: {e}")
        return {}

def calculate_sector_lsi(sector_stocks):
    """
    计算板块LSI强度
    
    参数:
        sector_stocks: 板块股票代码列表
        
    返回:
        float: 板块平均LSI值
    """
    try:
        lsi_values = calculate_3m_lsi_mindgo(sector_stocks)
        if lsi_values:
            return sum(lsi_values.values()) / len(lsi_values)
        return 0.0
    except Exception as e:
        log.error(f"计算板块LSI时出错: {e}")
        return 0.0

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