import os
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()


class NewsFetcher:
    """뉴스 수집 서비스"""

    def __init__(self):
        self.naver_client_id = os.getenv('NAVER_CLIENT_ID')
        self.naver_client_secret = os.getenv('NAVER_CLIENT_SECRET')
        self.use_naver_api = bool(self.naver_client_id and self.naver_client_secret)

    def fetch_company_news(self, company_name: str, days: int = 7, max_results: int = 10) -> List[Dict]:
        """
        특정 회사의 뉴스 수집

        Args:
            company_name: 회사명
            days: 검색할 일수
            max_results: 최대 결과 수

        Returns:
            뉴스 기사 리스트
        """
        if self.use_naver_api:
            return self._fetch_from_naver(company_name, max_results)
        else:
            return self._fetch_demo_news(company_name, days, max_results)

    def _fetch_from_naver(self, query: str, display: int = 10) -> List[Dict]:
        """
        네이버 뉴스 API를 통한 뉴스 수집

        Args:
            query: 검색어
            display: 가져올 뉴스 개수

        Returns:
            뉴스 기사 리스트
        """
        url = "https://openapi.naver.com/v1/search/news.json"
        headers = {
            "X-Naver-Client-Id": self.naver_client_id,
            "X-Naver-Client-Secret": self.naver_client_secret
        }
        params = {
            "query": query,
            "display": display,
            "sort": "date"  # 최신순
        }

        try:
            response = requests.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get('items', []):
                news_list.append({
                    'title': self._clean_html_tags(item.get('title', '')),
                    'content': self._clean_html_tags(item.get('description', '')),
                    'url': item.get('link', ''),
                    'source': '네이버뉴스',
                    'published_at': self._parse_naver_date(item.get('pubDate', ''))
                })

            return news_list

        except requests.exceptions.RequestException as e:
            print(f"네이버 뉴스 API 오류: {e}")
            return []

    def _fetch_demo_news(self, company_name: str, days: int, max_results: int) -> List[Dict]:
        """
        데모용 뉴스 데이터 (API 키가 없을 때)

        실제 프로젝트에서는 웹 크롤링이나 다른 뉴스 소스를 사용할 수 있습니다.
        """
        print(f"[Warning] 네이버 API 키가 설정되지 않았습니다. 데모 데이터를 반환합니다.")
        print(f"   .env 파일에 NAVER_CLIENT_ID와 NAVER_CLIENT_SECRET을 설정하세요.")

        demo_news = [
            {
                'title': f'{company_name} 실적 발표 예정',
                'content': f'{company_name}가 다음 분기 실적을 발표할 예정입니다.',
                'url': 'https://example.com/news/1',
                'source': '데모뉴스',
                'published_at': datetime.now() - timedelta(days=1)
            },
            {
                'title': f'{company_name} 신제품 출시',
                'content': f'{company_name}가 새로운 제품 라인업을 공개했습니다.',
                'url': 'https://example.com/news/2',
                'source': '데모뉴스',
                'published_at': datetime.now() - timedelta(days=3)
            },
            {
                'title': f'{company_name} 경영진 변화',
                'content': f'{company_name}의 새로운 CEO가 취임했습니다.',
                'url': 'https://example.com/news/3',
                'source': '데모뉴스',
                'published_at': datetime.now() - timedelta(days=5)
            }
        ]

        return demo_news[:max_results]

    @staticmethod
    def _clean_html_tags(text: str) -> str:
        """HTML 태그 제거"""
        import re
        clean = re.compile('<.*?>')
        return re.sub(clean, '', text)

    @staticmethod
    def _parse_naver_date(date_str: str) -> datetime:
        """네이버 날짜 형식 파싱"""
        try:
            # 네이버 API 날짜 형식: "Mon, 27 Nov 2023 10:30:00 +0900"
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(date_str)
        except:
            return datetime.now()

    def analyze_sentiment(self, news_list: List[Dict]) -> str:
        """
        뉴스 전반적인 감정 분석 (간단한 버전)
        실제로는 AI가 더 정교하게 분석합니다.

        Returns:
            'positive', 'negative', 'neutral'
        """
        if not news_list:
            return 'neutral'

        # 간단한 키워드 기반 감정 분석
        positive_keywords = ['성장', '증가', '상승', '호조', '개선', '확대', '신제품', '출시']
        negative_keywords = ['하락', '감소', '부진', '악화', '손실', '적자', '논란', '리콜']

        positive_count = 0
        negative_count = 0

        for news in news_list:
            text = news['title'] + ' ' + news.get('content', '')
            positive_count += sum(1 for keyword in positive_keywords if keyword in text)
            negative_count += sum(1 for keyword in negative_keywords if keyword in text)

        if positive_count > negative_count * 1.5:
            return 'positive'
        elif negative_count > positive_count * 1.5:
            return 'negative'
        else:
            return 'neutral'
