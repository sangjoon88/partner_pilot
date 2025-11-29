import feedparser
import requests
from datetime import datetime, timedelta
from typing import List, Dict
from bs4 import BeautifulSoup
from urllib.parse import urlencode


class GoogleNewsFetcher:
    """Google News RSS를 활용한 무료 뉴스 수집"""

    def __init__(self):
        self.base_url = "https://news.google.com/rss/search"

    def fetch_company_news(self, company_name: str, days: int = 7, max_results: int = 10) -> List[Dict]:
        """
        Google News RSS로 뉴스 수집 (완전 무료)

        Args:
            company_name: 회사명
            days: 검색할 일수
            max_results: 최대 결과 수

        Returns:
            뉴스 기사 리스트
        """
        try:
            # Google News RSS URL 구성
            params = {
                'q': f'{company_name} when:{days}d',
                'hl': 'ko',  # 한국어
                'gl': 'KR',  # 한국
                'ceid': 'KR:ko'
            }

            # URL 인코딩 적용
            query_string = urlencode(params)
            url = f"{self.base_url}?{query_string}"

            # RSS 피드 파싱
            feed = feedparser.parse(url)

            news_list = []
            for entry in feed.entries[:max_results]:
                # 발행일 파싱
                published_date = self._parse_date(entry.get('published', ''))

                # 제목에서 출처 추출 (Google News 형식: "제목 - 출처")
                title = entry.get('title', '')
                source = '뉴스'
                if ' - ' in title:
                    title_parts = title.rsplit(' - ', 1)
                    title = title_parts[0]
                    source = title_parts[1] if len(title_parts) > 1 else '뉴스'

                news_list.append({
                    'title': title,
                    'content': self._clean_html(entry.get('summary', '')),
                    'url': entry.get('link', ''),
                    'source': source,
                    'published_at': published_date
                })

            return news_list

        except Exception as e:
            print(f"Google News 수집 오류: {e}")
            return self._get_fallback_news(company_name, max_results)

    def fetch_company_news_naver(self, company_name: str, max_results: int = 10) -> List[Dict]:
        """
        네이버 뉴스 검색 (무료, API 키 불필요)

        Args:
            company_name: 회사명
            max_results: 최대 결과 수

        Returns:
            뉴스 기사 리스트
        """
        try:
            # 네이버 뉴스 검색 URL
            search_url = f"https://search.naver.com/search.naver?where=news&query={company_name}&sort=1"

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            response = requests.get(search_url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')
            news_list = []

            # 뉴스 항목 파싱
            news_items = soup.select('.news_area')[:max_results]

            for item in news_items:
                try:
                    title_elem = item.select_one('.news_tit')
                    if not title_elem:
                        continue

                    title = title_elem.get_text(strip=True)
                    url = title_elem.get('href', '')

                    # 본문 요약
                    content_elem = item.select_one('.news_dsc')
                    content = content_elem.get_text(strip=True) if content_elem else ''

                    # 출처
                    source_elem = item.select_one('.info_group .press')
                    source = source_elem.get_text(strip=True) if source_elem else '네이버뉴스'

                    # 날짜
                    date_elem = item.select_one('.info_group span:last-child')
                    date_text = date_elem.get_text(strip=True) if date_elem else ''
                    published_date = self._parse_naver_date(date_text)

                    news_list.append({
                        'title': title,
                        'content': content,
                        'url': url,
                        'source': source,
                        'published_at': published_date
                    })

                except Exception as e:
                    continue

            return news_list if news_list else self._get_fallback_news(company_name, max_results)

        except Exception as e:
            print(f"네이버 뉴스 수집 오류: {e}")
            return self._get_fallback_news(company_name, max_results)

    def _parse_date(self, date_str: str) -> datetime:
        """날짜 문자열 파싱"""
        try:
            # RFC 2822 형식 파싱
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(date_str)
        except:
            return datetime.now()

    def _parse_naver_date(self, date_text: str) -> datetime:
        """네이버 날짜 형식 파싱"""
        try:
            now = datetime.now()

            if '분 전' in date_text or '초 전' in date_text:
                return now
            elif '시간 전' in date_text:
                hours = int(date_text.replace('시간 전', '').strip())
                return now - timedelta(hours=hours)
            elif '일 전' in date_text:
                days = int(date_text.replace('일 전', '').strip())
                return now - timedelta(days=days)
            else:
                # 날짜 형식 (예: 2023.11.28)
                return datetime.strptime(date_text.replace('.', '-'), '%Y-%m-%d')
        except:
            return datetime.now()

    @staticmethod
    def _clean_html(text: str) -> str:
        """HTML 태그 제거"""
        soup = BeautifulSoup(text, 'html.parser')
        return soup.get_text(strip=True)

    def _get_fallback_news(self, company_name: str, max_results: int) -> List[Dict]:
        """대체 뉴스 데이터"""
        print(f"[Warning] 뉴스 수집 실패. 데모 데이터를 반환합니다.")

        demo_news = [
            {
                'title': f'{company_name} 관련 최신 소식',
                'content': f'{company_name}에 대한 뉴스 데이터를 수집할 수 없습니다.',
                'url': 'https://example.com',
                'source': '데모',
                'published_at': datetime.now() - timedelta(days=1)
            }
        ]

        return demo_news[:max_results]

    def analyze_sentiment(self, news_list: List[Dict]) -> str:
        """
        뉴스 감정 분석 (간단한 키워드 기반)

        Returns:
            'positive', 'negative', 'neutral'
        """
        if not news_list:
            return 'neutral'

        positive_keywords = [
            '성장', '증가', '상승', '호조', '개선', '확대', '신제품', '출시',
            '수익', '성공', '우수', '선정', '수상', '협력', '투자유치', '흑자'
        ]

        negative_keywords = [
            '하락', '감소', '부진', '악화', '손실', '적자', '논란', '리콜',
            '제재', '중단', '폐쇄', '파산', '위기', '적발', '처벌', '고소'
        ]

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
