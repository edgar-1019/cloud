import { renderHome } from './pages/home.js';
import { renderChat } from './pages/chat.js?v=20260512-map-route';
import { renderPreview } from './pages/preview.js?v=20260512-map-route';
import { renderUpload } from './pages/upload.js';

const routes = {
  home: renderHome,
  chat: renderChat,
  preview: renderPreview,
  upload: renderUpload,
};

function getRouteName() {
  const hash = location.hash.replace(/^#\/?/, '').split('/')[0];
  return routes[hash] ? hash : 'home';
}

function render() {
  const name = getRouteName();
  const root = document.getElementById('page-root');
  root.innerHTML = '';
  document.querySelectorAll('.nav-link').forEach((el) => {
    el.classList.toggle('active', el.dataset.route === name);
  });
  routes[name](root);
}

window.addEventListener('hashchange', render);
window.addEventListener('DOMContentLoaded', () => {
  if (!location.hash) location.hash = '#/home';
  else render();
});
