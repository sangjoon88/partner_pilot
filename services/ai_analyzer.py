import os
from typing import Dict, List, Optional
from datetime import datetime
import json
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()


class AIAnalyzer:
    """Claude API를 활용한 AI 분석 서비스"""

    def __init__(self):
        api_key = os.getenv('ANTHROPIC_API_KEY')
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.")

        self.client = Anthropic(api_key=api_key)
        self.model = "claude-3-haiku-20240307"  # Claude 3 Haiku (빠르고 저렴)

    def analyze_company(
        self,
        company_name: str,
        news_data: List[Dict],
        stock_data: List[Dict],
        stock_trend: str,
        volatility: float
    ) -> Dict:
        """
        회사의 뉴스와 주가 데이터를 종합 분석

        Args:
            company_name: 회사명
            news_data: 뉴스 데이터 리스트
            stock_data: 주가 데이터 리스트
            stock_trend: 주가 추세 ('up', 'down', 'stable')
            volatility: 변동성 (%)

        Returns:
            분석 결과 딕셔너리
        """
        # 프롬프트 구성
        prompt = self._build_analysis_prompt(
            company_name, news_data, stock_data, stock_trend, volatility
        )

        try:
            # Claude API 호출
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                temperature=0.3,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # 응답 파싱
            analysis_text = response.content[0].text
            result = self._parse_analysis_response(analysis_text)

            # 추가 메타데이터
            result['company_name'] = company_name
            result['analysis_date'] = datetime.now()
            result['news_count'] = len(news_data)
            result['stock_data_points'] = len(stock_data)

            return result

        except Exception as e:
            print(f"AI 분석 오류: {e}")
            return self._get_fallback_analysis(company_name)

    def _build_analysis_prompt(
        self,
        company_name: str,
        news_data: List[Dict],
        stock_data: List[Dict],
        stock_trend: str,
        volatility: float
    ) -> str:
        """분석용 프롬프트 생성"""

        # 뉴스 요약
        news_summary = self._summarize_news(news_data)

        # 주가 데이터가 있는 경우와 없는 경우 구분
        has_stock_data = stock_data and len(stock_data) > 0

        if has_stock_data:
            # 주가 요약
            stock_summary = self._summarize_stock_data(stock_data, stock_trend, volatility)
            stock_section = f"""
**주가 데이터**:
{stock_summary}
"""
            analysis_note = "뉴스와 주가 데이터를 종합적으로 분석하여"
            risk_criteria = """**위험도 판단 기준**:
- **critical**: 심각한 부정적 뉴스 + 급격한 주가 하락, 즉시 조치 필요
- **high**: 부정적 뉴스 또는 주가 하락세, 주의 깊은 모니터링 필요
- **medium**: 일부 우려사항 존재하나 전반적으로 안정적
- **low**: 긍정적이거나 안정적인 상태"""
        else:
            stock_section = """
**주가 데이터**: 비상장 기업 또는 주가 정보 없음
"""
            analysis_note = "뉴스 데이터를 중심으로 분석하여"
            risk_criteria = """**위험도 판단 기준** (뉴스 기반):
- **critical**: 심각한 부정적 뉴스 (법적 문제, 파산, 대규모 손실 등), 즉시 조치 필요
- **high**: 부정적 뉴스가 다수 (논란, 실적 악화, 리콜 등), 주의 깊은 모니터링 필요
- **medium**: 일부 우려사항 존재하나 전반적으로 안정적
- **low**: 긍정적이거나 안정적인 뉴스"""

        prompt = f"""당신은 제휴 업체 리스크 분석 전문가입니다. 다음 회사의 {analysis_note} 현재 상태를 평가하고, 문제가 있는지 판단해주세요.

**회사명**: {company_name}

**뉴스 데이터 (최근 {len(news_data)}건)**:
{news_summary}
{stock_section}

다음 형식으로 JSON 응답을 생성해주세요:

{{
    "risk_level": "low | medium | high | critical",
    "summary": "전체 상황을 2-3문장으로 요약",
    "details": "구체적인 분석 내용",
    "recommendations": "제휴 관리 담당자를 위한 권장사항",
    "news_sentiment": "positive | negative | neutral",
    "confidence_score": 0-100 사이의 숫자
}}

{risk_criteria}

JSON만 응답하세요. 추가 설명은 필요 없습니다."""

        return prompt

    def _summarize_news(self, news_data: List[Dict]) -> str:
        """뉴스 데이터 요약"""
        if not news_data:
            return "최근 뉴스 없음"

        summary_lines = []
        for i, news in enumerate(news_data[:5], 1):  # 최대 5개만
            date_str = news['published_at'].strftime('%Y-%m-%d') if isinstance(news['published_at'], datetime) else 'N/A'
            summary_lines.append(
                f"{i}. [{date_str}] {news['title']}\n   {news.get('content', '')[:100]}"
            )

        return "\n".join(summary_lines)

    def _summarize_stock_data(
        self,
        stock_data: List[Dict],
        stock_trend: str,
        volatility: float
    ) -> str:
        """주가 데이터 요약"""
        if not stock_data:
            return "주가 데이터 없음"

        latest = stock_data[-1] if stock_data else None
        oldest = stock_data[0] if stock_data else None

        trend_kr = {
            'up': '상승세',
            'down': '하락세',
            'stable': '안정세'
        }.get(stock_trend, '안정세')

        summary = f"""
- 기간: {oldest['date'].strftime('%Y-%m-%d') if oldest else 'N/A'} ~ {latest['date'].strftime('%Y-%m-%d') if latest else 'N/A'}
- 시작가: {oldest['close_price']:,.0f}원 → 현재가: {latest['close_price']:,.0f}원
- 변동률: {latest.get('change_rate', 0):.2f}%
- 추세: {trend_kr}
- 변동성: {volatility:.2f}%

최근 5일 종가:"""

        # 최근 5일 데이터
        recent_days = stock_data[-5:] if len(stock_data) >= 5 else stock_data
        for data in recent_days:
            date_str = data['date'].strftime('%Y-%m-%d')
            price = data['close_price']
            change = data.get('change_rate', 0)
            summary += f"\n  - {date_str}: {price:,.0f}원 ({change:+.2f}%)"

        return summary

    def _parse_analysis_response(self, response_text: str) -> Dict:
        """Claude 응답 파싱"""
        try:
            # JSON 추출 (코드 블록이 있을 수 있음)
            if '```json' in response_text:
                json_start = response_text.find('```json') + 7
                json_end = response_text.find('```', json_start)
                json_text = response_text[json_start:json_end].strip()
            elif '```' in response_text:
                json_start = response_text.find('```') + 3
                json_end = response_text.find('```', json_start)
                json_text = response_text[json_start:json_end].strip()
            else:
                json_text = response_text.strip()

            result = json.loads(json_text)

            # 필수 필드 검증
            required_fields = ['risk_level', 'summary', 'details', 'recommendations', 'news_sentiment', 'confidence_score']
            for field in required_fields:
                if field not in result:
                    result[field] = self._get_default_value(field)

            return result

        except json.JSONDecodeError as e:
            print(f"JSON 파싱 오류: {e}")
            print(f"응답 텍스트: {response_text}")

            # 대체 분석 결과
            return {
                'risk_level': 'medium',
                'summary': response_text[:200] if response_text else '분석 결과 파싱 실패',
                'details': response_text,
                'recommendations': '수동으로 검토가 필요합니다.',
                'news_sentiment': 'neutral',
                'confidence_score': 50
            }

    def _get_default_value(self, field: str):
        """필드별 기본값"""
        defaults = {
            'risk_level': 'medium',
            'summary': '분석 진행 중',
            'details': '상세 분석 정보 없음',
            'recommendations': '추가 데이터가 필요합니다.',
            'news_sentiment': 'neutral',
            'confidence_score': 50
        }
        return defaults.get(field, '')

    def _get_fallback_analysis(self, company_name: str) -> Dict:
        """오류 시 대체 분석 결과"""
        return {
            'company_name': company_name,
            'risk_level': 'medium',
            'summary': 'AI 분석을 수행할 수 없습니다. API 키 또는 연결을 확인하세요.',
            'details': 'Claude API 호출에 실패했습니다.',
            'recommendations': 'API 설정을 확인하고 다시 시도하세요.',
            'news_sentiment': 'neutral',
            'stock_trend': 'stable',
            'confidence_score': 0,
            'analysis_date': datetime.now(),
            'news_count': 0,
            'stock_data_points': 0
        }

    def quick_sentiment_analysis(self, news_list: List[Dict]) -> str:
        """
        빠른 뉴스 감정 분석 (간단한 분석용)

        Args:
            news_list: 뉴스 리스트

        Returns:
            'positive', 'negative', 'neutral'
        """
        if not news_list:
            return 'neutral'

        news_text = "\n".join([f"- {news['title']}" for news in news_list[:5]])

        prompt = f"""다음 뉴스 제목들의 전반적인 감정을 분석하세요:

{news_text}

'positive', 'negative', 'neutral' 중 하나만 응답하세요."""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=50,
                temperature=0,
                messages=[{"role": "user", "content": prompt}]
            )

            sentiment = response.content[0].text.strip().lower()
            if sentiment in ['positive', 'negative', 'neutral']:
                return sentiment
            return 'neutral'

        except Exception as e:
            print(f"감정 분석 오류: {e}")
            return 'neutral'
