const API_BASE = '/api';

async function readError(res) {
  const text = await res.text().catch(() => '');

  try {
    const data = JSON.parse(text);
    return data.detail || data.error || text || `${res.status} ${res.statusText}`;
  } catch {
    return text || `${res.status} ${res.statusText}`;
  }
}

export async function searchRoutesApi(query, topK = 5) {
  const params = new URLSearchParams({
    query,
    top_k: String(topK),
  });

  const res = await fetch(`${API_BASE}/search-routes?${params.toString()}`);

  if (!res.ok) {
    throw new Error(await readError(res));
  }

  return res.json();
}

export async function recommendRoutesApi(message, topK = 3) {
  const res = await fetch(`${API_BASE}/recommend-routes`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      message,
      top_k: topK,
    }),
  });

  if (!res.ok) {
    throw new Error(await readError(res));
  }

  return res.json();
}

export async function uploadGpxApi({
  file,
  title,
  area,
  shape,
  courseType,
  tags,
  description,
  sourceUrl,
}) {
  const form = new FormData();

  form.append('file', file);

  if (title) form.append('title', title);
  if (area) form.append('area', area);
  if (shape) form.append('shape', shape);
  if (courseType) form.append('course_type', courseType);
  if (tags) form.append('tags', tags);
  if (description) form.append('description', description);
  if (sourceUrl) form.append('source_url', sourceUrl);

  const res = await fetch(`${API_BASE}/upload-gpx`, {
    method: 'POST',
    body: form,
  });

  if (!res.ok) {
    throw new Error(await readError(res));
  }

  return res.json();
}

export async function getRouteApi(routeId) {
  const res = await fetch(`${API_BASE}/routes/${routeId}`);

  if (!res.ok) {
    throw new Error(await readError(res));
  }

  return res.json();
}
