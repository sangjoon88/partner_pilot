from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class Company(Base):
    """제휴 업체 모델"""
    __tablename__ = 'companies'

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False, unique=True)
    stock_code = Column(String(20), unique=True)  # 주식 코드 (예: 005930)
    industry = Column(String(100))  # 업종
    description = Column(Text)  # 회사 설명
    is_active = Column(Boolean, default=True)  # 활성 상태
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    # 관계 설정
    news_articles = relationship('NewsArticle', back_populates='company', cascade='all, delete-orphan')
    stock_prices = relationship('StockPrice', back_populates='company', cascade='all, delete-orphan')
    analyses = relationship('Analysis', back_populates='company', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<Company(name='{self.name}', stock_code='{self.stock_code}')>"


class NewsArticle(Base):
    """뉴스 기사 모델"""
    __tablename__ = 'news_articles'

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text)
    url = Column(String(1000))
    source = Column(String(100))  # 뉴스 출처
    published_at = Column(DateTime)
    sentiment = Column(String(20))  # positive, negative, neutral
    created_at = Column(DateTime, default=datetime.now)

    # 관계 설정
    company = relationship('Company', back_populates='news_articles')

    def __repr__(self):
        return f"<NewsArticle(title='{self.title[:30]}...', source='{self.source}')>"


class StockPrice(Base):
    """주가 정보 모델"""
    __tablename__ = 'stock_prices'

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)
    date = Column(DateTime, nullable=False)
    open_price = Column(Float)
    close_price = Column(Float)
    high_price = Column(Float)
    low_price = Column(Float)
    volume = Column(Integer)
    change_rate = Column(Float)  # 변동률 (%)
    created_at = Column(DateTime, default=datetime.now)

    # 관계 설정
    company = relationship('Company', back_populates='stock_prices')

    def __repr__(self):
        return f"<StockPrice(company_id={self.company_id}, date='{self.date}', close={self.close_price})>"


class Analysis(Base):
    """AI 분석 결과 모델"""
    __tablename__ = 'analyses'

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)
    analysis_date = Column(DateTime, default=datetime.now)
    risk_level = Column(String(20))  # low, medium, high, critical
    summary = Column(Text)  # 분석 요약
    details = Column(Text)  # 상세 분석 내용
    recommendations = Column(Text)  # 권장사항
    news_sentiment = Column(String(20))  # 뉴스 전반적 감정
    stock_trend = Column(String(20))  # 주가 추세 (up, down, stable)
    confidence_score = Column(Float)  # 신뢰도 점수 (0-100)

    # 관계 설정
    company = relationship('Company', back_populates='analyses')

    def __repr__(self):
        return f"<Analysis(company_id={self.company_id}, risk_level='{self.risk_level}')>"
