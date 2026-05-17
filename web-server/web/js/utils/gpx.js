export function parseGPX(xmlText) {
  const parser = new DOMParser();
  const xml = parser.parseFromString(xmlText, 'application/xml');
  if (xml.querySelector('parsererror')) {
    throw new Error('GPX 파일 파싱에 실패했습니다.');
  }
  const collect = (tag) => {
    const nodes = xml.getElementsByTagName(tag);
    const out = [];
    for (let i = 0; i < nodes.length; i++) {
      const lat = parseFloat(nodes[i].getAttribute('lat'));
      const lon = parseFloat(nodes[i].getAttribute('lon'));
      if (!isNaN(lat) && !isNaN(lon)) out.push({ lat, lon });
    }
    return out;
  };
  let points = collect('trkpt');
  if (!points.length) points = collect('rtept');
  if (!points.length) points = collect('wpt');
  return points;
}

export function haversineMeters(a, b) {
  const R = 6371000;
  const toRad = (d) => (d * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLon = toRad(b.lon - a.lon);
  const lat1 = toRad(a.lat);
  const lat2 = toRad(b.lat);
  const x =
    Math.sin(dLat / 2) ** 2 +
    Math.sin(dLon / 2) ** 2 * Math.cos(lat1) * Math.cos(lat2);
  return 2 * R * Math.asin(Math.sqrt(x));
}

export function totalDistanceMeters(points) {
  let d = 0;
  for (let i = 1; i < points.length; i++) {
    d += haversineMeters(points[i - 1], points[i]);
  }
  return d;
}

export function pointsToGPX(points, name = 'ArtRun Route') {
  const escape = (s) =>
    String(s).replace(/[<>&"]/g, (c) =>
      ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' }[c])
    );
  const trkpts = points
    .map((p) => `      <trkpt lat="${p.lat}" lon="${p.lon}"></trkpt>`)
    .join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="ArtRun" xmlns="http://www.topografix.com/GPX/1/1">
  <trk>
    <name>${escape(name)}</name>
    <trkseg>
${trkpts}
    </trkseg>
  </trk>
</gpx>`;
}
