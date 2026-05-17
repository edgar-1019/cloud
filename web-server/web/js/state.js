const listeners = new Set();

const state = {
  selectedRoute: null,
  uploadedRoutes: [],
};

export function getState() {
  return state;
}

export function setSelectedRoute(route) {
  state.selectedRoute = route;
  emit();
}

export function addUploadedRoute(route) {
  state.uploadedRoutes.unshift(route);
  emit();
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function emit() {
  listeners.forEach((fn) => fn(state));
}
