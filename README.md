# ArtRun Cloud

GPX 러닝 코스를 업로드하고, 경로 메타데이터와 모양 정보를 저장한 뒤, 키워드/자연어 질문으로 코스를 추천하는 ArtRun 배포용 프로젝트입니다.

## 구성

- `web-server/`: 정적 웹 클라이언트, NGINX 설정, Clova Speech 프록시
- `app-server/gpx-fastapi-mvp/`: FastAPI 기반 GPX 업로드/조회/추천 API
- `app-server/systemd/`: FastAPI 앱 서버와 RAG 서버용 systemd 서비스 예시
- `DEPLOYMENT.md`: 네이버클라우드 배포 절차와 서버 구성 문서
- `server-latest-backup/`: 이전 서버 코드 백업

## 주요 기능

- GPX 파일 업로드 및 좌표 파싱
- 코스 이름, 지역, 모양, 태그, 설명 저장
- GPX 경로 이미지 렌더링
- CLIP 임베딩 기반 RAG 검색 연동
- 짧은 키워드 입력과 자연어 질문 기반 코스 추천
- 추천 결과의 코스 상세 조회 및 GPX 다운로드

## 백엔드 실행

```bash
cd app-server/gpx-fastapi-mvp
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

PostgreSQL 테이블은 `schema.sql`을 사용해 생성합니다.

```bash
createdb -O postgres gpx_routes
PGPASSWORD=postgres psql -h localhost -U postgres -d gpx_routes -f schema.sql
```

## 환경변수

백엔드는 `app-server/gpx-fastapi-mvp/.env`를 사용합니다. 실제 비밀번호와 API 키가 들어갈 수 있으므로 `.env`는 Git에 올리지 않습니다.

주요 값:

- `UPLOAD_DIR`: GPX 파일 저장 경로
- `RENDERED_IMAGE_DIR`: 렌더링된 코스 이미지 저장 경로
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`: PostgreSQL 연결 정보
- `RAG_SERVER_BASE_URL`: RAG 검색 서버 주소
- `LLM_SERVER_BASE_URL`, `LLM_MODEL`: LLM 서버 주소와 모델명

## API 예시

GPX 업로드:

```bash
curl -X POST \
  -F "file=@sample.gpx" \
  -F "title=하트런" \
  -F "area=서울" \
  -F "shape=하트" \
  -F "tags=초보,모양런" \
  -F "description=하트 모양 러닝 코스" \
  http://127.0.0.1:8001/upload-gpx
```

코스 추천:

```bash
curl -X POST http://127.0.0.1:8001/recommend-routes \
  -H "Content-Type: application/json" \
  -d '{"message":"하트 코스 추천","top_k":3}'
```

코스 검색:

```bash
curl "http://127.0.0.1:8001/search-routes?query=하트%20러닝%20코스&top_k=5"
```

## 추천 검색 흐름

`/recommend-routes`는 사용자 메시지를 검색어로 정리한 뒤 RAG 서버에 전달합니다.

- 20자 이하의 짧은 입력은 LLM을 호출하지 않고 바로 검색어로 사용합니다.
- 짧은 입력에 `코스`, `러닝`, `런`이 없으면 `러닝 코스`를 붙입니다.
- 긴 자연어 질문은 LLM으로 검색용 문장으로 정리합니다.
- 최종 검색은 등록된 코스의 텍스트/이미지 임베딩 유사도 기반으로 수행됩니다.

## 배포

네이버클라우드 배포 절차, NGINX 설정, systemd 서비스 등록, 방화벽/ACG 설정은 `DEPLOYMENT.md`를 참고합니다.
