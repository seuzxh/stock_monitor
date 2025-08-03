# config.py - 配置文件
# 同花顺SuperMind平台配置
MINDGO_API_KEY = "your_api_key"   # 替换为你的同花顺API Key
MINDGO_SECRET = "your_secret"     # 替换为你的API Secret

# 策略参数配置
INITIAL_CAPITAL = 1000000        # 初始资金
BENCHMARK = '000300.SH'          # 基准指数（沪深300）
TRADING_FREQUENCY = 'MINUTE'     # 交易频率：MINUTE/DAY
SLIPPAGE_RATE = 0.002           # 滑点率
COMMISSION_RATE = 0.0002        # 手续费率

# 监控参数
LSI_THRESHOLD = 2.0             # LSI预警阈值
LIMIT_UP_THRESHOLD = 9.95       # 涨停阈值
MONITOR_INTERVAL = 3            # 监控间隔(分钟)

# 股票池配置
STOCK_POOL = []                 # 自定义股票池，空列表表示全市场