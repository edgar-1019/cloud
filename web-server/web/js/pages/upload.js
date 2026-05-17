import { parseGPX, totalDistanceMeters } from '../utils/gpx.js';
import { waitForNaver, createMap, drawRoute, clearOverlays } from '../utils/naverMap.js';
import { addUploadedRoute, getState, subscribe } from '../state.js';
import { uploadGpxApi } from '../utils/api.js';

function escapeHTML(value) {
  return String(value ?? '').replace(/[&<>'"]/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    "'": '&#39;',
    '"': '&quot;',
  }[c]));
}

function getRouteTitle(route) {
  return route.title || route.route_name || route.file_name || `Route #${route.id}`;
}

export function renderUpload(root) {
  root.innerHTML = `
    <section class="page page-upload">
      <div class="upload-grid">
        <div class="upload-form-card">
          <h2>내 아트런 경로 업로드</h2>
          <p class="muted">Strava / 가민 커넥트 / 카카오에서 GPX를 내보낸 뒤 업로드하세요.</p>
          <form id="upload-form" class="form">
            <label>
              모양 키워드
              <input type="text" id="up-keyword" placeholder="예: 하트, 별, 강아지" />
            </label>
            <label>
              코스 이름 / 위치
              <input type="text" id="up-name" placeholder="예: 한강 하트 코스" />
            </label>
            <label>
              지역
              <input type="text" id="up-area" placeholder="예: 서울 서초구 반포한강공원" />
            </label>
            <label>
              태그
              <input type="text" id="up-tags" placeholder="예: 초보,도심,아트런" />
            </label>
            <label>
              설명
              <input type="text" id="up-description" placeholder="예: 한강 주변을 도는 하트 모양 코스" />
            </label>
            <label class="file-drop">
              <input type="file" id="up-file" accept=".gpx,application/gpx+xml,application/xml,text/xml" />
              <span id="up-file-label">GPX 파일을 선택하거나 드래그하세요</span>
            </label>
            <p id="up-status" class="muted">아직 업로드된 파일이 없습니다.</p>
            <button type="submit" id="up-submit" class="btn btn-primary" disabled>경로 저장</button>
          </form>
        </div>
        <div class="upload-preview-card">
          <h3>지도 미리보기</h3>
          <div id="up-map" class="map small">
            <div class="placeholder">GPX를 업로드하면 여기에 미리보기가 표시됩니다.</div>
          </div>
        </div>
      </div>
      <div class="my-routes">
        <h3 id="my-routes-title">내가 올린 경로 (0)</h3>
        <div class="route-list" id="my-route-list"></div>
      </div>
    </section>
  `;

  const fileInput = root.querySelector('#up-file');
  const fileLabel = root.querySelector('#up-file-label');
  const status = root.querySelector('#up-status');
  const submit = root.querySelector('#up-submit');
  const form = root.querySelector('#upload-form');
  const mapEl = root.querySelector('#up-map');
  const listEl = root.querySelector('#my-route-list');
  const titleEl = root.querySelector('#my-routes-title');

  let map = null;
  let layers = null;
  let parsedPoints = null;
  let selectedFile = null;

  async function ensureMap() {
    if (map) return;
    try {
      await waitForNaver();
      mapEl.innerHTML = '';
      map = createMap(mapEl);
    } catch (err) {
      mapEl.innerHTML = `<div class="placeholder">${escapeHTML(err.message)}</div>`;
    }
  }

  function renderList() {
    const routes = getState().uploadedRoutes;
    titleEl.textContent = `내가 올린 경로 (${routes.length})`;
    if (!routes.length) {
      listEl.innerHTML = '<p class="muted">아직 올린 경로가 없습니다.</p>';
      return;
    }

    listEl.innerHTML = routes
      .map((r) => {
        const km = r.distance_km !== undefined && r.distance_km !== null
          ? Number(r.distance_km).toFixed(2)
          : '-';
        const when = r.created_at
          ? new Date(r.created_at).toLocaleString('ko-KR')
          : new Date(r.uploadedAt ?? Date.now()).toLocaleString('ko-KR');
        const shape = r.shape || r.keyword || '-';
        const title = getRouteTitle(r);
        return `
          <article class="route-card">
            <div class="route-card-head">
              <h4>${escapeHTML(title)}</h4>
              <span class="badge sim">저장 완료</span>
            </div>
            <p class="route-meta">🏷 ${escapeHTML(shape)} · ${escapeHTML(km)} km · ${escapeHTML(when)}</p>
          </article>
        `;
      })
      .join('');
  }

  fileInput.addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    selectedFile = file;
    fileLabel.textContent = file.name;

    try {
      const text = await file.text();
      parsedPoints = parseGPX(text);
      if (!parsedPoints.length) throw new Error('GPX에서 좌표를 찾을 수 없습니다.');
      const km = (totalDistanceMeters(parsedPoints) / 1000).toFixed(2);
      status.textContent = `포인트 ${parsedPoints.length.toLocaleString()}개 · 총 ${km} km`;
      await ensureMap();
      clearOverlays(layers);
      if (map) layers = drawRoute(map, parsedPoints);
      submit.disabled = false;
    } catch (err) {
      status.textContent = `오류: ${err.message}`;
      parsedPoints = null;
      selectedFile = null;
      submit.disabled = true;
    }
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!selectedFile) return;

    const keyword = root.querySelector('#up-keyword').value.trim();
    const name = root.querySelector('#up-name').value.trim();
    const area = root.querySelector('#up-area').value.trim();
    const tags = root.querySelector('#up-tags').value.trim();
    const description = root.querySelector('#up-description').value.trim();

    submit.disabled = true;
    status.textContent = '서버에 업로드하고 CLIP 임베딩을 생성하는 중입니다...';

    try {
      const route = await uploadGpxApi({
        file: selectedFile,
        title: name,
        area,
        shape: keyword,
        courseType: keyword ? '모양런' : undefined,
        tags,
        description,
      });

      addUploadedRoute(route);
      status.textContent = `"${getRouteTitle(route)}" 저장 완료!`;
      form.reset();
      fileLabel.textContent = 'GPX 파일을 선택하거나 드래그하세요';
      parsedPoints = null;
      selectedFile = null;
      clearOverlays(layers);
      layers = null;
    } catch (err) {
      status.textContent = `업로드 오류: ${err.message}`;
      submit.disabled = false;
    }
  });

  const unsub = subscribe(() => renderList());
  window.addEventListener('hashchange', () => unsub(), { once: true });

  ensureMap();
  renderList();
}
