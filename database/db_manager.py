from sqlalchemy import create_engine, desc
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timedelta
from typing import List, Optional
import os

from .models import Base, Company, NewsArticle, StockPrice, Analysis


class DatabaseManager:
    """SQLite 데이터베이스 관리 클래스"""

    def __init__(self, db_path: str = "partner_companies.db"):
        """
        Args:
            db_path: 데이터베이스 파일 경로
        """
        self.db_path = db_path
        self.engine = create_engine(f'sqlite:///{db_path}', echo=False)
        self.SessionLocal = scoped_session(sessionmaker(bind=self.engine))
        self._create_tables()

    def _create_tables(self):
        """테이블 생성"""
        Base.metadata.create_all(self.engine)

    def get_session(self):
        """세션 반환"""
        return self.SessionLocal()

    # ==================== Company CRUD ====================

    def add_company(self, name: str, stock_code: Optional[str] = None,
                   industry: Optional[str] = None, description: Optional[str] = None) -> Company:
        """제휴 업체 추가"""
        session = self.get_session()
        try:
            company = Company(
                name=name,
                stock_code=stock_code,
                industry=industry,
                description=description
            )
            session.add(company)
            session.commit()
            session.refresh(company)
            return company
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_all_companies(self, active_only: bool = True) -> List[Company]:
        """모든 제휴 업체 조회"""
        session = self.get_session()
        try:
            query = session.query(Company)
            if active_only:
                query = query.filter(Company.is_active == True)
            return query.all()
        finally:
            session.close()

    def get_company_by_id(self, company_id: int) -> Optional[Company]:
        """ID로 업체 조회"""
        session = self.get_session()
        try:
            return session.query(Company).filter(Company.id == company_id).first()
        finally:
            session.close()

    def get_company_by_name(self, name: str) -> Optional[Company]:
        """이름으로 업체 조회"""
        session = self.get_session()
        try:
            return session.query(Company).filter(Company.name == name).first()
        finally:
            session.close()

    def update_company(self, company_id: int, **kwargs) -> Optional[Company]:
        """업체 정보 수정"""
        session = self.get_session()
        try:
            company = session.query(Company).filter(Company.id == company_id).first()
            if company:
                for key, value in kwargs.items():
                    if hasattr(company, key):
                        setattr(company, key, value)
                company.updated_at = datetime.now()
                session.commit()
                session.refresh(company)
            return company
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def delete_company(self, company_id: int, permanent: bool = False) -> bool:
        """
        업체 삭제

        Args:
            company_id: 업체 ID
            permanent: True면 완전 삭제 (hard delete), False면 비활성화 (soft delete)

        Returns:
            성공 여부
        """
        session = self.get_session()
        try:
            company = session.query(Company).filter(Company.id == company_id).first()
            if company:
                if permanent:
                    # 완전 삭제 - cascade로 관련 데이터도 모두 삭제됨
                    session.delete(company)
                else:
                    # 비활성화만
                    company.is_active = False
                session.commit()
                return True
            return False
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    # ==================== NewsArticle CRUD ====================

    def add_news_article(self, company_id: int, title: str, content: Optional[str] = None,
                        url: Optional[str] = None, source: Optional[str] = None,
                        published_at: Optional[datetime] = None, sentiment: Optional[str] = None) -> NewsArticle:
        """뉴스 기사 추가 (중복 체크 포함)"""
        session = self.get_session()
        try:
            # URL 기반 중복 체크
            if url:
                existing = session.query(NewsArticle).filter(
                    NewsArticle.company_id == company_id,
                    NewsArticle.url == url
                ).first()
                if existing:
                    return existing

            # URL이 없는 경우 제목과 발행일로 중복 체크
            else:
                existing = session.query(NewsArticle).filter(
                    NewsArticle.company_id == company_id,
                    NewsArticle.title == title,
                    NewsArticle.published_at == published_at
                ).first()
                if existing:
                    return existing

            # 중복이 없으면 새로 추가
            article = NewsArticle(
                company_id=company_id,
                title=title,
                content=content,
                url=url,
                source=source,
                published_at=published_at or datetime.now(),
                sentiment=sentiment
            )
            session.add(article)
            session.commit()
            session.refresh(article)
            return article
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_company_news(self, company_id: int, days: int = 7) -> List[NewsArticle]:
        """특정 업체의 최근 뉴스 조회"""
        session = self.get_session()
        try:
            since_date = datetime.now() - timedelta(days=days)
            return session.query(NewsArticle).filter(
                NewsArticle.company_id == company_id,
                NewsArticle.published_at >= since_date
            ).order_by(desc(NewsArticle.published_at)).all()
        finally:
            session.close()

    # ==================== StockPrice CRUD ====================

    def add_stock_price(self, company_id: int, date: datetime, open_price: float,
                       close_price: float, high_price: float, low_price: float,
                       volume: int, change_rate: Optional[float] = None) -> StockPrice:
        """주가 정보 추가"""
        session = self.get_session()
        try:
            stock_price = StockPrice(
                company_id=company_id,
                date=date,
                open_price=open_price,
                close_price=close_price,
                high_price=high_price,
                low_price=low_price,
                volume=volume,
                change_rate=change_rate
            )
            session.add(stock_price)
            session.commit()
            session.refresh(stock_price)
            return stock_price
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_company_stock_prices(self, company_id: int, days: int = 30) -> List[StockPrice]:
        """특정 업체의 주가 이력 조회"""
        session = self.get_session()
        try:
            since_date = datetime.now() - timedelta(days=days)
            return session.query(StockPrice).filter(
                StockPrice.company_id == company_id,
                StockPrice.date >= since_date
            ).order_by(desc(StockPrice.date)).all()
        finally:
            session.close()

    def get_latest_stock_price(self, company_id: int) -> Optional[StockPrice]:
        """최신 주가 조회"""
        session = self.get_session()
        try:
            return session.query(StockPrice).filter(
                StockPrice.company_id == company_id
            ).order_by(desc(StockPrice.date)).first()
        finally:
            session.close()

    # ==================== Analysis CRUD ====================

    def add_analysis(self, company_id: int, risk_level: str, summary: str,
                    details: Optional[str] = None, recommendations: Optional[str] = None,
                    news_sentiment: Optional[str] = None, stock_trend: Optional[str] = None,
                    confidence_score: Optional[float] = None) -> Analysis:
        """AI 분석 결과 추가"""
        session = self.get_session()
        try:
            analysis = Analysis(
                company_id=company_id,
                risk_level=risk_level,
                summary=summary,
                details=details,
                recommendations=recommendations,
                news_sentiment=news_sentiment,
                stock_trend=stock_trend,
                confidence_score=confidence_score
            )
            session.add(analysis)
            session.commit()
            session.refresh(analysis)
            return analysis
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_latest_analysis(self, company_id: int) -> Optional[Analysis]:
        """최신 분석 결과 조회"""
        session = self.get_session()
        try:
            return session.query(Analysis).filter(
                Analysis.company_id == company_id
            ).order_by(desc(Analysis.analysis_date)).first()
        finally:
            session.close()

    def get_company_analyses(self, company_id: int, limit: int = 10) -> List[Analysis]:
        """업체의 분석 이력 조회"""
        session = self.get_session()
        try:
            return session.query(Analysis).filter(
                Analysis.company_id == company_id
            ).order_by(desc(Analysis.analysis_date)).limit(limit).all()
        finally:
            session.close()

    def get_high_risk_companies(self) -> List[tuple]:
        """위험도가 높은 업체 목록 조회"""
        session = self.get_session()
        try:
            # 각 업체의 최신 분석 결과 중 high, critical인 것들
            subquery = session.query(
                Analysis.company_id,
                Analysis.risk_level,
                Analysis.summary
            ).distinct(Analysis.company_id).order_by(
                Analysis.company_id,
                desc(Analysis.analysis_date)
            ).subquery()

            results = session.query(Company, subquery.c.risk_level, subquery.c.summary).join(
                subquery, Company.id == subquery.c.company_id
            ).filter(
                subquery.c.risk_level.in_(['high', 'critical'])
            ).all()

            return results
        finally:
            session.close()

    def close(self):
        """데이터베이스 연결 종료"""
        self.SessionLocal.remove()
        self.engine.dispose()
