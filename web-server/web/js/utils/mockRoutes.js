// 더미 RAG 데이터셋. 실제 서비스에서는 임베딩 검색 API 호출로 교체.

function generateHeart(center, scale = 0.00045, samples = 200) {
  const points = [];
  for (let i = 0; i <= samples; i++) {
    const t = (i / samples) * Math.PI * 2;
    const x = 16 * Math.sin(t) ** 3;
    const y =
      13 * Math.cos(t) -
      5 * Math.cos(2 * t) -
      2 * Math.cos(3 * t) -
      Math.cos(4 * t);
    points.push({
      lat: center.lat + y * scale,
      lon: center.lon + x * scale,
    });
  }
  return points;
}

function generateStar(center, peaks = 5, outer = 0.0045, inner = 0.0018) {
  const out = [];
  const total = peaks * 2;
  for (let i = 0; i <= total; i++) {
    const angle = (i / total) * Math.PI * 2 - Math.PI / 2;
    const r = i % 2 === 0 ? outer : inner;
    out.push({
      lat: center.lat + r * Math.sin(angle),
      lon: center.lon + r * Math.cos(angle),
    });
  }
  return out;
}

function generateCircle(center, radius = 0.0035, segments = 100) {
  const out = [];
  for (let i = 0; i <= segments; i++) {
    const t = (i / segments) * Math.PI * 2;
    out.push({
      lat: center.lat + radius * Math.sin(t),
      lon: center.lon + radius * Math.cos(t),
    });
  }
  return out;
}

function generateDog(center, scale = 0.003) {
  const path = [
    [0.0, 0.0], [0.5, 0.3], [1.0, 0.5], [1.6, 0.6], [2.0, 0.4],
    [2.4, 0.8], [2.6, 1.4], [2.4, 1.8], [2.0, 1.6], [1.6, 1.4],
    [1.0, 1.2], [0.5, 1.0], [0.2, 1.4], [0.0, 1.2], [-0.2, 0.8],
    [-0.1, 0.4], [0.0, 0.0],
  ];
  return path.map(([x, y]) => ({
    lat: center.lat + y * scale,
    lon: center.lon + x * scale,
  }));
}

export const mockRoutes = [
  {
    id: 'r1',
    name: '한강 하트 코스',
    keywords: ['하트', 'heart', '러브', '사랑'],
    location: '서울 서초구 반포한강공원',
    difficulty: '쉬움',
    similarity: 0.92,
    description: '반포한강공원 일대를 돌며 그리는 하트 모양 코스. 야경과 함께 달리기 좋습니다.',
    points: generateHeart({ lat: 37.5125, lon: 126.9966 }),
  },
  {
    id: 'r2',
    name: '남산 별 코스',
    keywords: ['별', 'star', '스타'],
    location: '서울 중구 남산공원',
    difficulty: '중간',
    similarity: 0.88,
    description: '남산 둘레길을 따라 5개의 꼭짓점을 그리는 별 모양 코스.',
    points: generateStar({ lat: 37.5512, lon: 126.9908 }),
  },
  {
    id: 'r3',
    name: '석촌호수 동그라미 코스',
    keywords: ['동그라미', '원', 'circle', '둥근'],
    location: '서울 송파구 석촌호수',
    difficulty: '쉬움',
    similarity: 0.97,
    description: '석촌호수를 한 바퀴 도는 깔끔한 원형 코스. 입문자 추천.',
    points: generateCircle({ lat: 37.5092, lon: 127.1015 }),
  },
  {
    id: 'r4',
    name: '여의도 강아지 코스',
    keywords: ['강아지', 'dog', '개', '댕댕이'],
    location: '서울 영등포구 여의도공원',
    difficulty: '중간',
    similarity: 0.81,
    description: '여의도공원 주변을 따라 그려지는 강아지 실루엣 코스.',
    points: generateDog({ lat: 37.524, lon: 126.92 }),
  },
];

export function searchRoutes(query) {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  return mockRoutes
    .map((r) => {
      const keywordMatch = r.keywords.some(
        (k) => q.includes(k.toLowerCase()) || k.toLowerCase().includes(q)
      );
      const nameMatch = r.name.toLowerCase().includes(q);
      const score = keywordMatch ? 1 : nameMatch ? 0.6 : 0;
      return { route: r, score };
    })
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .map((x) => x.route);
}
