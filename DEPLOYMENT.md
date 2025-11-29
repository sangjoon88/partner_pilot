# 서버 배포 가이드

## 📋 목차
1. [보안 설정](#보안-설정)
2. [서버 배포](#서버-배포)
3. [자동 분석 스케줄러](#자동-분석-스케줄러)
4. [모니터링](#모니터링)

---

## 🔒 보안 설정

### 1. API 키 보호

**❌ 절대 하지 말 것:**
- `.env` 파일을 Git에 커밋하지 마세요
- 코드에 직접 API 키를 넣지 마세요
- 공개 저장소에 API 키를 노출하지 마세요

**✅ 올바른 방법:**

#### 로컬 개발 환경
```bash
# .env 파일 생성 (이미 .gitignore에 포함됨)
cp .env.template .env

# API 키 입력
vim .env
```

#### 서버 환경 변수 설정

**방법 1: 시스템 환경 변수**
```bash
# Linux/Mac
export ANTHROPIC_API_KEY="sk-ant-api03-xxxxx"

# 영구 설정 (~/.bashrc 또는 ~/.zshrc에 추가)
echo 'export ANTHROPIC_API_KEY="sk-ant-api03-xxxxx"' >> ~/.bashrc
source ~/.bashrc
```

**방법 2: Systemd 서비스**
```ini
# /etc/systemd/system/partner-monitor.service
[Unit]
Description=Partner Company Monitoring System
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/partner-monitor
Environment="ANTHROPIC_API_KEY=sk-ant-api03-xxxxx"
ExecStart=/usr/bin/python3 -m streamlit run app.py --server.port 8501
Restart=always

[Install]
WantedBy=multi-user.target
```

**방법 3: Docker**
```dockerfile
# Dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# 환경 변수는 실행 시 전달
CMD ["streamlit", "run", "app.py"]
```

```bash
# 실행
docker run -e ANTHROPIC_API_KEY="sk-ant-api03-xxxxx" -p 8501:8501 partner-monitor
```

**방법 4: Docker Compose**
```yaml
# docker-compose.yml
version: '3.8'
services:
  app:
    build: .
    ports:
      - "8501:8501"
    environment:
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
    volumes:
      - ./data:/app/data
    restart: unless-stopped
```

```bash
# .env 파일에 API 키 저장 후 실행
docker-compose up -d
```

### 2. 데이터베이스 백업

```bash
# SQLite 데이터베이스 백업
cp partner_companies.db partner_companies_backup_$(date +%Y%m%d).db

# 크론잡으로 매일 자동 백업
0 2 * * * cp /var/www/partner-monitor/partner_companies.db /backup/partner_companies_$(date +\%Y\%m\%d).db
```

---

## 🚀 서버 배포

### Ubuntu/Debian 서버

#### 1. 시스템 패키지 설치
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv git
```

#### 2. 프로젝트 설정
```bash
# 프로젝트 디렉토리 생성
sudo mkdir -p /var/www/partner-monitor
sudo chown $USER:$USER /var/www/partner-monitor
cd /var/www/partner-monitor

# 코드 복사 또는 Git clone
git clone <your-repo-url> .

# 가상환경 생성
python3 -m venv venv
source venv/bin/activate

# 패키지 설치
pip install -r requirements.txt
```

#### 3. 환경 변수 설정
```bash
# .env 파일 생성
cp .env.template .env
vim .env
# ANTHROPIC_API_KEY 입력 후 저장
```

#### 4. Systemd 서비스 등록
```bash
sudo vim /etc/systemd/system/partner-monitor.service
```

다음 내용 입력:
```ini
[Unit]
Description=Partner Company Monitoring System
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/partner-monitor
Environment="PATH=/var/www/partner-monitor/venv/bin"
Environment="PYTHONIOENCODING=utf-8"
EnvironmentFile=/var/www/partner-monitor/.env
ExecStart=/var/www/partner-monitor/venv/bin/streamlit run app.py --server.port 8501 --server.address 0.0.0.0
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

#### 5. 서비스 시작
```bash
sudo systemctl daemon-reload
sudo systemctl enable partner-monitor
sudo systemctl start partner-monitor
sudo systemctl status partner-monitor
```

#### 6. Nginx 리버스 프록시 (선택사항)
```bash
sudo apt install -y nginx

sudo vim /etc/nginx/sites-available/partner-monitor
```

다음 내용 입력:
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/partner-monitor /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

---

## ⏰ 자동 분석 스케줄러

### 스케줄러 설정

앱이 시작되면 자동으로 **3시간마다** 모든 업체를 분석합니다.

#### 스케줄러 동작:
1. **초기 실행**: 앱 시작 시 즉시 모든 업체 분석
2. **주기 실행**: 3시간마다 자동으로 분석
3. **자동 수집**:
   - 뉴스 데이터 (Google News)
   - 주가 데이터 (상장 기업만)
   - AI 분석 (Claude)

#### 주기 변경 방법

`app.py` 파일에서:
```python
scheduler.start(interval_hours=3)  # 3 → 원하는 시간으로 변경
```

#### 수동 실행 (테스트)

```bash
# 스케줄러만 별도 실행
python scheduler.py
```

#### 로그 확인

```bash
# Systemd 로그
sudo journalctl -u partner-monitor -f

# 애플리케이션 로그
tail -f /var/log/partner-monitor.log  # 로그 파일 경로 설정 시
```

---

## 📊 모니터링

### 1. 시스템 상태 확인

```bash
# 서비스 상태
sudo systemctl status partner-monitor

# 메모리 사용량
ps aux | grep streamlit

# 포트 확인
sudo netstat -tlnp | grep 8501
```

### 2. 데이터베이스 체크

```bash
# SQLite 데이터베이스 크기
ls -lh partner_companies.db

# 테이블 정보
sqlite3 partner_companies.db "SELECT name FROM sqlite_master WHERE type='table';"

# 업체 수 확인
sqlite3 partner_companies.db "SELECT COUNT(*) FROM companies WHERE is_active=1;"
```

### 3. 로그 설정

`app.py`에 로깅 추가:
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/partner-monitor.log'),
        logging.StreamHandler()
    ]
)
```

---

## 🔧 문제 해결

### 포트 충돌
```bash
# 8501 포트 사용 중인 프로세스 확인
sudo lsof -i :8501

# 프로세스 종료
sudo kill -9 <PID>
```

### 환경 변수 미인식
```bash
# 환경 변수 확인
systemctl show partner-monitor | grep Environment

# .env 파일 권한 확인
ls -l .env
```

### 스케줄러 비활성화

`app.py`에서 스케줄러 부분 주석 처리:
```python
# try:
#     from scheduler import AnalysisScheduler
#     ...
# except Exception as e:
#     print(f"[Warning] 스케줄러 시작 실패: {e}")
```

---

## 📞 지원

문제가 발생하면:
1. 로그 확인
2. 환경 변수 설정 확인
3. API 크레딧 확인 (Anthropic Console)
4. 이슈 등록
