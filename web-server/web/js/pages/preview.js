import { getState, subscribe } from '../state.js';
import { getRouteApi } from '../utils/api.js';
import {
  clearOverlays,
  createMap,
  drawRoute,
  normalizeRoutePoints,
  waitForNaver,
} from '../utils/naverMap.js?v=20260512-map-route';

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

function formatKm(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '-';
  return `${Number(value).toFixed(2)} km`;
}

function formatSimilarity(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '-';
  const score = Number(value);
  return `${Math.round(score > 1 ? score : score * 100)}%`;
}

function imageUrl(route) {
  const rawUrl =
    route?.rendered_image_url ||
    route?.image_url ||
    route?.preview_image ||
    route?.shape_image ||
    route?.imagePath;

  if (!rawUrl) return null;

  return rawUrl.startsWith('/')
    ? `/api${rawUrl}`
    : rawUrl;
}

function downloadUrl(route) {
  if (!route?.id) return null;
  return `/api/routes/${route.id}/download`;
}

export function renderPreview(root) {
  root.innerHTML = `
    <section class="page page-preview">
      <div class="preview-card">
        <header class="preview-head">
          <div>
            <h2 id="route-name">코스를 선택하세요</h2>
            <p id="route-meta" class="muted">"코스 찾기"에서 코스를 선택하면 여기에 표시됩니다.</p>
          </div>
          <div class="preview-actions">
            <button id="download-btn" class="btn btn-primary btn-sm" disabled>GPX 다운로드</button>
            <button id="image-btn" class="btn btn-ghost btn-sm" disabled>이미지 열기</button>
          </div>
        </header>
        <div id="preview-map" class="map">
          <div class="placeholder">선택된 코스가 없습니다.</div>
        </div>
      </div>
    </section>
  `;

  const nameEl = root.querySelector('#route-name');
  const metaEl = root.querySelector('#route-meta');
  const dlBtn = root.querySelector('#download-btn');
  const imageBtn = root.querySelector('#image-btn');
  const mapEl = root.querySelector('#preview-map');

  let selected = null;
  let map = null;
  let overlays = null;
  let renderSeq = 0;

  function routeCoordinates(route) {
    return normalizeRoutePoints(
      route?.coordinates || route?.route?.coordinates || []
    );
  }

  async function routeWithCoordinates(route) {
    if (!route?.id || routeCoordinates(route).length) {
      return route;
    }

    try {
      const detail = await getRouteApi(route.id);
      return {
        ...route,
        ...detail,
      };
    } catch (err) {
      console.warn('Failed to fetch route detail:', err);
      return route;
    }
  }

  async function renderRouteMap(route, seq) {
    mapEl.innerHTML = '<div class="placeholder">지도를 불러오는 중입니다.</div>';

    const routeDetail = await routeWithCoordinates(route);

    if (seq !== renderSeq) return;

    const points = routeCoordinates(routeDetail);

    if (!points.length) {
      mapEl.innerHTML = '<div class="placeholder">지도 표시용 좌표 데이터가 없습니다. 백엔드 응답에 coordinates가 포함되어야 합니다.</div>';
      return;
    }

    try {
      await waitForNaver();

      if (seq !== renderSeq) return;

      mapEl.innerHTML = '';
      clearOverlays(overlays);
      map = createMap(mapEl, {
        lat: points[0].lat,
        lng: points[0].lng,
        zoom: 13,
      });
      overlays = drawRoute(map, points, {
        strokeColor: '#03c75a',
        strokeWeight: 6,
      });
    } catch (err) {
      mapEl.innerHTML = '<div class="placeholder">네이버 지도 SDK를 확인해주세요.</div>';
    }
  }

  function applyRoute(route) {
    selected = route;
    console.log('selected route', selected);
    const seq = ++renderSeq;
    clearOverlays(overlays);
    overlays = null;
    map = null;

    if (!route) {
      nameEl.textContent = '코스를 선택하세요';
      metaEl.textContent = '"코스 찾기"에서 코스를 선택하면 여기에 표시됩니다.';
      dlBtn.disabled = true;
      imageBtn.disabled = true;
      mapEl.innerHTML = '<div class="placeholder">선택된 코스가 없습니다.</div>';
      return;
    }

    const title = getRouteTitle(route);
    const area = route.area || '위치 정보 없음';
    const dist = formatKm(route.distance_km);
    const sim = formatSimilarity(route.similarity);
    const difficulty = route.estimated_difficulty || '-';
    const img = imageUrl(route);

    nameEl.textContent = title;
    metaEl.innerHTML =
      `📍 ${escapeHTML(area)} · ${escapeHTML(dist)} · 유사도 <strong>${escapeHTML(sim)}</strong> · 난이도 ${escapeHTML(difficulty)}`;
    dlBtn.disabled = !route.id;
    imageBtn.disabled = !img;

    renderRouteMap(route, seq);
  }

  dlBtn.addEventListener('click', () => {
    const url = downloadUrl(selected);
    if (!url) return;
    window.location.href = url;
  });

  imageBtn.addEventListener('click', () => {
    const url = imageUrl(selected);
    if (!url) return;
    window.open(url, '_blank');
  });

  const unsub = subscribe((s) => applyRoute(s.selectedRoute));
  window.addEventListener('hashchange', () => unsub(), { once: true });

  applyRoute(getState().selectedRoute);
}
