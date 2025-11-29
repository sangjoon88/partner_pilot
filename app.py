import streamlit as st
import pandas as pd
from datetime import datetime
import plotly.graph_objects as go
from dotenv import load_dotenv

from database import DatabaseManager, Company, Analysis
from services import StockFetcher, AIAnalyzer
from services.news_fetcher_google import GoogleNewsFetcher
from utils import format_currency, format_date, get_risk_color, get_risk_emoji, get_sentiment_emoji, get_trend_emoji

# 환경 변수 로드
load_dotenv()

# 스케줄러 임포트 및 시작
try:
    from scheduler import AnalysisScheduler

    # 스케줄러가 이미 실행 중인지 확인
    if 'scheduler' not in st.session_state:
        scheduler = AnalysisScheduler()
        scheduler.start(interval_hours=3)  # 3시간마다 실행
        st.session_state.scheduler = scheduler
except Exception as e:
    print(f"[Warning] 스케줄러 시작 실패: {e}")

# 페이지 설정
st.set_page_config(
    page_title="제휴 업체 모니터링 시스템",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 스타일
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        margin-bottom: 1rem;
    }
    .metric-card {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #f0f2f6;
        margin-bottom: 1rem;
    }
    .risk-badge {
        padding: 0.3rem 0.8rem;
        border-radius: 0.3rem;
        font-weight: bold;
        color: white;
    }
</style>
""", unsafe_allow_html=True)


# 세션 초기화
@st.cache_resource
def init_services():
    """서비스 초기화"""
    db = DatabaseManager()
    news_fetcher = GoogleNewsFetcher()  # 무료 Google News 사용
    stock_fetcher = StockFetcher()
    try:
        ai_analyzer = AIAnalyzer()
    except ValueError as e:
        st.error(f"⚠️ Claude API 초기화 실패: {e}")
        ai_analyzer = None

    return db, news_fetcher, stock_fetcher, ai_analyzer


db, news_fetcher, stock_fetcher, ai_analyzer = init_services()


def main():
    """메인 함수"""
    st.markdown('<div class="main-header">🏢 제휴 업체 모니터링 시스템</div>', unsafe_allow_html=True)

    # 사이드바
    with st.sidebar:
        st.header("📋 제휴 업체 관리")

        # 새 업체 추가
        with st.expander("➕ 새 업체 추가"):
            add_company_form()

        st.divider()

        # 업체 목록
        companies = db.get_all_companies()
        if companies:
            st.subheader("업체 목록")

            # 현재 선택된 업체 인덱스 가져오기
            if 'selected_company_id' not in st.session_state:
                st.session_state.selected_company_id = companies[0].id if companies else None

            # 선택된 업체 찾기
            selected_index = 0
            for i, comp in enumerate(companies):
                if comp.id == st.session_state.selected_company_id:
                    selected_index = i
                    break

            # selectbox 변경 시 호출되는 콜백
            def on_company_change():
                selected = st.session_state.company_selector
                if selected:
                    st.session_state.selected_company_id = selected.id
                    st.session_state.current_page = 'detail'

            selected_company = st.selectbox(
                "업체 선택",
                options=companies,
                index=selected_index,
                format_func=lambda x: x.name,
                key="company_selector",
                on_change=on_company_change
            )

            # 삭제 버튼
            if selected_company:
                col1, col2 = st.columns([3, 1])
                with col2:
                    if st.button("🗑️", key="delete_btn", help="업체 삭제", use_container_width=True):
                        if st.session_state.get('confirm_delete') != selected_company.id:
                            st.session_state.confirm_delete = selected_company.id
                            st.rerun()

                # 삭제 확인
                if st.session_state.get('confirm_delete') == selected_company.id:
                    st.warning(f"⚠️ '{selected_company.name}' 업체를 정말 삭제하시겠습니까?")
                    st.caption("모든 관련 데이터(뉴스, 주가, 분석)가 함께 삭제됩니다.")
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✅ 예", use_container_width=True):
                            db.delete_company(selected_company.id, permanent=True)
                            st.session_state.confirm_delete = None
                            st.session_state.current_page = 'dashboard'
                            st.success(f"'{selected_company.name}' 업체가 완전히 삭제되었습니다.")
                            st.rerun()
                    with col2:
                        if st.button("❌ 아니오", use_container_width=True):
                            st.session_state.confirm_delete = None
                            st.rerun()
        else:
            st.info("등록된 업체가 없습니다.")
            selected_company = None

    # 메인 컨텐츠 - 페이지 전환
    # session_state로 현재 페이지 관리
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 'dashboard'

    if st.session_state.current_page == 'dashboard':
        show_dashboard()
    elif st.session_state.current_page == 'detail':
        # 선택된 업체 ID로 업체 정보 가져오기
        if 'selected_company_id' in st.session_state and st.session_state.selected_company_id:
            detail_company = db.get_company_by_id(st.session_state.selected_company_id)
            if detail_company:
                show_company_details(detail_company)
            else:
                st.error("업체 정보를 찾을 수 없습니다.")
                st.session_state.current_page = 'dashboard'
                st.rerun()
        else:
            st.session_state.current_page = 'dashboard'
            st.rerun()


def add_company_form():
    """업체 추가 폼"""
    with st.form("add_company_form"):
        name = st.text_input("회사명 *", placeholder="예: 삼성전자")
        stock_code = st.text_input("주식 코드 (선택)", placeholder="예: 005930 또는 005930.KQ")

        st.caption("💡 주식 코드가 없으면 뉴스 중심으로 분석합니다.")

        submitted = st.form_submit_button("➕ 추가", use_container_width=True)

        if submitted:
            if not name:
                st.error("회사명은 필수입니다.")
            else:
                try:
                    # 주식 코드 형식 확인
                    if stock_code and not stock_code.endswith(('.KS', '.KQ')):
                        stock_code = f"{stock_code}.KS"

                    db.add_company(
                        name=name,
                        stock_code=stock_code if stock_code else None
                    )
                    st.success(f"✅ {name} 업체가 추가되었습니다!")
                    st.rerun()
                except Exception as e:
                    st.error(f"오류: {e}")


def show_dashboard():
    """전체 대시보드 - 신호등 UI"""
    st.header("📊 제휴 업체 모니터링 대시보드")

    companies = db.get_all_companies()

    if not companies:
        st.info("📋 등록된 업체가 없습니다. 사이드바에서 업체를 추가하세요.")
        st.markdown("""
        ### 시작하기
        1. 사이드바에서 **➕ 새 업체 추가** 클릭
        2. 회사명 입력 (필수)
        3. 주식 코드 입력 (선택 - 상장 기업만)
        4. 추가 후 **분석 실행** 버튼 클릭
        """)
        return

    # 업체 목록을 맨 위로
    st.subheader("📋 전체 업체 목록")

    # 3열 그리드로 카드 배치
    cols_per_row = 3
    for i in range(0, len(companies), cols_per_row):
        cols = st.columns(cols_per_row)

        for j, company in enumerate(companies[i:i+cols_per_row]):
            with cols[j]:
                show_company_card(company)

    st.divider()

    # 전체 통계
    total_companies = len(companies)
    analyzed_companies = sum(1 for c in companies if db.get_latest_analysis(c.id))
    not_analyzed = total_companies - analyzed_companies

    st.subheader("📊 통계 현황")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📈 전체 업체", total_companies)
    with col2:
        st.metric("✅ 분석 완료", analyzed_companies)
    with col3:
        st.metric("⏳ 미분석", not_analyzed)

    st.divider()

    # 위험도별 통계
    st.subheader("🚦 위험도 현황")

    col1, col2, col3, col4 = st.columns(4)

    risk_stats = {'low': 0, 'medium': 0, 'high': 0, 'critical': 0}

    for company in companies:
        latest_analysis = db.get_latest_analysis(company.id)
        if latest_analysis:
            risk_level = latest_analysis.risk_level.lower()
            risk_stats[risk_level] = risk_stats.get(risk_level, 0) + 1

    with col1:
        st.metric("🟢 안전", risk_stats['low'])
    with col2:
        st.metric("🟡 주의", risk_stats['medium'])
    with col3:
        st.metric("🟠 위험", risk_stats['high'])
    with col4:
        st.metric("🔴 심각", risk_stats['critical'])


def show_company_card(company: Company):
    """업체 카드 표시 (신호등) - HTML 없이 Streamlit 컴포넌트 사용"""
    latest_analysis = db.get_latest_analysis(company.id)

    # 위험도에 따른 신호등 색상
    if latest_analysis:
        risk_level = latest_analysis.risk_level.lower()
        risk_color = get_risk_color(risk_level)

        # 신호등 이모지
        traffic_light = {
            'low': '🟢',
            'medium': '🟡',
            'high': '🟠',
            'critical': '🔴'
        }.get(risk_level, '⚪')

        risk_text = {
            'low': '안전',
            'medium': '주의',
            'high': '위험',
            'critical': '심각'
        }.get(risk_level, '미상')

        summary = latest_analysis.summary[:60] + '...' if len(latest_analysis.summary) > 60 else latest_analysis.summary
        analysis_date = format_date(latest_analysis.analysis_date, '%m/%d %H:%M')
        confidence = f"{latest_analysis.confidence_score:.0f}%"
    else:
        risk_color = '#999999'
        traffic_light = '⚪'
        risk_text = '미분석'
        summary = '분석이 필요합니다'
        analysis_date = '-'
        confidence = '-'

    # 주가 여부 표시
    has_stock = '📈' if company.stock_code else '📰'

    # 카드 컨테이너 - HTML 없이 순수 Streamlit
    with st.container():
        # 상단: 회사명과 신호등
        col1, col2 = st.columns([5, 1])
        with col1:
            st.markdown(f"### {has_stock} {company.name}")
        with col2:
            st.markdown(f"<div style='font-size: 2.5rem;'>{traffic_light}</div>", unsafe_allow_html=True)

        # 위험도 표시
        st.markdown(f"**{traffic_light} {risk_text}**")

        # 요약
        st.caption(summary)

        # 정보
        col1, col2 = st.columns(2)
        with col1:
            st.caption(f"📅 {analysis_date}")
        with col2:
            st.caption(f"🎯 {confidence}")

        # 상세보기 버튼
        if st.button("📊 상세보기", key=f"detail_{company.id}", use_container_width=True):
            st.session_state.selected_company_id = company.id
            st.session_state.current_page = 'detail'
            st.rerun()

        st.divider()


def show_company_details(company: Company):
    """업체 상세 정보"""
    # 홈 버튼
    col1, col2 = st.columns([1, 5])
    with col1:
        if st.button("🏠 홈", use_container_width=True):
            st.session_state.current_page = 'dashboard'
            st.rerun()

    st.header(f"🏢 {company.name}")

    # 기본 정보
    col1, col2 = st.columns(2)
    with col1:
        st.metric("주식 코드", company.stock_code if company.stock_code else "비상장")
    with col2:
        st.metric("등록일", format_date(company.created_at, '%Y-%m-%d'))

    st.divider()

    # 분석 실행 버튼
    if st.button("🔄 분석 실행", type="primary", use_container_width=True):
        run_analysis(company)

    st.divider()

    # 탭
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 AI 분석", "📰 뉴스", "📈 주가", "📜 분석 이력", "⚙️ 설정"])

    with tab1:
        show_latest_analysis(company)

    with tab2:
        show_news(company)

    with tab3:
        show_stock_chart(company)

    with tab4:
        show_analysis_history(company)

    with tab5:
        show_company_settings(company)


def run_analysis(company: Company):
    """분석 실행"""
    with st.spinner(f"{company.name} 분석 중..."):
        try:
            # 1. 뉴스 수집
            st.info("📰 뉴스 데이터 수집 중...")
            news_data = news_fetcher.fetch_company_news(company.name, days=7, max_results=10)

            # DB에 저장
            for news in news_data:
                try:
                    db.add_news_article(
                        company_id=company.id,
                        title=news['title'],
                        content=news.get('content'),
                        url=news.get('url'),
                        source=news.get('source'),
                        published_at=news.get('published_at')
                    )
                except:
                    pass  # 중복 등 무시

            # 2. 주가 수집
            if company.stock_code:
                st.info("📈 주가 데이터 수집 중...")
                stock_data = stock_fetcher.fetch_stock_data(company.stock_code, days=30)

                # DB에 저장
                for stock in stock_data:
                    try:
                        db.add_stock_price(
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
                        pass  # 중복 등 무시

                # 추세 및 변동성 계산
                stock_trend = stock_fetcher.calculate_trend(stock_data)
                volatility = stock_fetcher.get_volatility(stock_data)
            else:
                stock_data = []
                stock_trend = 'stable'
                volatility = 0.0
                st.info("ℹ️ 비상장 기업 또는 주가 정보가 없습니다. 뉴스 중심으로 분석합니다.")

            # 3. AI 분석
            if ai_analyzer:
                st.info("🤖 AI 분석 중...")
                analysis_result = ai_analyzer.analyze_company(
                    company_name=company.name,
                    news_data=news_data,
                    stock_data=stock_data,
                    stock_trend=stock_trend,
                    volatility=volatility
                )

                # DB에 저장
                db.add_analysis(
                    company_id=company.id,
                    risk_level=analysis_result['risk_level'],
                    summary=analysis_result['summary'],
                    details=analysis_result.get('details'),
                    recommendations=analysis_result.get('recommendations'),
                    news_sentiment=analysis_result.get('news_sentiment'),
                    stock_trend=stock_trend,
                    confidence_score=analysis_result.get('confidence_score')
                )

                st.success("✅ 분석이 완료되었습니다!")
                st.rerun()
            else:
                st.error("❌ AI 분석기가 초기화되지 않았습니다. API 키를 확인하세요.")

        except Exception as e:
            st.error(f"분석 중 오류 발생: {e}")


def show_latest_analysis(company: Company):
    """최신 분석 결과 표시"""
    latest_analysis = db.get_latest_analysis(company.id)

    if not latest_analysis:
        st.info("분석 결과가 없습니다. '분석 실행' 버튼을 클릭하세요.")
        return

    # 위험도
    risk_color = get_risk_color(latest_analysis.risk_level)
    risk_emoji = get_risk_emoji(latest_analysis.risk_level)

    st.markdown(f"""
    <div style="background-color: {risk_color}; padding: 1rem; border-radius: 0.5rem; color: white; text-align: center;">
        <h2>{risk_emoji} 위험도: {latest_analysis.risk_level.upper()}</h2>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # 메트릭
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("뉴스 감정", f"{get_sentiment_emoji(latest_analysis.news_sentiment)} {latest_analysis.news_sentiment}")
    with col2:
        st.metric("주가 추세", f"{get_trend_emoji(latest_analysis.stock_trend)} {latest_analysis.stock_trend}")
    with col3:
        st.metric("신뢰도", f"{latest_analysis.confidence_score:.0f}%")

    st.divider()

    # 요약
    st.subheader("📋 분석 요약")
    st.write(latest_analysis.summary)

    # 상세 내용
    if latest_analysis.details:
        with st.expander("📄 상세 분석"):
            st.write(latest_analysis.details)

    # 권장사항
    if latest_analysis.recommendations:
        st.subheader("💡 권장사항")
        st.info(latest_analysis.recommendations)

    # 분석 일시
    st.caption(f"분석 일시: {format_date(latest_analysis.analysis_date)}")


def show_news(company: Company):
    """뉴스 표시"""
    news_articles = db.get_company_news(company.id, days=30)

    if not news_articles:
        st.info("뉴스가 없습니다.")
        return

    st.subheader(f"📰 최근 뉴스 ({len(news_articles)}건)")

    for news in news_articles:
        with st.container():
            col1, col2 = st.columns([5, 1])
            with col1:
                st.markdown(f"**{news.title}**")
                if news.content:
                    st.caption(news.content[:200] + ('...' if len(news.content) > 200 else ''))
            with col2:
                st.caption(format_date(news.published_at, '%Y-%m-%d'))
                if news.sentiment:
                    st.caption(f"{get_sentiment_emoji(news.sentiment)} {news.sentiment}")

            if news.url:
                st.markdown(f"[기사 보기]({news.url})")

            st.divider()


def show_stock_chart(company: Company):
    """주가 차트 표시"""
    if not company.stock_code:
        st.info("📰 **뉴스 중심 분석 업체**\n\n이 업체는 비상장 기업이거나 주가 정보가 없어 뉴스 데이터를 중심으로 분석합니다.")
        return

    stock_prices = db.get_company_stock_prices(company.id, days=90)

    if not stock_prices:
        st.info("주가 데이터가 아직 수집되지 않았습니다. '분석 실행' 버튼을 클릭하세요.")
        return

    # 데이터프레임 생성
    df = pd.DataFrame([{
        'date': sp.date,
        'open': sp.open_price,
        'high': sp.high_price,
        'low': sp.low_price,
        'close': sp.close_price,
        'volume': sp.volume
    } for sp in stock_prices])

    df = df.sort_values('date')

    # 캔들스틱 차트
    fig = go.Figure(data=[go.Candlestick(
        x=df['date'],
        open=df['open'],
        high=df['high'],
        low=df['low'],
        close=df['close'],
        name='주가'
    )])

    fig.update_layout(
        title=f"{company.name} 주가 추이",
        yaxis_title="가격 (원)",
        xaxis_title="날짜",
        height=500,
        template="plotly_white"
    )

    st.plotly_chart(fig, use_container_width=True)

    # 최신 주가 정보
    latest = stock_prices[0]
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("현재가", format_currency(latest.close_price))
    with col2:
        st.metric("변동률", f"{latest.change_rate:+.2f}%")
    with col3:
        st.metric("거래량", f"{latest.volume:,}")
    with col4:
        st.metric("날짜", format_date(latest.date, '%Y-%m-%d'))


def show_analysis_history(company: Company):
    """분석 이력 표시"""
    analyses = db.get_company_analyses(company.id, limit=20)

    if not analyses:
        st.info("분석 이력이 없습니다.")
        return

    st.subheader(f"📜 분석 이력 ({len(analyses)}건)")

    for analysis in analyses:
        with st.expander(f"{get_risk_emoji(analysis.risk_level)} {format_date(analysis.analysis_date)} - {analysis.risk_level.upper()}"):
            st.write(f"**요약:** {analysis.summary}")
            if analysis.details:
                st.write(f"**상세:** {analysis.details}")
            if analysis.recommendations:
                st.write(f"**권장사항:** {analysis.recommendations}")

            col1, col2, col3 = st.columns(3)
            with col1:
                st.caption(f"뉴스 감정: {analysis.news_sentiment}")
            with col2:
                st.caption(f"주가 추세: {analysis.stock_trend}")
            with col3:
                st.caption(f"신뢰도: {analysis.confidence_score:.0f}%")


def show_company_settings(company: Company):
    """업체 설정 및 삭제"""
    st.subheader("⚙️ 업체 설정")

    # 업체 정보 수정
    with st.expander("✏️ 업체 정보 수정"):
        with st.form("edit_company_form"):
            name = st.text_input("회사명", value=company.name)
            stock_code = st.text_input("주식 코드 (선택)", value=company.stock_code if company.stock_code else "")

            submitted = st.form_submit_button("💾 저장", use_container_width=True)

            if submitted:
                try:
                    db.update_company(
                        company.id,
                        name=name if name else company.name,
                        stock_code=stock_code if stock_code else None
                    )
                    st.success("✅ 업체 정보가 수정되었습니다!")
                    st.rerun()
                except Exception as e:
                    st.error(f"오류: {e}")

    st.divider()

    # 업체 삭제
    st.subheader("🗑️ 업체 삭제")
    st.warning("⚠️ 업체를 삭제하면 관련된 모든 뉴스, 주가, 분석 데이터가 함께 삭제됩니다.")

    if st.button("🗑️ 업체 삭제", type="secondary", use_container_width=True):
        st.session_state.confirm_delete_detail = company.id

    # 삭제 확인
    if st.session_state.get('confirm_delete_detail') == company.id:
        st.error(f"⚠️ 정말로 '{company.name}' 업체를 삭제하시겠습니까?")
        st.caption("이 작업은 되돌릴 수 없습니다.")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ 예, 삭제합니다", use_container_width=True):
                db.delete_company(company.id, permanent=True)
                st.session_state.confirm_delete_detail = None
                st.success(f"✅ '{company.name}' 업체가 완전히 삭제되었습니다.")
                st.rerun()
        with col2:
            if st.button("❌ 취소", use_container_width=True):
                st.session_state.confirm_delete_detail = None
                st.rerun()


if __name__ == "__main__":
    main()
