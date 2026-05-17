# ArtRun Deployment

이 문서는 현재 레포지토리 기준 배포 구조를 정리한다. 핵심은 `app-server/gpx-fastapi-mvp` 코드를 Web 서버와 RAG 서버에 모두 배포하되, 실행하는 FastAPI app을 다르게 가져가는 것이다.

- Web 서버: `main:app` 실행
- RAG 서버: `rag_main:app` 실행
- DB 서버: Web 서버와 RAG 서버가 같은 PostgreSQL DB를 바라봄
- LLM 서버: 기존 LLM 앱 실행, 필요 시 RAG 검색 API 호출

## 1. 서버별 배포 파일

### Web 서버

Web 서버는 정적 웹 파일 제공과 WAS 역할을 함께 수행한다.

올릴 파일/폴더:

- `web-server/`
- `app-server/gpx-fastapi-mvp/`
- `app-server/systemd/gpx-fastapi.service`
- 필요 시 `web-server/systemd/clova-proxy.service`
- `web-server/nginx/artrun.conf`

실행 app:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

역할:

- 정적 웹 파일 제공
- `/upload-gpx`, `/routes`, `/search-routes` 등 API 처리
- GPX 파싱, 파일 저장, DB 저장
- `embedding_status = pending` 저장
- RAG 서버 `/embed-route`를 백그라운드에서 짧게 호출

Web 서버에는 `torch`/`transformers`가 설치되어 있어도 실행 경로에서는 임베딩을 직접 수행하지 않는다. 단, 현재 `requirements.txt`가 Web/RAG 공용이라 그대로 설치하면 Web 서버에도 설치될 수 있다. 운영 최적화가 필요하면 Web 전용 requirements를 분리한다.

### RAG 서버

올릴 파일/폴더:

- `app-server/gpx-fastapi-mvp/`
- `app-server/systemd/gpx-rag.service`

실행 app:

```bash
uvicorn rag_main:app --host 0.0.0.0 --port 8002
```

역할:

- `/embed-route` 처리
- `/search-routes` 처리
- `torch`/`transformers`/CLIP 모델 로딩
- route metadata 기반 요약 텍스트 생성
- embedding 생성
- DB의 `embedding_status`, `embedding_text`, `clip_image_embedding` 갱신

RAG 서버에는 `web-server/`가 필요 없다.

### LLM 서버

현재 레포지토리에는 LLM 서버 코드가 없다. LLM 서버에는 기존 LLM 앱 관련 파일만 배포한다.

필요한 연동:

- 사용자 질문 처리
- 필요 시 RAG 서버 검색 API 호출
- 예: `http://RAG서버사설IP:8002/search-routes`

### DB 서버

DB 서버에는 파일을 배포하지 않고 SQL만 반영한다.

반영 대상:

- `app-server/gpx-fastapi-mvp/schema.sql`
- 운영 DB에 `embedding_status`, `embedding_text` 컬럼 추가
- 기존 vector 컬럼은 현재 레포 기준 `running_routes.clip_image_embedding`

현재 레포지토리의 테이블명은 `routes`가 아니라 `running_routes`다. 운영 DB 테이블명이 다르면 SQL의 테이블명을 운영 DB에 맞게 수정해야 한다.

## 2. 실행 명령어

### Web 서버

```bash
cd /opt/artrun-web/app-server/gpx-fastapi-mvp
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

systemd 사용 시:

```bash
sudo cp /opt/artrun-web/app-server/systemd/gpx-fastapi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now gpx-fastapi
sudo systemctl status gpx-fastapi
```

### RAG 서버

```bash
cd /opt/artrun-rag/app-server/gpx-fastapi-mvp
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn rag_main:app --host 0.0.0.0 --port 8002
```

systemd 사용 시:

```bash
sudo cp /opt/artrun-rag/app-server/systemd/gpx-rag.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now gpx-rag
sudo systemctl status gpx-rag
```

### LLM 서버

LLM 앱의 기존 실행 방식을 유지한다. RAG 검색을 직접 호출해야 한다면 LLM 서버 환경변수에 RAG 검색 API 주소를 넣는다.

```env
RAG_SERVER_BASE_URL=http://RAG서버사설IP:8002
```

## 3. systemd 서비스

### Web 서버: `app-server/systemd/gpx-fastapi.service`

현재 예시는 아래 배포 경로를 기준으로 한다.

```ini
WorkingDirectory=/opt/artrun-web/app-server/gpx-fastapi-mvp
EnvironmentFile=/opt/artrun-web/app-server/gpx-fastapi-mvp/.env
ExecStart=/opt/artrun-web/app-server/gpx-fastapi-mvp/.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

### RAG 서버: `app-server/systemd/gpx-rag.service`

현재 예시는 아래 배포 경로를 기준으로 한다.

```ini
WorkingDirectory=/opt/artrun-rag/app-server/gpx-fastapi-mvp
EnvironmentFile=/opt/artrun-rag/app-server/gpx-fastapi-mvp/.env
ExecStart=/opt/artrun-rag/app-server/gpx-fastapi-mvp/.venv/bin/uvicorn rag_main:app --host 0.0.0.0 --port 8002
```

경로를 다르게 배포하면 `WorkingDirectory`, `EnvironmentFile`, `ExecStart`를 같은 기준으로 모두 수정해야 한다.

## 4. 서버별 `.env`

### Web 서버 `.env`

파일 위치:

```text
/opt/artrun-web/app-server/gpx-fastapi-mvp/.env
```

예시:

```env
DB_HOST=DB서버사설IP
DB_PORT=5432
DB_NAME=gpx_routes
DB_USER=postgres
DB_PASSWORD=비밀번호

UPLOAD_DIR=/opt/artrun-web/uploads/gpx
RENDERED_IMAGE_DIR=/opt/artrun-web/uploads/rendered_routes

RAG_SERVER_BASE_URL=http://RAG서버사설IP:8002
RAG_REQUEST_TIMEOUT_SECONDS=3
```

주의:

- `RAG_SERVER_BASE_URL`은 Web 서버 기준으로 접근 가능한 RAG 서버 주소여야 한다.
- RAG 서버가 같은 서버가 아니면 `http://127.0.0.1:8002`를 쓰면 안 된다.
- Web 서버의 `/upload-gpx`는 RAG 응답을 오래 기다리지 않는다.

### RAG 서버 `.env`

파일 위치:

```text
/opt/artrun-rag/app-server/gpx-fastapi-mvp/.env
```

예시:

```env
DB_HOST=DB서버사설IP
DB_PORT=5432
DB_NAME=gpx_routes
DB_USER=postgres
DB_PASSWORD=비밀번호

CLIP_MODEL_NAME=openai/clip-vit-base-patch32
```

선택:

```env
HF_HOME=/opt/artrun-rag/model-cache
TRANSFORMERS_CACHE=/opt/artrun-rag/model-cache
```

RAG 서버는 `torch`, `transformers`, `Pillow`, `numpy`가 필요하다.

### LLM 서버 `.env`

현재 레포에는 LLM 서버 코드가 없으므로 실제 LLM 앱 기준으로 설정한다.

예시:

```env
LLM_MODEL=...
LLM_API_KEY=...
RAG_SERVER_BASE_URL=http://RAG서버사설IP:8002
```

## 5. nginx 설정

현재 nginx 예시는 `web-server/nginx/artrun.conf`에 있다.

역할:

- `web-server/web` 정적 파일 제공
- `/api/` 요청을 Web 서버의 FastAPI `main:app`으로 proxy
- `/uploads/`를 FastAPI static mount로 proxy
- `/api/clova-stt`는 별도 Node proxy가 필요할 때만 사용

현재 기준:

```nginx
root /opt/artrun-web/web-server/web;

location /api/ {
    proxy_pass http://127.0.0.1:8000/;
    proxy_read_timeout 30s;
}

location /uploads/ {
    proxy_pass http://127.0.0.1:8000/uploads/;
}
```

프론트 코드 `web-server/web/js/utils/api.js`는 `API_BASE = '/api'`이므로 nginx가 `/api/upload-gpx`를 FastAPI의 `/upload-gpx`로 넘기는 현재 구조가 맞다.

주의:

- `/api/clova-stt`는 현재 Web 서버 로컬 `127.0.0.1:8002`의 Node proxy를 가리킨다.
- RAG 서버도 기본 예시 포트가 `8002`지만 별도 RAG 서버의 사설 IP에서 실행한다.
- Web 서버 로컬에서 RAG를 같이 띄우지 않는 한 포트 충돌은 없다.
- RAG를 Web 서버와 같은 장비에 같이 띄우는 구조라면 CLOVA proxy 또는 RAG 둘 중 하나의 포트를 바꿔야 한다.

## 6. RAG 서버 nginx 필요 여부

RAG 서버는 외부 공개가 필요 없으면 nginx가 필수는 아니다.

권장:

- `uvicorn rag_main:app --host 0.0.0.0 --port 8002`를 systemd로 실행
- 클라우드 ACG/방화벽에서 `8002` 접근을 Web 서버 사설 IP와 필요 시 LLM 서버 사설 IP로 제한
- 공인 인터넷에는 RAG 서버 8002를 열지 않음

nginx가 필요한 경우:

- TLS 종료가 필요함
- 여러 RAG 프로세스를 upstream으로 묶어야 함
- 사내 표준이 nginx reverse proxy를 요구함

## 7. DB schema 반영 SQL

운영 DB에 반드시 필요한 컬럼:

- `running_routes.embedding_status`
- `running_routes.embedding_text`
- `running_routes.clip_image_embedding VECTOR(512)`

현재 `schema.sql`에는 `ADD COLUMN IF NOT EXISTS`가 포함되어 있다. 기존 운영 DB에 반영할 때는 아래 SQL만 따로 실행해도 된다.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE running_routes
ADD COLUMN IF NOT EXISTS embedding_status TEXT NOT NULL DEFAULT 'pending';

ALTER TABLE running_routes
ADD COLUMN IF NOT EXISTS embedding_text TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'running_routes_embedding_status_check'
    ) THEN
        ALTER TABLE running_routes
        ADD CONSTRAINT running_routes_embedding_status_check
        CHECK (
            embedding_status IN (
                'pending',
                'processing',
                'completed',
                'failed'
            )
        );
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_running_routes_clip_embedding
ON running_routes
USING ivfflat (
    clip_image_embedding
    vector_cosine_ops
)
WITH (lists = 100);
```

`clip_image_embedding` 컬럼이 운영 DB에 없다면 아래도 필요하다.

```sql
ALTER TABLE running_routes
ADD COLUMN IF NOT EXISTS clip_image_embedding VECTOR(512);
```

## 8. 최종 배포 트리 예시

### Web 서버

```text
/opt/artrun-web/
  web-server/
    web/
      index.html
      css/
      js/
      server/
    nginx/
      artrun.conf
    systemd/
      clova-proxy.service
  app-server/
    gpx-fastapi-mvp/
      main.py
      db.py
      schema.sql
      requirements.txt
      services/
      .env
    systemd/
      gpx-fastapi.service
  uploads/
    gpx/
    rendered_routes/
```

### RAG 서버

```text
/opt/artrun-rag/
  app-server/
    gpx-fastapi-mvp/
      rag_main.py
      db.py
      schema.sql
      requirements.txt
      services/
      .env
    systemd/
      gpx-rag.service
  model-cache/
```

### LLM 서버

```text
/opt/artrun-llm/
  LLM앱파일/
  .env
```

## 9. 압축/업로드 기준

### Web 서버에 업로드

- `web-server.zip`
- `app-server.zip`

예시:

```bash
zip -r web-server.zip web-server -x "**/.DS_Store"
zip -r app-server.zip app-server -x "**/.DS_Store" "**/__pycache__/*" "**/.env"
```

Web 서버에서 압축 해제:

```bash
mkdir -p /opt/artrun-web
cd /opt/artrun-web
unzip /tmp/web-server.zip
unzip /tmp/app-server.zip
```

### RAG 서버에 업로드

- `app-server.zip`

RAG 서버에는 `web-server.zip`이 필요 없다.

```bash
mkdir -p /opt/artrun-rag
cd /opt/artrun-rag
unzip /tmp/app-server.zip
```

### LLM 서버에 업로드

- LLM 앱 관련 zip만 업로드
- 현재 레포의 `web-server/`, `app-server/gpx-fastapi-mvp/`는 LLM 서버에 필요 없다.

### DB 서버에 반영

- `schema.sql` 전체 또는 위 ALTER SQL만 실행

예시:

```bash
psql -h DB서버사설IP -U postgres -d gpx_routes -f schema.sql
```

## 10. 현재 레포 기준 점검 결과

현재 레포의 실제 주요 경로:

- Web 정적 파일: `web-server/web/`
- nginx 설정: `web-server/nginx/artrun.conf`
- Web/WAS FastAPI: `app-server/gpx-fastapi-mvp/main.py`
- RAG FastAPI: `app-server/gpx-fastapi-mvp/rag_main.py`
- DB 모듈: `app-server/gpx-fastapi-mvp/db.py`
- 임베딩 모델 코드: `app-server/gpx-fastapi-mvp/services/clip_embedder.py`
- 요약 텍스트 생성: `app-server/gpx-fastapi-mvp/services/route_embedding_text.py`
- Web systemd: `app-server/systemd/gpx-fastapi.service`
- RAG systemd: `app-server/systemd/gpx-rag.service`

중복 배포 판단:

- `app-server/gpx-fastapi-mvp`는 Web 서버와 RAG 서버에 둘 다 배포한다.
- Web 서버는 `main:app`만 실행한다.
- RAG 서버는 `rag_main:app`만 실행한다.
- RAG 서버에는 `web-server/`를 배포하지 않는다.
- LLM 서버에는 이 레포의 Web/RAG 파일을 배포하지 않는다.

현재 구조에서 `/upload-gpx`는 임베딩을 직접 수행하지 않는다. 임베딩은 RAG 서버의 `/embed-route`에서만 실행된다.
