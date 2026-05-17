# GPX Running Route API MVP

GPX 파일을 업로드하면 자동으로 파싱하고, 라벨과 함께 PostgreSQL에 저장한 뒤, 조회 및 다운로드할 수 있는 FastAPI 기반 MVP입니다.

## 현재 구현된 기능

- `POST /upload-gpx`
- `GET /routes`
- `GET /routes/{route_id}`
- `GET /routes/{route_id}/download`

## 프로젝트 파일

- `main.py`: FastAPI 엔드포인트, GPX 파싱, 업로드 파일 저장
- `db.py`: PostgreSQL 연결 및 조회/저장 쿼리
- `schema.sql`: `running_routes` 테이블 생성 SQL
- `.env.example`: 로컬/서버 환경변수 예시

## 환경변수

`.env` 파일을 프로젝트 루트에 두고 사용합니다.

`/Users/...` 경로는 개인 로컬 환경 경로이므로, 서버에서는 프로젝트를 배치한 경로로 이동해서 실행하면 됩니다. 이 문서의 서버 예시는 `/opt/gpx-rag`를 기준으로 작성합니다.

```env
UPLOAD_DIR=uploads/gpx

DB_HOST=localhost
DB_PORT=5432
DB_NAME=gpx_routes
DB_USER=postgres
DB_PASSWORD=postgres

APP_HOST=127.0.0.1
APP_PORT=8001
```

- `UPLOAD_DIR`가 없으면 기본값 `uploads/gpx`를 사용합니다.
- 서버에서는 예를 들어 `UPLOAD_DIR=/opt/gpx-rag/uploads/gpx`처럼 절대경로로 바꿀 수 있습니다.

## 로컬 실행 방법

1. 가상환경 생성 및 활성화

```bash
cd gpx-fastapi-mvp
python3 -m venv .venv
source .venv/bin/activate
```

2. 패키지 설치

```bash
cd gpx-fastapi-mvp
pip install -r requirements.txt
```

3. PostgreSQL 실행

Homebrew 예시:

```bash
brew services start postgresql@16
```

4. DB 생성

```bash
createdb -O postgres gpx_routes
```

5. `schema.sql` 실행

```bash
PGPASSWORD=postgres psql -h localhost -U postgres -d gpx_routes -f schema.sql
```

6. `.env` 생성

```bash
cp .env.example .env
```

7. `uvicorn` 실행

로컬 실행:

```bash
uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

서버 실행:

```bash
cd /opt/gpx-rag
uvicorn main:app --host 0.0.0.0 --port 8001
```

## 업로드 테스트

라벨 없는 업로드:

```bash
curl -X POST \
  -F "file=@dog_run.gpx" \
  http://127.0.0.1:8001/upload-gpx
```

라벨 포함 업로드:

```bash
curl -X POST \
  -F "file=@dog_run.gpx" \
  -F "title=광화문 댕댕런" \
  -F "area=서울 종로구 광화문" \
  -F "shape=강아지" \
  -F "course_type=모양런" \
  -F "tags=초보,도심,아트런" \
  -F "description=광화문과 경복궁 주변을 도는 강아지 모양 러닝 코스" \
  -F "source_url=https://example.com" \
  http://127.0.0.1:8001/upload-gpx
```

## 조회 테스트

```bash
curl http://127.0.0.1:8001/routes
curl http://127.0.0.1:8001/routes/1
```

## 다운로드 테스트

```bash
curl -OJ http://127.0.0.1:8001/routes/1/download
```

## 네이버클라우드 서버로 옮길 때 바꿀 것

1. `UPLOAD_DIR`을 서버 절대경로로 변경
2. `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`를 서버 DB 기준으로 변경
3. `uvicorn` 실행 host를 `0.0.0.0`으로 변경
4. NGINX reverse proxy 연결
5. 필요 시 Naver Object Storage로 파일 저장 방식 교체
6. 이후 `pgvector`, `embedding`, `RAG` 검색 추가
