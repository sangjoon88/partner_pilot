from datetime import datetime
from typing import Optional


def format_currency(amount: float, currency: str = 'KRW') -> str:
    """
    통화 형식 변환

    Args:
        amount: 금액
        currency: 통화 단위

    Returns:
        형식화된 문자열
    """
    if currency == 'KRW':
        return f"{amount:,.0f}원"
    else:
        return f"{currency} {amount:,.2f}"


def format_date(date: datetime, format_str: str = '%Y-%m-%d %H:%M') -> str:
    """
    날짜 형식 변환

    Args:
        date: datetime 객체
        format_str: 형식 문자열

    Returns:
        형식화된 날짜 문자열
    """
    if isinstance(date, datetime):
        return date.strftime(format_str)
    return str(date)


def get_risk_color(risk_level: str) -> str:
    """
    위험도에 따른 색상 반환

    Args:
        risk_level: 위험도 ('low', 'medium', 'high', 'critical')

    Returns:
        색상 코드
    """
    colors = {
        'low': '#28a745',      # 녹색
        'medium': '#ffc107',   # 노란색
        'high': '#fd7e14',     # 주황색
        'critical': '#dc3545'  # 빨간색
    }
    return colors.get(risk_level.lower(), '#6c757d')


def get_risk_emoji(risk_level: str) -> str:
    """
    위험도에 따른 이모지 반환

    Args:
        risk_level: 위험도

    Returns:
        이모지
    """
    emojis = {
        'low': '✅',
        'medium': '⚠️',
        'high': '🔴',
        'critical': '🚨'
    }
    return emojis.get(risk_level.lower(), '❓')


def get_sentiment_emoji(sentiment: str) -> str:
    """
    감정에 따른 이모지 반환

    Args:
        sentiment: 감정 ('positive', 'negative', 'neutral')

    Returns:
        이모지
    """
    emojis = {
        'positive': '😊',
        'negative': '😞',
        'neutral': '😐'
    }
    return emojis.get(sentiment.lower(), '❓')


def get_trend_emoji(trend: str) -> str:
    """
    추세에 따른 이모지 반환

    Args:
        trend: 추세 ('up', 'down', 'stable')

    Returns:
        이모지
    """
    emojis = {
        'up': '📈',
        'down': '📉',
        'stable': '➡️'
    }
    return emojis.get(trend.lower(), '❓')


def truncate_text(text: str, max_length: int = 100, suffix: str = '...') -> str:
    """
    텍스트 자르기

    Args:
        text: 원본 텍스트
        max_length: 최대 길이
        suffix: 접미사

    Returns:
        잘린 텍스트
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix
