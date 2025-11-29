"""중복 뉴스 기사 제거 스크립트"""
from database.db_manager import DatabaseManager
from database.models import NewsArticle
from sqlalchemy import func

def remove_duplicate_news():
    """중복된 뉴스 기사 제거 (URL 기준)"""
    db = DatabaseManager()
    session = db.get_session()

    try:
        # URL이 있는 뉴스 중복 제거
        print("URL 기반 중복 제거 중...")

        # 각 URL별로 가장 오래된 것만 남기고 삭제
        duplicates = session.query(
            NewsArticle.company_id,
            NewsArticle.url,
            func.count(NewsArticle.id).label('count')
        ).filter(
            NewsArticle.url.isnot(None),
            NewsArticle.url != ''
        ).group_by(
            NewsArticle.company_id,
            NewsArticle.url
        ).having(
            func.count(NewsArticle.id) > 1
        ).all()

        total_removed = 0

        for company_id, url, count in duplicates:
            # 해당 URL의 모든 기사 조회 (가장 오래된 순)
            articles = session.query(NewsArticle).filter(
                NewsArticle.company_id == company_id,
                NewsArticle.url == url
            ).order_by(NewsArticle.created_at).all()

            # 첫 번째(가장 오래된 것)만 남기고 나머지 삭제
            for article in articles[1:]:
                session.delete(article)
                total_removed += 1

            print(f"  - Company {company_id}, URL: {url[:50]}... ({count-1}개 제거)")

        # URL이 없는 뉴스는 제목+발행일 기준 중복 제거
        print("\n제목+발행일 기반 중복 제거 중...")

        duplicates_no_url = session.query(
            NewsArticle.company_id,
            NewsArticle.title,
            NewsArticle.published_at,
            func.count(NewsArticle.id).label('count')
        ).filter(
            NewsArticle.url.is_(None) | (NewsArticle.url == '')
        ).group_by(
            NewsArticle.company_id,
            NewsArticle.title,
            NewsArticle.published_at
        ).having(
            func.count(NewsArticle.id) > 1
        ).all()

        for company_id, title, published_at, count in duplicates_no_url:
            # 해당 제목+발행일의 모든 기사 조회
            articles = session.query(NewsArticle).filter(
                NewsArticle.company_id == company_id,
                NewsArticle.title == title,
                NewsArticle.published_at == published_at
            ).order_by(NewsArticle.created_at).all()

            # 첫 번째만 남기고 나머지 삭제
            for article in articles[1:]:
                session.delete(article)
                total_removed += 1

            print(f"  - Company {company_id}, 제목: {title[:50]}... ({count-1}개 제거)")

        session.commit()
        print(f"\n[완료] 총 {total_removed}개의 중복 뉴스 제거 완료!")

        # 최종 통계
        remaining = session.query(func.count(NewsArticle.id)).scalar()
        print(f"[통계] 남은 뉴스 개수: {remaining}개")

    except Exception as e:
        session.rollback()
        print(f"[오류] 오류 발생: {e}")
    finally:
        session.close()
        db.close()


if __name__ == "__main__":
    print("=== 중복 뉴스 제거 시작 ===\n")
    remove_duplicate_news()
    print("\n=== 완료 ===")
