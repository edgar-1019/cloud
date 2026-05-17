export function waitForNaver(timeout = 5000) {
  return new Promise((resolve, reject) => {
    if (typeof naver !== 'undefined' && naver.maps) return resolve(window.naver);
    const start = Date.now();
    const id = setInterval(() => {
      if (typeof naver !== 'undefined' && naver.maps) {
        clearInterval(id);
        resolve(window.naver);
      } else if (Date.now() - start > timeout) {
        clearInterval(id);
        reject(new Error('네이버 지도 API 로드에 실패했습니다. ncpKeyId 또는 도메인 등록을 확인하세요.'));
      }
    }, 100);
  });
}

export function createMap(containerEl, opts = {}) {
  return new naver.maps.Map(containerEl, {
    center: new naver.maps.LatLng(opts.lat ?? 37.5665, opts.lng ?? 126.978),
    zoom: opts.zoom ?? 13,
  });
}

export function normalizeRoutePoints(points = []) {
  if (!Array.isArray(points)) return [];

  return points
    .map((point) => {
      if (Array.isArray(point)) {
        return {
          lat: Number(point[0]),
          lng: Number(point[1]),
        };
      }

      if (point && typeof point === 'object') {
        return {
          lat: Number(point.lat ?? point.latitude),
          lng: Number(point.lng ?? point.lon ?? point.longitude),
        };
      }

      return null;
    })
    .filter((point) => (
      point &&
      Number.isFinite(point.lat) &&
      Number.isFinite(point.lng)
    ));
}

export function drawRoute(map, points, options = {}) {
  const normalizedPoints = normalizeRoutePoints(points);

  if (!normalizedPoints.length) return null;

  const path = normalizedPoints.map((p) => new naver.maps.LatLng(p.lat, p.lng));
  const polyline = new naver.maps.Polyline({
    map,
    path,
    strokeColor: options.strokeColor ?? '#03c75a',
    strokeOpacity: 0.9,
    strokeWeight: options.strokeWeight ?? 5,
  });
  const startMarker = new naver.maps.Marker({
    map,
    position: path[0],
    icon: {
      content:
        '<div style="background:#2ecc71;color:#fff;padding:2px 8px;border-radius:10px;font-size:12px;font-weight:600;box-shadow:0 1px 3px rgba(0,0,0,.3);">START</div>',
      anchor: new naver.maps.Point(20, 10),
    },
  });
  const endMarker = new naver.maps.Marker({
    map,
    position: path[path.length - 1],
    icon: {
      content:
        '<div style="background:#e74c3c;color:#fff;padding:2px 8px;border-radius:10px;font-size:12px;font-weight:600;box-shadow:0 1px 3px rgba(0,0,0,.3);">END</div>',
      anchor: new naver.maps.Point(15, 10),
    },
  });
  const bounds = new naver.maps.LatLngBounds(path[0], path[0]);
  path.forEach((p) => bounds.extend(p));
  map.autoResize();
  map.fitBounds(bounds, { top: 40, right: 40, bottom: 40, left: 40 });
  return { polyline, markers: [startMarker, endMarker] };
}

export function clearOverlays(layers) {
  if (!layers) return;
  layers.polyline?.setMap(null);
  layers.markers?.forEach((m) => m.setMap(null));
}
