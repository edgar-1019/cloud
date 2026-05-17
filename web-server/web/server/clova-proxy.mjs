// CLOVA Speech Recognition (CSR) 프록시.
// 브라우저에서 마이크로 녹음한 WAV 를 받아 CLOVA CSR API 로 전달하고
// 전사 결과를 그대로 응답.
//
// 실행 (Node 18+ 필요, 의존성 없음):
//   NCP_KEY_ID=xxxx NCP_KEY=yyyy node server/clova-proxy.mjs
//
// 키 발급: https://www.ncloud.com → AI·Application Service → CLOVA Speech Recognition
// 가격: 종량 과금 (사용량에 따라 청구). 자세한 단가는 NCP 콘솔 참고.
//
// 정적 페이지(http://localhost:8000) 와 별도 포트(8001) 로 띄우고
// 클라이언트(js/utils/clovaSpeech.js) 의 CLOVA_PROXY_ENDPOINT 가
// http://localhost:8001/api/clova-stt 를 가리킵니다.

import http from 'node:http';

const KEY_ID = process.env.NCP_KEY_ID ?? 'clw7g3jibo';
const KEY = process.env.NCP_KEY ?? 'jMJTVzXcSkkQAmSMgq1FLhjLNuYPk6KTlDwDuK6f';
const PORT = Number(process.env.PORT) || 8002;
const UPSTREAM = 'https://naveropenapi.apigw.ntruss.com/recog/v1/stt';

if (!KEY_ID || !KEY) {
  console.warn('[warn] NCP_KEY_ID / NCP_KEY 환경변수가 설정되지 않았습니다. 401 이 발생합니다.');
}

const server = http.createServer(async (req, res) => {
  // CORS — 정적 페이지가 다른 포트에서 호출하므로 필요.
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  if (req.method === 'OPTIONS') { res.writeHead(204); res.end(); return; }

  if (req.method !== 'POST' || !req.url.startsWith('/api/clova-stt')) {
    res.writeHead(404, { 'Content-Type': 'text/plain' });
    res.end('Not found');
    return;
  }

  const reqUrl = new URL(req.url, 'http://localhost');
  const lang = reqUrl.searchParams.get('lang') || 'Kor';

  const chunks = [];
  for await (const c of req) chunks.push(c);
  const audio = Buffer.concat(chunks);

  if (!audio.length) {
    res.writeHead(400, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: 'empty audio body' }));
    return;
  }

  try {
    const upstream = await fetch(`${UPSTREAM}?lang=${encodeURIComponent(lang)}`, {
      method: 'POST',
      headers: {
        'X-NCP-APIGW-API-KEY-ID': KEY_ID || '',
        'X-NCP-APIGW-API-KEY': KEY || '',
        'Content-Type': 'application/octet-stream',
      },
      body: audio,
    });
    const body = await upstream.text();
    res.writeHead(upstream.status, {
      'Content-Type': upstream.headers.get('content-type') || 'application/json; charset=utf-8',
    });
    res.end(body);
  } catch (e) {
    res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: 'upstream error', detail: e.message }));
  }
});

server.listen(PORT, () => {
  console.log(`CLOVA STT proxy on http://localhost:${PORT}/api/clova-stt`);
});
