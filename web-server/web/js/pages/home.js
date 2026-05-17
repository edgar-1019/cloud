export function renderHome(root) {
  root.innerHTML = `
    <section class="page page-home">
      <div class="hero">
        <h1>🏃 ArtRun</h1>
        <p class="lede">달리기로 그림을 그리고, 다른 사람의 그림 위를 달리세요.</p>
        <div class="hero-actions">
          <a class="btn btn-primary" href="#/chat">코스 찾기</a>
          <a class="btn btn-ghost" href="#/upload">내 경로 업로드</a>
        </div>
      </div>
      <div class="cards">
        <div class="card">
          <div class="card-emoji">💬</div>
          <h3>키워드로 코스 검색</h3>
          <p>"하트", "별", "강아지" 등 원하는 모양을 입력하면 LLM이 어울리는 코스를 추천합니다.</p>
        </div>
        <div class="card">
          <div class="card-emoji">🗺️</div>
          <h3>네이버 지도 미리보기</h3>
          <p>선택한 코스를 지도 위에서 확인하고 GPX 파일로 내려받아 카카오 자전거맵에서 따라 달리세요.</p>
        </div>
        <div class="card">
          <div class="card-emoji">📤</div>
          <h3>내 경로 공유</h3>
          <p>Strava·가민·카카오에서 내보낸 GPX를 올리면 VLM이 모양 유사도를 평가하고 다른 러너들이 검색할 수 있습니다.</p>
        </div>
      </div>
    </section>
  `;
}
