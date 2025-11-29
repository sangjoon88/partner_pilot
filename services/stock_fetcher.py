import yfinance as yf
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import pandas as pd


class StockFetcher:
    """주가 데이터 수집 서비스"""

    def __init__(self):
        pass

    def fetch_stock_data(self, stock_code: str, days: int = 30) -> List[Dict]:
        """
        주가 데이터 수집

        Args:
            stock_code: 주식 코드 (예: "005930.KS" - 삼성전자)
            days: 조회할 일수

        Returns:
            주가 데이터 리스트
        """
        if not stock_code:
            print(f"[Warning] 주식 코드가 없습니다.")
            return []

        # 한국 주식 코드 형식 확인 (.KS 또는 .KQ 접미사)
        if not stock_code.endswith(('.KS', '.KQ')):
            # 코드만 있는 경우 코스피(.KS)로 가정
            stock_code = f"{stock_code}.KS"

        try:
            # yfinance로 데이터 가져오기
            ticker = yf.Ticker(stock_code)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            # 히스토리 데이터 가져오기
            hist = ticker.history(start=start_date, end=end_date)

            if hist.empty:
                print(f"[Warning] {stock_code}에 대한 주가 데이터를 찾을 수 없습니다.")
                return []

            stock_data = []
            for date, row in hist.iterrows():
                # 변동률 계산
                change_rate = 0
                if len(stock_data) > 0:
                    prev_close = stock_data[-1]['close_price']
                    if prev_close > 0:
                        change_rate = ((row['Close'] - prev_close) / prev_close) * 100

                stock_data.append({
                    'date': date.to_pydatetime(),
                    'open_price': float(row['Open']),
                    'close_price': float(row['Close']),
                    'high_price': float(row['High']),
                    'low_price': float(row['Low']),
                    'volume': int(row['Volume']),
                    'change_rate': round(change_rate, 2)
                })

            return stock_data

        except Exception as e:
            print(f"주가 데이터 수집 오류 ({stock_code}): {e}")
            return []

    def get_latest_price(self, stock_code: str) -> Optional[Dict]:
        """
        최신 주가 정보 조회

        Args:
            stock_code: 주식 코드

        Returns:
            최신 주가 정보
        """
        stock_data = self.fetch_stock_data(stock_code, days=5)
        if stock_data:
            return stock_data[-1]
        return None

    def calculate_trend(self, stock_data: List[Dict], period: int = 7) -> str:
        """
        주가 추세 분석

        Args:
            stock_data: 주가 데이터 리스트
            period: 분석 기간 (일)

        Returns:
            'up', 'down', 'stable'
        """
        if len(stock_data) < 2:
            return 'stable'

        # 최근 period일 동안의 데이터 사용
        recent_data = stock_data[-period:]

        if len(recent_data) < 2:
            return 'stable'

        # 시작가와 종가 비교
        start_price = recent_data[0]['close_price']
        end_price = recent_data[-1]['close_price']

        change_percent = ((end_price - start_price) / start_price) * 100

        if change_percent > 3:
            return 'up'
        elif change_percent < -3:
            return 'down'
        else:
            return 'stable'

    def get_volatility(self, stock_data: List[Dict]) -> float:
        """
        변동성 계산 (표준편차)

        Args:
            stock_data: 주가 데이터 리스트

        Returns:
            변동성 (%)
        """
        if len(stock_data) < 2:
            return 0.0

        prices = [data['close_price'] for data in stock_data]
        df = pd.DataFrame({'price': prices})
        returns = df['price'].pct_change().dropna()

        if len(returns) == 0:
            return 0.0

        volatility = returns.std() * 100
        return round(volatility, 2)

    @staticmethod
    def format_stock_code(code: str, market: str = 'KS') -> str:
        """
        주식 코드 형식 변환

        Args:
            code: 주식 코드 (숫자만)
            market: 시장 구분 ('KS': 코스피, 'KQ': 코스닥)

        Returns:
            yfinance 형식의 주식 코드
        """
        code = code.strip()
        if not code.endswith(('.KS', '.KQ')):
            code = f"{code}.{market}"
        return code

    def get_stock_info(self, stock_code: str) -> Dict:
        """
        주식 기본 정보 조회

        Args:
            stock_code: 주식 코드

        Returns:
            주식 정보 딕셔너리
        """
        if not stock_code.endswith(('.KS', '.KQ')):
            stock_code = f"{stock_code}.KS"

        try:
            ticker = yf.Ticker(stock_code)
            info = ticker.info

            return {
                'name': info.get('longName', info.get('shortName', 'N/A')),
                'sector': info.get('sector', 'N/A'),
                'industry': info.get('industry', 'N/A'),
                'market_cap': info.get('marketCap', 0),
                'currency': info.get('currency', 'KRW')
            }
        except Exception as e:
            print(f"주식 정보 조회 오류: {e}")
            return {}
