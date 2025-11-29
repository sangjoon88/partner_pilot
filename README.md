# 제휴 업체 모니터링 시스템

AI 기반 제휴 업체 상태 모니터링 시스템입니다. Claude AI를 활용하여 **뉴스 중심**으로 제휴 업체의 리스크를 자동으로 평가합니다.

## 주요 기능

- 🚦 **신호등 대시보드**: 업체별 위험도를 신호등(🟢🟡🟠🔴)으로 직관적 표시
- 📰 **무료 뉴스 수집**: Google News RSS를 통한 완전 무료 뉴스 모니터링
- 🤖 **AI 기반 분석**: Claude AI가 뉴스를 중심으로 리스크 분석
- 📈 **선택적 주가 추적**: 상장 기업의 경우 주가 데이터 추가 분석 (선택사항)
- 🎯 **4단계 위험도**: 안전, 주의, 위험, 심각
- 💾 **데이터 저장**: SQLite 기반 데이터 관리
- 🖥️ **직관적인 UI**: 카드 형식의 Streamlit 웹 인터페이스

## 시작하기

### 1. 필수 요구사항

- Python 3.8 이상
- Anthropic API Key (Claude)
- (선택) 네이버 뉴스 API 키

### 2. 설치

```bash
# 가상환경 생성 (권장)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 패키지 설치
pip install -r requirements.txt
```

### 3. 환경 설정

`.env.example` 파일을 복사하여 `.env` 파일을 생성하고, API 키를 입력하세요:

```bash
cp .env.example .env
```

`.env` 파일 내용:

```env
# 필수: Claude API Key
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# 선택: 네이버 뉴스 API (없으면 데모 데이터 사용)
NAVER_CLIENT_ID=your_naver_client_id
NAVER_CLIENT_SECRET=your_naver_client_secret
```

#### API 키 발급 방법

**Claude API Key (필수):**
1. https://console.anthropic.com/ 접속
2. 회원가입 및 로그인
3. API Keys 메뉴에서 새 키 생성
4. `.env` 파일의 `ANTHROPIC_API_KEY`에 입력

**뉴스 수집:**
- **Google News RSS** (무료, API 키 불필요) - 기본 사용
- 완전 무료로 한국 뉴스 수집 가능

### 4. 실행

**방법 1: 실행 스크립트 사용 (권장)**

Windows:
```bash
./run.bat
```

Git Bash / Linux / Mac:
```bash
./run.sh
```

**방법 2: 직접 실행**

```bash
PYTHONIOENCODING=utf-8 python -m streamlit run app.py
```

브라우저에서 자동으로 열립니다. (기본: http://localhost:8501)

> **참고**: Windows 환경에서 인코딩 문제가 발생할 수 있습니다. 실행 스크립트를 사용하면 자동으로 UTF-8 인코딩이 적용됩니다.

## 사용 방법

### 1. 제휴 업체 추가

1. 사이드바의 "새 업체 추가" 섹션 클릭
2. 회사명, 주식 코드 등 입력
   - **회사명**: 필수 (예: 삼성전자, 네이버 등)
   - **주식 코드**: 선택사항 (상장 기업만)
     - 코스피: `005930` 또는 `005930.KS` (삼성전자)
     - 코스닥: `035720.KQ` (카카오)
   - **비상장 기업도 등록 가능**: 주식 코드 없이 뉴스만으로 분석
3. "추가" 버튼 클릭

### 2. 대시보드 확인

- **신호등 카드**: 각 업체의 위험도를 색상으로 표시
  - 🟢 안전 (Low)
  - 🟡 주의 (Medium)
  - 🟠 위험 (High)
  - 🔴 심각 (Critical)
- 📰 아이콘: 뉴스 중심 분석 (비상장 기업)
- 📈 아이콘: 뉴스 + 주가 분석 (상장 기업)

### 3. 업체 분석

1. 대시보드에서 "상세보기" 또는 사이드바에서 업체 선택
2. "분석 실행" 버튼 클릭
3. AI가 자동으로 뉴스를 수집하고 분석
   - 주가 코드가 있으면 주가도 함께 분석

### 4. 결과 확인

- **AI 분석 탭**: 위험도, 요약, 권장사항, 신뢰도
- **뉴스 탭**: 최근 뉴스 목록 (Google News)
- **주가 탭**: 주가 차트 및 추이 (상장 기업만)
- **분석 이력 탭**: 과거 분석 결과

## 프로젝트 구조

```
emb_pilot/
├── app.py                 # Streamlit 메인 앱
├── requirements.txt       # 필요한 패키지
├── .env                   # 환경 변수 (직접 생성)
├── .env.example          # 환경 변수 예제
├── database/
│   ├── __init__.py
│   ├── models.py         # SQLAlchemy 모델
│   └── db_manager.py     # 데이터베이스 관리
├── services/
│   ├── __init__.py
│   ├── news_fetcher.py   # 뉴스 수집
│   ├── stock_fetcher.py  # 주가 수집
│   └── ai_analyzer.py    # AI 분석 (Claude)
└── utils/
    ├── __init__.py
    └── helpers.py        # 유틸리티 함수
```

## 기술 스택

- **Frontend**: Streamlit (카드 형식 UI)
- **AI**: Claude API (Anthropic)
- **Database**: SQLite + SQLAlchemy
- **Data Sources**:
  - 뉴스: Google News RSS (완전 무료)
  - 주가: yfinance (선택사항)
- **Visualization**: Plotly

## 위험도 판단 기준

### 상장 기업 (뉴스 + 주가)
- **🔴 심각 (Critical)**: 심각한 부정적 뉴스 + 급격한 주가 하락
- **🟠 위험 (High)**: 부정적 뉴스 또는 주가 하락세
- **🟡 주의 (Medium)**: 일부 우려사항 존재하나 전반적으로 안정적
- **🟢 안전 (Low)**: 긍정적이거나 안정적인 상태

### 비상장 기업 (뉴스 중심)
- **🔴 심각 (Critical)**: 심각한 부정적 뉴스 (법적 문제, 파산 위기 등)
- **🟠 위험 (High)**: 부정적 뉴스 다수 (논란, 실적 악화 등)
- **🟡 주의 (Medium)**: 일부 우려사항 존재
- **🟢 안전 (Low)**: 긍정적이거나 안정적인 뉴스

## 문제 해결

### Claude API 오류
- `.env` 파일에 `ANTHROPIC_API_KEY`가 올바르게 설정되었는지 확인
- API 키가 유효한지 확인
- 크레딧이 남아있는지 확인

### 주가 데이터를 찾을 수 없음
- 주식 코드 형식 확인 (예: `005930.KS`)
- 코스피는 `.KS`, 코스닥은 `.KQ` 접미사 사용
- 비상장 기업은 정상 - 뉴스만으로 분석됩니다

### Google News에서 뉴스가 잘 안 나옴
- 회사명을 정확히 입력했는지 확인
- 한글 회사명으로 검색 (예: "삼성전자", "카카오")
- 최근 뉴스가 없는 경우 정상

## ⏰ 자동 분석 스케줄러

앱 시작 시 자동으로 **3시간마다** 모든 업체를 분석합니다.

### 동작 방식
- **초기 실행**: 앱 시작 시 즉시 한 번 실행
- **주기 실행**: 3시간마다 자동 분석
- **자동 수집**: 뉴스, 주가, AI 분석 자동 수행

### 수동 실행 (테스트)
```bash
python scheduler.py
```

### 주기 변경
`app.py` 파일에서:
```python
scheduler.start(interval_hours=3)  # 원하는 시간으로 변경
```

## 🔒 보안 및 서버 배포

자세한 내용은 [DEPLOYMENT.md](DEPLOYMENT.md) 참고

### API 키 보호
- ✅ `.env` 파일 사용 (절대 Git에 커밋하지 마세요)
- ✅ `.gitignore`에 `.env` 포함됨
- ✅ `.env.template` 파일로 템플릿 제공

### 서버 환경 변수 설정
```bash
# Linux/Mac
export ANTHROPIC_API_KEY="sk-ant-api03-xxxxx"

# Docker
docker run -e ANTHROPIC_API_KEY="sk-ant-api03-xxxxx" ...
```

## 향후 개선 사항

- [x] 정기 자동 분석 스케줄러
- [ ] 실시간 알림 기능 (이메일, 슬랙)
- [ ] 더 많은 뉴스 소스 추가
- [ ] 사용자 인증 및 권한 관리
- [ ] 엑셀 내보내기 기능
- [ ] 대시보드 커스터마이징

## 📄 라이선스

MIT License

## 📞 문의

문제가 발생하거나 제안사항이 있으시면 이슈를 등록해주세요.
