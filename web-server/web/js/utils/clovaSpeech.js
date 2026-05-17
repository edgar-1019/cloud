// CLOVA Speech Recognition (CSR) 클라이언트.
//
// 흐름: 브라우저 마이크 → WAV 인코딩 → 로컬 프록시 → CLOVA CSR API
// 직접 호출 불가 사유:
//   1) CORS — naveropenapi.apigw.ntruss.com 은 브라우저 CORS 미허용
//   2) 시크릿 노출 — X-NCP-APIGW-API-KEY 를 클라이언트에 둘 수 없음
// 따라서 server/clova-proxy.mjs 를 함께 띄워야 합니다.

export const CLOVA_PROXY_ENDPOINT = '/api/clova-stt';

// ────────────────────────────────────────────────
// 녹음: Web Audio API 로 PCM 캡처 → WAV 직접 인코딩.
// MediaRecorder 의 webm/opus 는 CLOVA CSR이 받지 않으므로 WAV 로 변환.
// ────────────────────────────────────────────────
export async function startRecorder({ sampleRate = 16000, maxSeconds = 15 } = {}) {
  if (!window.isSecureContext) {
    throw new Error(
      '마이크 입력은 HTTPS 또는 localhost 접속에서만 사용할 수 있습니다. https 주소로 접속해주세요.'
    );
  }

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    throw new Error(
      '현재 브라우저에서 마이크 입력을 사용할 수 없습니다. 권한 설정 또는 브라우저를 확인해주세요.'
    );
  }

  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const audioCtx = new Ctx({ sampleRate });
  const actualRate = audioCtx.sampleRate;
  const source = audioCtx.createMediaStreamSource(stream);
  const processor = audioCtx.createScriptProcessor(4096, 1, 1);
  const buffers = [];
  let stopped = false;
  let resolveStop;
  const stoppedPromise = new Promise((r) => { resolveStop = r; });

  processor.onaudioprocess = (e) => {
    if (stopped) return;
    buffers.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  };
  source.connect(processor);
  processor.connect(audioCtx.destination);

  const finalize = async () => {
    if (stopped) return stoppedPromise;
    stopped = true;
    try { processor.disconnect(); } catch {}
    try { source.disconnect(); } catch {}
    stream.getTracks().forEach((t) => t.stop());
    const wav = encodeWav(buffers, actualRate);
    try { await audioCtx.close(); } catch {}
    resolveStop(wav);
    return wav;
  };

  const autoStopId = setTimeout(finalize, maxSeconds * 1000);

  return {
    stop: async () => { clearTimeout(autoStopId); return finalize(); },
    cancel: async () => { clearTimeout(autoStopId); buffers.length = 0; return finalize(); },
  };
}

// ────────────────────────────────────────────────
// PCM Float32 청크들을 16-bit PCM WAV Blob 으로 직렬화.
// ────────────────────────────────────────────────
function encodeWav(chunks, sampleRate) {
  const totalLen = chunks.reduce((acc, c) => acc + c.length, 0);
  const samples = new Float32Array(totalLen);
  let offset = 0;
  for (const c of chunks) { samples.set(c, offset); offset += c.length; }

  const pcm = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    pcm[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
  }

  const buffer = new ArrayBuffer(44 + pcm.length * 2);
  const view = new DataView(buffer);
  const writeStr = (off, str) => {
    for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i));
  };

  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + pcm.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);            // PCM
  view.setUint16(22, 1, true);            // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // byte rate
  view.setUint16(32, 2, true);            // block align
  view.setUint16(34, 16, true);           // bits per sample
  writeStr(36, 'data');
  view.setUint32(40, pcm.length * 2, true);

  let p = 44;
  for (let i = 0; i < pcm.length; i++) {
    view.setInt16(p, pcm[i], true);
    p += 2;
  }
  return new Blob([buffer], { type: 'audio/wav' });
}

// ────────────────────────────────────────────────
// 프록시 → CLOVA CSR 호출.
// 기본 lang=Kor. 다국어: Eng, Jpn, Chn 등.
// ────────────────────────────────────────────────
export async function transcribeWithClova(audioBlob, {
  endpoint = CLOVA_PROXY_ENDPOINT,
  lang = 'Kor',
} = {}) {
  const url = `${endpoint}?lang=${encodeURIComponent(lang)}`;
  let res;
  try {
    res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': audioBlob.type || 'application/octet-stream' },
      body: audioBlob,
    });
  } catch (err) {
    throw new Error(
      `프록시(${endpoint}) 에 연결할 수 없습니다. server/clova-proxy.mjs 가 실행 중인지 확인하세요.`
    );
  }
  if (!res.ok) {
    const body = await res.text().catch(() => '');
    throw new Error(`CLOVA CSR 요청 실패 (${res.status}): ${body}`);
  }
  const data = await res.json();
  return data.text ?? '';
}
