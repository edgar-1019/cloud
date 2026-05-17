import { setSelectedRoute } from '../state.js';
import { startRecorder, transcribeWithClova } from '../utils/clovaSpeech.js';
import { recommendRoutesApi } from '../utils/api.js';

function escapeHTML(value) {
  return String(value ?? '').replace(/[&<>'"]/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    "'": '&#39;',
    '"': '&quot;',
  }[c]));
}

function formatKm(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '-';
  return `${Number(value).toFixed(2)} km`;
}

function formatSimilarity(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '-';
  const score = Number(value);
  return `${Math.round(score > 1 ? score : score * 100)}%`;
}

function isMeaningfulText(value) {
  const text = String(value ?? '').trim();
  if (!text) return false;
  return /[A-Za-z0-9가-힣]/.test(text);
}

function routeDisplayName(route) {
  return (
    (isMeaningfulText(route.route_name) && route.route_name) ||
    (isMeaningfulText(route.title) && route.title) ||
    (isMeaningfulText(route.file_name) && route.file_name) ||
    `Route #${route.id}`
  );
}

export function renderChat(root) {
  root.innerHTML = `
    <section class="page page-chat">
      <div class="chat-shell">
        <div class="chat-log" id="chat-log"></div>
        <form class="chat-form" id="chat-form">
          <input type="text" id="chat-input" placeholder='어떤 모양의 코스를 원하세요? 예: "하트 모양 5km"' autocomplete="off" />
          <button type="button" id="voice-btn" title="음성 입력">🎙</button>
          <button type="submit">검색</button>
        </form>
        <div class="chat-suggest">
          <span>추천 키워드:</span>
          <button class="chip" data-q="하트 모양">하트</button>
          <button class="chip" data-q="별 모양">별</button>
          <button class="chip" data-q="강아지 모양">강아지</button>
          <button class="chip" data-q="동그라미 모양">동그라미</button>
        </div>
      </div>
    </section>
  `;

  const log = root.querySelector('#chat-log');
  const form = root.querySelector('#chat-form');
  const input = root.querySelector('#chat-input');
  const voiceBtn = root.querySelector('#voice-btn');

  function appendUser(text) {
    const el = document.createElement('div');
    el.className = 'bubble user';
    el.textContent = text;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
  }

  function appendBot(html) {
    const el = document.createElement('div');
    el.className = 'bubble bot';
    el.innerHTML = html;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }

  function routeCardHTML(route) {
    const title = routeDisplayName(route);
    const area = isMeaningfulText(route.area) ? route.area : '위치 정보 없음';
    const difficulty = route.estimated_difficulty || '-';
    const desc =
      (isMeaningfulText(route.description) && route.description) ||
      (isMeaningfulText(route.shape) && route.shape) ||
      (isMeaningfulText(route.course_type) && route.course_type) ||
      '설명 없음';
    const sim = formatSimilarity(route.similarity);
    const dist = formatKm(route.distance_km);

    return `
      <article class="route-card">
        <div class="route-card-head">
          <h4>${escapeHTML(title)}</h4>
          <span class="badge sim">유사도 ${escapeHTML(sim)}</span>
        </div>
        <p class="route-meta">📍 ${escapeHTML(area)} · ${escapeHTML(dist)} · 난이도 ${escapeHTML(difficulty)}</p>
        <p class="route-desc">${escapeHTML(desc)}</p>
        <div>
          <button class="btn btn-primary btn-sm" data-action="select" data-route-id="${escapeHTML(route.id)}">이 코스 선택</button>
        </div>
      </article>
    `;
  }

  async function ask(query) {
    appendUser(query);
    const loading = appendBot('추천 코스를 찾는 중입니다...');

    try {
      const data = await recommendRoutesApi(query, 3);
      const results = data.results ?? [];
      loading.remove();

      if (!results.length) {
        appendBot(`<p>${escapeHTML(data.answer || `"${query}"에 어울리는 코스를 찾지 못했어요.`)}</p>`);
        return;
      }

      const head = `<p>${escapeHTML(data.answer || `"${query}"와 유사한 코스 ${results.length}개를 찾았어요.`)}</p>`;
      const cards = `<div class="route-list">${results.map(routeCardHTML).join('')}</div>`;
      const el = appendBot(head + cards);

      el.querySelectorAll('[data-action="select"]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const id = Number(btn.dataset.routeId);
          const route = results.find((r) => Number(r.id) === id);

          if (route) {
            setSelectedRoute(route);
            location.hash = '#/preview';
          }
        });
      });
    } catch (err) {
      loading.remove();
      appendBot(`검색 중 오류가 발생했습니다: ${escapeHTML(err.message)}`);
    }
  }

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    ask(text);
    input.value = '';
  });

  root.querySelectorAll('.chip').forEach((c) => {
    c.addEventListener('click', () => ask(c.dataset.q));
  });

  let recorder = null;

  voiceBtn.addEventListener('click', async () => {
    if (recorder) {
      const current = recorder;
      recorder = null;
      voiceBtn.textContent = '⏳';
      voiceBtn.disabled = true;
      try {
        const wavBlob = await current.stop();
        const text = (await transcribeWithClova(wavBlob)).trim();
        if (text) {
          ask(text);
        } else {
          alert('인식된 음성이 없습니다. 더 또렷하게 말씀해주세요.');
        }
      } catch (err) {
        alert('음성 인식 오류: ' + err.message);
      } finally {
        voiceBtn.textContent = '🎙';
        voiceBtn.disabled = false;
      }
      return;
    }

    try {
      recorder = await startRecorder({ sampleRate: 16000, maxSeconds: 15 });
      voiceBtn.textContent = '🔴';
      voiceBtn.title = '녹음 중 — 다시 클릭하면 전사';
    } catch (err) {
      const msg =
        err.name === 'NotAllowedError'
          ? '마이크 권한이 거부됐습니다. 브라우저 설정에서 마이크를 허용해주세요.'
          : err.name === 'NotFoundError'
          ? '마이크를 찾을 수 없습니다. 마이크가 연결되어 있는지 확인해주세요.'
          : '녹음 시작 오류: ' + err.message;
      alert(msg);
      recorder = null;
    }
  });

  appendBot(
    '안녕하세요! 어떤 모양의 아트런 코스를 찾고 계신가요? 예) "하트 모양", "강아지 같은 코스 5km"'
  );
}
