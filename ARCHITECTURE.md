# 시스템 아키텍처 문서

## 목차
1. [시스템 개요](#시스템-개요)
2. [아키텍처 구조](#아키텍처-구조)
3. [데이터 흐름](#데이터-흐름)
4. [주요 컴포넌트 상세](#주요-컴포넌트-상세)
5. [데이터베이스 스키마](#데이터베이스-스키마)
6. [핵심 알고리즘](#핵심-알고리즘)

---

## 시스템 개요

**제휴 업체 모니터링 시스템**은 제휴 업체들의 뉴스와 주가 데이터를 자동으로 수집하고, AI를 활용하여 리스크를 분석하는 웹 애플리케이션입니다.

### 주요 기능
- 제휴 업체 관리 (등록/수정/삭제)
- 뉴스 자동 수집 (Google News RSS)
- 주가 데이터 수집 (yfinance)
- AI 기반 리스크 분석 (Claude API)
- 3시간 주기 자동 분석 스케줄러
- 대시보드 시각화 (신호등 UI)

### 기술 스택
- **Frontend**: Streamlit
- **Backend**: Python 3.x
- **Database**: SQLite + SQLAlchemy ORM
- **AI**: Anthropic Claude API (Haiku)
- **Data Sources**: Google News RSS, yfinance
- **Scheduler**: APScheduler

---

## 아키텍처 구조

```
┌─────────────────────────────────────────────────────────────────┐
│                     app.py (Streamlit UI)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │  Dashboard   │  │ Company Page │  │  Analysis Triggers   │  │
│  │ (신호등 UI)   │  │  (상세정보)   │  │   (분석 실행 버튼)   │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└────────────┬────────────────────────────────┬───────────────────┘
             │                                │
             ▼                                ▼
    ┌────────────────────┐          ┌──────────────────────┐
    │   scheduler.py     │          │  database/           │
    │  ┌──────────────┐  │          │  ┌────────────────┐  │
    │  │APScheduler   │  │          │  │ DatabaseManager│  │
    │  │(3시간 주기)   │  │          │  │   (SQLAlchemy) │  │
    │  └──────────────┘  │          │  └────────────────┘  │
    │  - 일괄 분석 실행  │          │  - CRUD Operations  │
    │  - 모든 업체 순회  │          │  - 중복 체크        │
    └─────────┬──────────┘          └──────────┬───────────┘
              │                                │
              ▼                                ▼
┌──────────────────────────────────────────────────────────────────┐
│                      Services Layer                              │
│  ┌─────────────────────┐  ┌────────────────┐  ┌──────────────┐  │
│  │ GoogleNewsFetcher   │  │ StockFetcher   │  │ AIAnalyzer   │  │
│  │ ┌─────────────────┐ │  │ ┌────────────┐ │  │ ┌──────────┐ │  │
│  │ │ Google News RSS │ │  │ │  yfinance  │ │  │ │ Claude   │ │  │
│  │ │ - feedparser    │ │  │ │  - 주가수집 │ │  │ │ API      │ │  │
│  │ │ - 뉴스 수집     │ │  │ │  - 추세분석 │ │  │ │ - 리스크 │ │  │
│  │ │ - HTML 정제     │ │  │ │  - 변동성   │ │  │ │   분석   │ │  │
│  │ └─────────────────┘ │  │ └────────────┘ │  │ └──────────┘ │  │
│  └─────────────────────┘  └────────────────┘  └──────────────┘  │
└──────────────────────────────────────────────────────────────────┘
              │                      │                  │
              ▼                      ▼                  ▼
         ┌─────────────────────────────────────────────────┐
         │           SQLite Database (partner_companies.db)│
         │  ┌────────┐  ┌──────────┐  ┌──────┐  ┌───────┐ │
         │  │Company │  │NewsArticle│  │Stock │  │Analysis│ │
         │  └────────┘  └──────────┘  └──────┘  └───────┘ │
         └─────────────────────────────────────────────────┘
```

---

## 데이터 흐름

### 1. 앱 시작 단계

**파일**: `app.py:1-76`

```python
# 1. 환경 변수 로드
load_dotenv()

# 2. 스케줄러 자동 시작
if 'scheduler' not in st.session_state:
    scheduler = AnalysisScheduler()
    scheduler.start(interval_hours=3)  # 즉시 실행 + 3시간마다
    st.session_state.scheduler = scheduler

# 3. 서비스 초기화 (싱글톤)
@st.cache_resource
def init_services():
    db = DatabaseManager()
    news_fetcher = GoogleNewsFetcher()
    stock_fetcher = StockFetcher()
    ai_analyzer = AIAnalyzer()
    return db, news_fetcher, stock_fetcher, ai_analyzer
```

**동작:**
- Streamlit 세션 상태에 스케줄러 저장 (중복 실행 방지)
- `@st.cache_resource`로 서비스 인스턴스 재사용
- 앱 시작 즉시 전체 업체 1회 분석 실행

---

### 2. 업체 등록 프로세스

**파일**: `app.py:174-200`

```python
# 사용자 입력
name = "삼성전자"
stock_code = "005930"  # 또는 None

# 주식 코드 자동 보정
if stock_code and not stock_code.endswith(('.KS', '.KQ')):
    stock_code = f"{stock_code}.KS"  # 기본: 코스피

# DB 저장
db.add_company(
    name=name,
    stock_code=stock_code if stock_code else None
)
```

**DatabaseManager.add_company()** (`database/db_manager.py:34-48`):
```python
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
```

**결과**: `companies` 테이블에 새 레코드 생성

---

### 3. 분석 실행 (핵심 로직)

#### 트리거 방법:
1. **수동**: UI에서 "분석 실행" 버튼 클릭 (`app.py:364`)
2. **자동**: 스케줄러가 3시간마다 모든 업체 일괄 분석 (`scheduler.py:160-177`)

---

#### 3-1. 뉴스 수집 단계

**호출 체인**:
```
app.py:run_analysis()
  ↓
news_fetcher.fetch_company_news(company.name, days=7, max_results=10)
  ↓
Google News RSS API 호출
  ↓
feedparser로 XML 파싱
  ↓
db.add_news_article() (중복 체크)
  ↓
SQLite 저장
```

**GoogleNewsFetcher.fetch_company_news()** (`services/news_fetcher_google.py:15-64`):

```python
# 1. Google News RSS URL 생성
params = {
    'q': f'{company_name} when:{days}d',  # 예: "삼성전자 when:7d"
    'hl': 'ko',  # 한국어
    'gl': 'KR',  # 한국
    'ceid': 'KR:ko'
}
url = f"https://news.google.com/rss/search?{urlencode(params)}"

# 2. RSS 피드 파싱
feed = feedparser.parse(url)

# 3. 뉴스 추출
for entry in feed.entries[:max_results]:
    # 제목에서 출처 분리 ("제목 - 출처" 형식)
    title = entry.get('title', '')
    source = '뉴스'
    if ' - ' in title:
        title_parts = title.rsplit(' - ', 1)
        title = title_parts[0]
        source = title_parts[1]

    news_list.append({
        'title': title,
        'content': self._clean_html(entry.get('summary', '')),
        'url': entry.get('link', ''),
        'source': source,
        'published_at': self._parse_date(entry.get('published', ''))
    })
```

**중복 방지 로직** (`database/db_manager.py:133-176`):

```python
def add_news_article(self, company_id, title, content, url, ...):
    # URL이 있는 경우: URL 기반 중복 체크
    if url:
        existing = session.query(NewsArticle).filter(
            NewsArticle.company_id == company_id,
            NewsArticle.url == url
        ).first()
        if existing:
            return existing  # 이미 존재하면 기존 레코드 반환

    # URL이 없는 경우: 제목+발행일 기반 중복 체크
    else:
        existing = session.query(NewsArticle).filter(
            NewsArticle.company_id == company_id,
            NewsArticle.title == title,
            NewsArticle.published_at == published_at
        ).first()
        if existing:
            return existing

    # 중복이 없으면 새로 저장
    article = NewsArticle(...)
    session.add(article)
    session.commit()
    return article
```

**왜 중복이 발생했나?**
- **이전 코드**: 중복 체크 없이 무조건 `session.add()` → 스케줄러가 3시간마다 같은 뉴스 반복 저장
- **수정 후**: URL 또는 (제목+발행일) 기준 유니크 체크 → 같은 뉴스 발견 시 `return existing`

---

#### 3-2. 주가 수집 단계

**StockFetcher.fetch_stock_data()** (`services/stock_fetcher.py:13-69`):

```python
# 1. 주식 코드 형식 확인
if not stock_code.endswith(('.KS', '.KQ')):
    stock_code = f"{stock_code}.KS"  # 코스피 기본

# 2. yfinance로 데이터 수집
ticker = yf.Ticker(stock_code)
end_date = datetime.now()
start_date = end_date - timedelta(days=days)
hist = ticker.history(start=start_date, end=end_date)

# 3. 데이터 변환
stock_data = []
for date, row in hist.iterrows():
    # 전일 대비 변동률 계산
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
```

**추세 분석** (`services/stock_fetcher.py:86-117`):
```python
def calculate_trend(self, stock_data, period=7):
    recent_data = stock_data[-period:]  # 최근 7일
    start_price = recent_data[0]['close_price']
    end_price = recent_data[-1]['close_price']
    change_percent = ((end_price - start_price) / start_price) * 100

    if change_percent > 3:
        return 'up'      # 3% 이상 상승
    elif change_percent < -3:
        return 'down'    # 3% 이상 하락
    else:
        return 'stable'  # 안정
```

**변동성 계산** (`services/stock_fetcher.py:119-140`):
```python
def get_volatility(self, stock_data):
    prices = [data['close_price'] for data in stock_data]
    df = pd.DataFrame({'price': prices})
    returns = df['price'].pct_change().dropna()  # 일일 수익률
    volatility = returns.std() * 100  # 표준편차 → 백분율
    return round(volatility, 2)
```

---

#### 3-3. AI 분석 단계 (Claude API)

**AIAnalyzer.analyze_company()** (`services/ai_analyzer.py:22-73`):

**1) 프롬프트 생성**:
```python
# 뉴스 요약 (최대 5개)
news_summary = []
for i, news in enumerate(news_data[:5], 1):
    date_str = news['published_at'].strftime('%Y-%m-%d')
    news_summary.append(
        f"{i}. [{date_str}] {news['title']}\n   {news.get('content', '')[:100]}"
    )

# 주가 요약
if stock_data:
    latest = stock_data[-1]
    oldest = stock_data[0]
    stock_summary = f"""
    - 기간: {oldest['date']} ~ {latest['date']}
    - 시작가: {oldest['close_price']:,.0f}원 → 현재가: {latest['close_price']:,.0f}원
    - 변동률: {latest.get('change_rate', 0):.2f}%
    - 추세: {stock_trend} (상승세/하락세/안정세)
    - 변동성: {volatility:.2f}%
    """

# 프롬프트 구성
prompt = f"""당신은 제휴 업체 리스크 분석 전문가입니다.

**회사명**: {company_name}
**뉴스 데이터 (최근 {len(news_data)}건)**:
{news_summary}

**주가 데이터**:
{stock_summary}

다음 형식으로 JSON 응답을 생성해주세요:
{{
    "risk_level": "low | medium | high | critical",
    "summary": "전체 상황을 2-3문장으로 요약",
    "details": "구체적인 분석 내용",
    "recommendations": "제휴 관리 담당자를 위한 권장사항",
    "news_sentiment": "positive | negative | neutral",
    "confidence_score": 0-100 사이의 숫자
}}

**위험도 판단 기준**:
- critical: 심각한 부정적 뉴스 + 급격한 주가 하락
- high: 부정적 뉴스 또는 주가 하락세
- medium: 일부 우려사항 존재하나 안정적
- low: 긍정적이거나 안정적인 상태
"""
```

**2) Claude API 호출**:
```python
response = self.client.messages.create(
    model="claude-3-haiku-20240307",  # 빠르고 저렴한 모델
    max_tokens=2000,
    temperature=0.3,  # 일관성 있는 분석
    messages=[{"role": "user", "content": prompt}]
)

analysis_text = response.content[0].text
```

**3) JSON 응답 파싱**:
```python
def _parse_analysis_response(self, response_text):
    # JSON 코드 블록 추출
    if '```json' in response_text:
        json_start = response_text.find('```json') + 7
        json_end = response_text.find('```', json_start)
        json_text = response_text[json_start:json_end].strip()
    else:
        json_text = response_text.strip()

    result = json.loads(json_text)

    # 필수 필드 검증 및 기본값 설정
    required_fields = ['risk_level', 'summary', 'details',
                      'recommendations', 'news_sentiment', 'confidence_score']
    for field in required_fields:
        if field not in result:
            result[field] = self._get_default_value(field)

    return result
```

**4) DB 저장**:
```python
# app.py:452-461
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
```

---

### 4. 자동 스케줄러

**AnalysisScheduler** (`scheduler.py:21-183`):

**초기화**:
```python
def __init__(self):
    self.db = DatabaseManager()
    self.news_fetcher = GoogleNewsFetcher()
    self.stock_fetcher = StockFetcher()
    self.ai_analyzer = AIAnalyzer()
    self.scheduler = BackgroundScheduler()
```

**시작**:
```python
def start(self, interval_hours=3):
    # 1. 즉시 한 번 실행
    self.run_batch_analysis()

    # 2. 주기적 실행 스케줄 등록
    self.scheduler.add_job(
        func=self.run_batch_analysis,
        trigger=IntervalTrigger(hours=interval_hours),
        id='batch_analysis',
        name=f'업체 자동 분석 ({interval_hours}시간 주기)',
        replace_existing=True
    )

    self.scheduler.start()
```

**일괄 분석**:
```python
def run_batch_analysis(self):
    companies = self.db.get_all_companies()

    for i, company in enumerate(companies, 1):
        print(f"[{i}/{len(companies)}] {company.name} 분석 중...")
        self.analyze_company(company.id)

        # API 레이트 리밋 고려
        if i < len(companies):
            time.sleep(2)
```

**개별 업체 분석**:
```python
def analyze_company(self, company_id):
    company = self.db.get_company_by_id(company_id)

    # 1. 뉴스 수집 → DB 저장 (중복 체크)
    news_data = self.news_fetcher.fetch_company_news(company.name, days=7, max_results=10)
    for news in news_data:
        try:
            self.db.add_news_article(...)
        except:
            pass

    # 2. 주가 수집 → DB 저장
    if company.stock_code:
        stock_data = self.stock_fetcher.fetch_stock_data(company.stock_code, days=30)
        for stock in stock_data:
            try:
                self.db.add_stock_price(...)
            except:
                pass

    # 3. AI 분석 → DB 저장
    if self.ai_analyzer and news_data:
        analysis_result = self.ai_analyzer.analyze_company(...)
        self.db.add_analysis(...)
```

---

### 5. UI 표시

#### 대시보드 (신호등 UI)

**show_company_card()** (`app.py:274-340`):

```python
latest_analysis = db.get_latest_analysis(company.id)

# 위험도 → 신호등 색상 매핑
traffic_light = {
    'low': '🟢',      # 안전
    'medium': '🟡',   # 주의
    'high': '🟠',     # 위험
    'critical': '🔴'  # 심각
}.get(risk_level, '⚪')

# 카드 렌더링
st.markdown(f"### {has_stock} {company.name}")
st.markdown(f"**{traffic_light} {risk_text}**")
st.caption(summary[:60] + '...')
st.caption(f"📅 {analysis_date}")
st.caption(f"🎯 {confidence}%")

# 상세보기 버튼
if st.button("📊 상세보기", key=f"detail_{company.id}"):
    st.session_state.selected_company_id = company.id
    st.session_state.current_page = 'detail'
    st.rerun()
```

#### 뉴스 표시

**show_news()** (`app.py:521-546`):

```python
news_articles = db.get_company_news(company.id, days=30)

for news in news_articles:
    st.markdown(f"**{news.title}**")
    if news.content:
        st.caption(news.content[:200] + '...')
    st.caption(f"📅 {format_date(news.published_at, '%Y-%m-%d')}")
    if news.sentiment:
        st.caption(f"{get_sentiment_emoji(news.sentiment)} {news.sentiment}")
    if news.url:
        st.markdown(f"[기사 보기]({news.url})")
```

**DatabaseManager.get_company_news()** (`database/db_manager.py:158-168`):
```python
def get_company_news(self, company_id, days=7):
    since_date = datetime.now() - timedelta(days=days)
    return session.query(NewsArticle).filter(
        NewsArticle.company_id == company_id,
        NewsArticle.published_at >= since_date
    ).order_by(desc(NewsArticle.published_at)).all()
```

#### 주가 차트

**show_stock_chart()** (`app.py:549-603`):

```python
stock_prices = db.get_company_stock_prices(company.id, days=90)

# DataFrame 변환
df = pd.DataFrame([{
    'date': sp.date,
    'open': sp.open_price,
    'high': sp.high_price,
    'low': sp.low_price,
    'close': sp.close_price,
    'volume': sp.volume
} for sp in stock_prices])

# Plotly 캔들스틱 차트
fig = go.Figure(data=[go.Candlestick(
    x=df['date'],
    open=df['open'],
    high=df['high'],
    low=df['low'],
    close=df['close'],
    name='주가'
)])

st.plotly_chart(fig, use_container_width=True)
```

---

## 주요 컴포넌트 상세

### 1. DatabaseManager (`database/db_manager.py`)

**역할**: SQLAlchemy ORM을 통한 DB CRUD 작업

**주요 메서드**:
```python
# 업체 관리
add_company(name, stock_code, industry, description)
get_all_companies(active_only=True)
get_company_by_id(company_id)
update_company(company_id, **kwargs)
delete_company(company_id, permanent=False)

# 뉴스 관리
add_news_article(company_id, title, content, url, source, published_at, sentiment)
get_company_news(company_id, days=7)

# 주가 관리
add_stock_price(company_id, date, open_price, close_price, ...)
get_company_stock_prices(company_id, days=30)
get_latest_stock_price(company_id)

# 분석 관리
add_analysis(company_id, risk_level, summary, details, ...)
get_latest_analysis(company_id)
get_company_analyses(company_id, limit=10)
get_high_risk_companies()
```

**세션 관리**:
```python
def get_session(self):
    return self.SessionLocal()

# 사용 패턴
session = self.get_session()
try:
    # DB 작업
    session.commit()
except:
    session.rollback()
finally:
    session.close()
```

---

### 2. GoogleNewsFetcher (`services/news_fetcher_google.py`)

**역할**: Google News RSS API를 통한 뉴스 수집

**핵심 메서드**:
```python
fetch_company_news(company_name, days=7, max_results=10)
```

**RSS URL 구조**:
```
https://news.google.com/rss/search?q=삼성전자+when:7d&hl=ko&gl=KR&ceid=KR:ko
```

**파싱 과정**:
1. `feedparser.parse(url)` → RSS XML 파싱
2. `entry.title` 에서 "제목 - 출처" 분리
3. `entry.summary` HTML 태그 제거 (`BeautifulSoup`)
4. `entry.published` RFC 2822 날짜 파싱

**대체 메서드**:
- `fetch_company_news_naver()`: 네이버 뉴스 크롤링 (API 키 불필요)
- `_get_fallback_news()`: 수집 실패 시 더미 데이터

---

### 3. StockFetcher (`services/stock_fetcher.py`)

**역할**: yfinance를 통한 주가 데이터 수집 및 분석

**핵심 메서드**:
```python
fetch_stock_data(stock_code, days=30)  # 주가 데이터 수집
calculate_trend(stock_data, period=7)  # 추세 분석
get_volatility(stock_data)             # 변동성 계산
get_stock_info(stock_code)             # 기업 정보 조회
```

**yfinance 사용**:
```python
ticker = yf.Ticker("005930.KS")
hist = ticker.history(start=start_date, end=end_date)

# hist 구조:
#              Open    High     Low   Close    Volume
# 2024-01-01  70000   71000   69000  70500  10000000
# 2024-01-02  70500   72000   70000  71500  12000000
```

**한국 주식 코드 형식**:
- 코스피: `{종목코드}.KS` (예: `005930.KS` - 삼성전자)
- 코스닥: `{종목코드}.KQ` (예: `035720.KQ` - 카카오)

---

### 4. AIAnalyzer (`services/ai_analyzer.py`)

**역할**: Claude API를 활용한 AI 리스크 분석

**초기화**:
```python
def __init__(self):
    api_key = os.getenv('ANTHROPIC_API_KEY')
    self.client = Anthropic(api_key=api_key)
    self.model = "claude-3-haiku-20240307"  # 빠르고 저렴
```

**분석 프롬프트 구조**:
```
당신은 제휴 업체 리스크 분석 전문가입니다.

[회사 정보]
[뉴스 요약 (최대 5건)]
[주가 데이터 (최근 5일)]

JSON 응답 형식:
{
    "risk_level": "low|medium|high|critical",
    "summary": "...",
    "details": "...",
    "recommendations": "...",
    "news_sentiment": "positive|negative|neutral",
    "confidence_score": 0-100
}

[위험도 판단 기준]
```

**API 호출 파라미터**:
- `model`: `claude-3-haiku-20240307` (빠른 응답, 저렴한 비용)
- `max_tokens`: 2000 (충분한 분석 내용)
- `temperature`: 0.3 (일관성 있는 판단)

**오류 처리**:
```python
try:
    response = self.client.messages.create(...)
    return self._parse_analysis_response(response.content[0].text)
except Exception as e:
    return self._get_fallback_analysis(company_name)
```

---

## 데이터베이스 스키마

### ERD (Entity Relationship Diagram)

```
┌─────────────────────────┐
│       Company           │
│─────────────────────────│
│ id (PK)                 │
│ name (UNIQUE)           │
│ stock_code (UNIQUE)     │
│ industry                │
│ description             │
│ is_active               │
│ created_at              │
│ updated_at              │
└────────┬────────────────┘
         │ 1
         │
         │ N (cascade delete)
         ├─────────────────────────────────┬─────────────────────────────┬
         │                                 │                             │
         ▼                                 ▼                             ▼
┌──────────────────┐           ┌──────────────────┐          ┌──────────────────┐
│  NewsArticle     │           │   StockPrice     │          │    Analysis      │
│──────────────────│           │──────────────────│          │──────────────────│
│ id (PK)          │           │ id (PK)          │          │ id (PK)          │
│ company_id (FK)  │           │ company_id (FK)  │          │ company_id (FK)  │
│ title            │           │ date             │          │ analysis_date    │
│ content          │           │ open_price       │          │ risk_level       │
│ url              │           │ close_price      │          │ summary          │
│ source           │           │ high_price       │          │ details          │
│ published_at     │           │ low_price        │          │ recommendations  │
│ sentiment        │           │ volume           │          │ news_sentiment   │
│ created_at       │           │ change_rate      │          │ stock_trend      │
└──────────────────┘           │ created_at       │          │ confidence_score │
                               └──────────────────┘          └──────────────────┘
```

### 테이블 상세

#### 1. companies

```sql
CREATE TABLE companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(200) NOT NULL UNIQUE,
    stock_code VARCHAR(20) UNIQUE,
    industry VARCHAR(100),
    description TEXT,
    is_active BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

**인덱스**:
- `name` (UNIQUE)
- `stock_code` (UNIQUE, NULLABLE)

#### 2. news_articles

```sql
CREATE TABLE news_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    title VARCHAR(500) NOT NULL,
    content TEXT,
    url VARCHAR(1000),
    source VARCHAR(100),
    published_at DATETIME,
    sentiment VARCHAR(20),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);
```

**중복 체크**:
- `(company_id, url)` - URL이 있는 경우
- `(company_id, title, published_at)` - URL이 없는 경우

#### 3. stock_prices

```sql
CREATE TABLE stock_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    date DATETIME NOT NULL,
    open_price FLOAT,
    close_price FLOAT,
    high_price FLOAT,
    low_price FLOAT,
    volume INTEGER,
    change_rate FLOAT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);
```

#### 4. analyses

```sql
CREATE TABLE analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    analysis_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    risk_level VARCHAR(20),
    summary TEXT,
    details TEXT,
    recommendations TEXT,
    news_sentiment VARCHAR(20),
    stock_trend VARCHAR(20),
    confidence_score FLOAT,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);
```

**risk_level 값**:
- `low`: 안전
- `medium`: 주의
- `high`: 위험
- `critical`: 심각

---

## 핵심 알고리즘

### 1. 중복 뉴스 방지 알고리즘

**문제**: 스케줄러가 3시간마다 실행되면서 같은 뉴스를 계속 저장

**해결**: 2단계 중복 체크

```python
def add_news_article(self, company_id, title, content, url, published_at, ...):
    session = self.get_session()

    # Step 1: URL 기반 중복 체크 (우선순위 높음)
    if url:
        existing = session.query(NewsArticle).filter(
            NewsArticle.company_id == company_id,
            NewsArticle.url == url
        ).first()

        if existing:
            return existing  # 중복 발견 → 기존 레코드 반환

    # Step 2: URL이 없는 경우 → 제목+발행일 기반 체크
    else:
        existing = session.query(NewsArticle).filter(
            NewsArticle.company_id == company_id,
            NewsArticle.title == title,
            NewsArticle.published_at == published_at
        ).first()

        if existing:
            return existing

    # Step 3: 중복이 없으면 새로 저장
    article = NewsArticle(...)
    session.add(article)
    session.commit()
    return article
```

**시간 복잡도**:
- URL 체크: O(1) - 인덱스 없으면 O(N)
- 제목+날짜 체크: O(1) - 복합 인덱스 필요

---

### 2. 주가 추세 분석 알고리즘

**목표**: 최근 N일간의 주가 움직임을 'up', 'down', 'stable'로 분류

```python
def calculate_trend(stock_data, period=7):
    # Step 1: 최근 period일 데이터 추출
    recent_data = stock_data[-period:]

    if len(recent_data) < 2:
        return 'stable'

    # Step 2: 시작가와 종가 비교
    start_price = recent_data[0]['close_price']
    end_price = recent_data[-1]['close_price']

    # Step 3: 변동률 계산
    change_percent = ((end_price - start_price) / start_price) * 100

    # Step 4: 임계값 기반 분류
    if change_percent > 3:
        return 'up'      # 3% 이상 상승
    elif change_percent < -3:
        return 'down'    # 3% 이상 하락
    else:
        return 'stable'  # -3% ~ 3% 범위
```

**임계값 설정 근거**:
- 3%: 일반적으로 의미 있는 주가 변동으로 간주
- 조정 가능: 변동성 높은 업종은 5%, 안정적인 업종은 2%

---

### 3. 변동성 계산 (표준편차)

**목표**: 주가의 일일 변동 폭을 수치화

```python
def get_volatility(stock_data):
    # Step 1: 종가 리스트 추출
    prices = [data['close_price'] for data in stock_data]

    # Step 2: 일일 수익률 계산
    df = pd.DataFrame({'price': prices})
    returns = df['price'].pct_change().dropna()
    # 예: [70000, 71000, 69000] → [1.43%, -2.82%]

    # Step 3: 표준편차 계산
    volatility = returns.std() * 100

    return round(volatility, 2)
```

**수식**:
```
일일 수익률 = (당일 종가 - 전일 종가) / 전일 종가
변동성 = std(일일 수익률) × 100
```

**해석**:
- 변동성 < 1%: 매우 안정적
- 1% ≤ 변동성 < 3%: 보통
- 변동성 ≥ 3%: 변동성 큼 (위험)

---

### 4. AI 프롬프트 엔지니어링

**목표**: Claude API가 일관된 JSON 응답을 반환하도록 유도

**전략**:

1. **역할 지정**:
   ```
   당신은 제휴 업체 리스크 분석 전문가입니다.
   ```

2. **명확한 입력 구조**:
   ```
   **회사명**: {company_name}
   **뉴스 데이터 (최근 {len(news_data)}건)**:
   1. [2024-01-01] 제목...
   2. [2024-01-02] 제목...

   **주가 데이터**:
   - 기간: 2023-12-01 ~ 2024-01-01
   - 시작가: 70,000원 → 현재가: 71,500원
   - 변동률: +2.14%
   - 추세: 상승세
   - 변동성: 1.23%
   ```

3. **JSON 스키마 명시**:
   ```json
   {
       "risk_level": "low | medium | high | critical",
       "summary": "전체 상황을 2-3문장으로 요약",
       "details": "구체적인 분석 내용",
       "recommendations": "제휴 관리 담당자를 위한 권장사항",
       "news_sentiment": "positive | negative | neutral",
       "confidence_score": 0-100 사이의 숫자
   }
   ```

4. **판단 기준 제시**:
   ```
   **위험도 판단 기준**:
   - critical: 심각한 부정적 뉴스 + 급격한 주가 하락
   - high: 부정적 뉴스 또는 주가 하락세
   - medium: 일부 우려사항 존재하나 안정적
   - low: 긍정적이거나 안정적인 상태
   ```

5. **출력 형식 강제**:
   ```
   JSON만 응답하세요. 추가 설명은 필요 없습니다.
   ```

**파라미터 튜닝**:
- `temperature=0.3`: 낮은 값 → 일관성 있는 판단
- `max_tokens=2000`: 충분한 분석 내용 생성
- `model=haiku`: 빠른 응답 속도, 저렴한 비용

---

## 성능 최적화

### 1. Streamlit 캐싱

```python
@st.cache_resource
def init_services():
    db = DatabaseManager()
    news_fetcher = GoogleNewsFetcher()
    stock_fetcher = StockFetcher()
    ai_analyzer = AIAnalyzer()
    return db, news_fetcher, stock_fetcher, ai_analyzer
```

**효과**:
- 앱 재실행 시 서비스 재초기화 방지
- DB 연결 재사용 → 속도 향상

### 2. 중복 저장 방지

**Before**:
```python
for news in news_data:
    db.add_news_article(...)  # 매번 INSERT
```

**After**:
```python
for news in news_data:
    db.add_news_article(...)  # 중복 체크 → 이미 있으면 SKIP
```

**효과**:
- DB 용량 절약
- 쿼리 속도 향상 (중복 데이터 ↓)

### 3. API 레이트 리밋 대응

```python
for i, company in enumerate(companies, 1):
    self.analyze_company(company.id)

    # 마지막 업체가 아니면 2초 대기
    if i < len(companies):
        time.sleep(2)
```

**효과**:
- Claude API 레이트 리밋 회피
- Google News RSS 차단 방지

---

## 보안 고려사항

### 1. API 키 관리

```python
# .env 파일에 저장
ANTHROPIC_API_KEY=sk-ant-...

# 코드에서 로드
load_dotenv()
api_key = os.getenv('ANTHROPIC_API_KEY')
```

**.gitignore 필수**:
```
.env
*.db
__pycache__/
```

### 2. SQL Injection 방지

**SQLAlchemy ORM 사용** → 자동으로 파라미터 바인딩

```python
# 안전한 쿼리
session.query(NewsArticle).filter(
    NewsArticle.company_id == company_id,
    NewsArticle.url == url
).first()

# 위험한 쿼리 (사용 안 함)
session.execute(f"SELECT * FROM news_articles WHERE url = '{url}'")
```

### 3. Cascade Delete

```python
# models.py
class Company(Base):
    news_articles = relationship('NewsArticle', cascade='all, delete-orphan')
    stock_prices = relationship('StockPrice', cascade='all, delete-orphan')
    analyses = relationship('Analysis', cascade='all, delete-orphan')
```

**효과**:
- 업체 삭제 시 관련 데이터 자동 삭제 (orphan 방지)
- 데이터 일관성 유지

---

## 확장 가능성

### 1. 다른 뉴스 소스 추가

```python
class NaverNewsFetcher:
    def fetch_company_news(self, company_name, max_results=10):
        # 네이버 뉴스 크롤링
        pass

# app.py
news_fetcher_google = GoogleNewsFetcher()
news_fetcher_naver = NaverNewsFetcher()

news_data = (
    news_fetcher_google.fetch_company_news(company.name) +
    news_fetcher_naver.fetch_company_news(company.name)
)
```

### 2. 다른 AI 모델 지원

```python
class OpenAIAnalyzer:
    def __init__(self):
        self.client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

    def analyze_company(self, ...):
        response = self.client.chat.completions.create(
            model="gpt-4",
            messages=[...]
        )
        return self._parse_response(response)

# 모델 선택
analyzer = AIAnalyzer()  # Claude
# analyzer = OpenAIAnalyzer()  # GPT-4
```

### 3. 실시간 알림 기능

```python
class AlertManager:
    def check_and_send_alerts(self):
        high_risk_companies = self.db.get_high_risk_companies()

        for company, risk_level, summary in high_risk_companies:
            if risk_level in ['high', 'critical']:
                self.send_email_alert(company, summary)
                self.send_slack_notification(company, summary)

# scheduler.py
def run_batch_analysis(self):
    # 분석 실행
    for company in companies:
        self.analyze_company(company.id)

    # 알림 전송
    alert_manager = AlertManager()
    alert_manager.check_and_send_alerts()
```

---

## 트러블슈팅

### 문제 1: 뉴스가 3개씩 중복 저장

**원인**: 중복 체크 없이 스케줄러가 반복 실행

**해결**: `add_news_article()`에 URL 기반 중복 체크 추가

**파일**: `database/db_manager.py:139-156`

---

### 문제 2: Streamlit 세션 재시작 시 스케줄러 중복 실행

**원인**: 세션 상태 미확인

**해결**:
```python
if 'scheduler' not in st.session_state:
    scheduler = AnalysisScheduler()
    scheduler.start(interval_hours=3)
    st.session_state.scheduler = scheduler
```

---

### 문제 3: yfinance 주가 데이터 없음

**원인**: 잘못된 주식 코드 형식

**해결**: 자동으로 `.KS` 또는 `.KQ` 접미사 추가
```python
if not stock_code.endswith(('.KS', '.KQ')):
    stock_code = f"{stock_code}.KS"
```

---

### 문제 4: Claude API JSON 파싱 실패

**원인**: 응답에 코드 블록 포함 (` ```json ... ``` `)

**해결**: 정규식으로 JSON 부분만 추출
```python
if '```json' in response_text:
    json_start = response_text.find('```json') + 7
    json_end = response_text.find('```', json_start)
    json_text = response_text[json_start:json_end].strip()
```

---

## 참고 자료

- [Streamlit 공식 문서](https://docs.streamlit.io/)
- [SQLAlchemy ORM Tutorial](https://docs.sqlalchemy.org/en/20/orm/tutorial.html)
- [Anthropic Claude API 문서](https://docs.anthropic.com/claude/reference/messages)
- [yfinance 사용법](https://pypi.org/project/yfinance/)
- [Google News RSS API](https://news.google.com/)
- [APScheduler 문서](https://apscheduler.readthedocs.io/)

---

**문서 작성일**: 2025-11-29
**작성자**: Claude Code
**버전**: 1.0
