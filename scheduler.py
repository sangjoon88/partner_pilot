"""
자동 분석 스케줄러
3시간마다 모든 업체의 뉴스/주가를 수집하고 AI 분석을 실행합니다.
"""
import os
import time
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from dotenv import load_dotenv

from database import DatabaseManager
from services.news_fetcher_google import GoogleNewsFetcher
from services.stock_fetcher import StockFetcher
from services.ai_analyzer import AIAnalyzer

# 환경 변수 로드
load_dotenv()


class AnalysisScheduler:
    """자동 분석 스케줄러"""

    def __init__(self):
        self.db = DatabaseManager()
        self.news_fetcher = GoogleNewsFetcher()
        self.stock_fetcher = StockFetcher()

        # AI Analyzer 초기화 시도
        try:
            self.ai_analyzer = AIAnalyzer()
        except ValueError as e:
            print(f"[Warning] Claude API 초기화 실패: {e}")
            print("[Warning] 자동 분석이 비활성화됩니다.")
            self.ai_analyzer = None

        self.scheduler = BackgroundScheduler()

    def analyze_company(self, company_id: int):
        """개별 업체 분석"""
        company = self.db.get_company_by_id(company_id)
        if not company:
            print(f"[Error] 업체 ID {company_id}를 찾을 수 없습니다.")
            return

        print(f"\n{'='*60}")
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 분석 시작: {company.name}")
        print(f"{'='*60}")

        try:
            # 1. 뉴스 수집
            print(f"[1/3] 뉴스 수집 중...")
            news_data = self.news_fetcher.fetch_company_news(company.name, days=7, max_results=10)
            print(f"      → {len(news_data)}건의 뉴스 수집 완료")

            # DB에 저장
            for news in news_data:
                try:
                    self.db.add_news_article(
                        company_id=company.id,
                        title=news['title'],
                        content=news.get('content'),
                        url=news.get('url'),
                        source=news.get('source'),
                        published_at=news.get('published_at')
                    )
                except:
                    pass  # 중복 무시

            # 2. 주가 수집
            stock_data = []
            stock_trend = 'stable'
            volatility = 0.0

            if company.stock_code:
                print(f"[2/3] 주가 수집 중...")
                stock_data = self.stock_fetcher.fetch_stock_data(company.stock_code, days=30)
                print(f"      → {len(stock_data)}일치 주가 수집 완료")

                # DB에 저장
                for stock in stock_data:
                    try:
                        self.db.add_stock_price(
                            company_id=company.id,
                            date=stock['date'],
                            open_price=stock['open_price'],
                            close_price=stock['close_price'],
                            high_price=stock['high_price'],
                            low_price=stock['low_price'],
                            volume=stock['volume'],
                            change_rate=stock.get('change_rate')
                        )
                    except:
                        pass  # 중복 무시

                # 추세 분석
                stock_trend = self.stock_fetcher.calculate_trend(stock_data)
                volatility = self.stock_fetcher.get_volatility(stock_data)
            else:
                print(f"[2/3] 비상장 기업 - 주가 수집 건너뜀")

            # 3. AI 분석
            if self.ai_analyzer and news_data:
                print(f"[3/3] AI 분석 중...")
                analysis_result = self.ai_analyzer.analyze_company(
                    company_name=company.name,
                    news_data=news_data,
                    stock_data=stock_data,
                    stock_trend=stock_trend,
                    volatility=volatility
                )

                # DB에 저장
                self.db.add_analysis(
                    company_id=company.id,
                    risk_level=analysis_result['risk_level'],
                    summary=analysis_result['summary'],
                    details=analysis_result.get('details'),
                    recommendations=analysis_result.get('recommendations'),
                    news_sentiment=analysis_result.get('news_sentiment'),
                    stock_trend=stock_trend,
                    confidence_score=analysis_result.get('confidence_score')
                )

                print(f"      → 분석 완료: {analysis_result['risk_level'].upper()}")
            else:
                print(f"[3/3] AI 분석기 미사용 또는 뉴스 없음")

            print(f"[완료] {company.name} 분석 성공")

        except Exception as e:
            print(f"[Error] {company.name} 분석 중 오류: {e}")

    def run_batch_analysis(self):
        """모든 업체 일괄 분석"""
        print(f"\n{'='*60}")
        print(f"배치 분석 시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}")

        companies = self.db.get_all_companies()

        if not companies:
            print("[Info] 등록된 업체가 없습니다.")
            return

        print(f"[Info] 총 {len(companies)}개 업체 분석 예정")

        for i, company in enumerate(companies, 1):
            print(f"\n[{i}/{len(companies)}] 처리 중...")
            self.analyze_company(company.id)

            # API 레이트 리밋 고려하여 대기 (마지막 업체는 제외)
            if i < len(companies):
                time.sleep(2)

        print(f"\n{'='*60}")
        print(f"배치 분석 완료: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}\n")

    def start(self, interval_hours: int = 3):
        """스케줄러 시작"""
        # 즉시 한 번 실행
        print(f"[Scheduler] 초기 분석 실행 중...")
        self.run_batch_analysis()

        # 주기적 실행 설정
        self.scheduler.add_job(
            func=self.run_batch_analysis,
            trigger=IntervalTrigger(hours=interval_hours),
            id='batch_analysis',
            name=f'업체 자동 분석 ({interval_hours}시간 주기)',
            replace_existing=True
        )

        self.scheduler.start()
        print(f"[Scheduler] 시작됨 - {interval_hours}시간마다 자동 분석 실행")
        print(f"[Scheduler] 다음 실행: {interval_hours}시간 후")

    def stop(self):
        """스케줄러 중지"""
        self.scheduler.shutdown()
        print("[Scheduler] 중지됨")


if __name__ == "__main__":
    # 테스트 실행
    scheduler = AnalysisScheduler()

    print("\n자동 분석 스케줄러 테스트")
    print("Ctrl+C를 눌러 종료하세요.\n")

    try:
        scheduler.start(interval_hours=3)

        # 계속 실행
        while True:
            time.sleep(1)

    except (KeyboardInterrupt, SystemExit):
        print("\n\n스케줄러 종료 중...")
        scheduler.stop()
