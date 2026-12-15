/* CRAFTSCOPE frontend config. This is the only file to edit when the backend is ready. */
window.CRAFT_CONFIG = {
  API_BASE: "",          // "" = same origin. Example: "http://localhost:8000"
  USE_MOCK: true,        // true = SAMPLE data from js/mock/mock-data.js. Set false for the real backend.
  TIMEOUT_MS: 10000,
  PAGE_SIZE: 10,

  // PROPOSED paths. The backend does not serve them yet. Change them here if the backend differs.
  ENDPOINTS: {
    search: "/api/search",
    suggest: "/api/suggest",
    document: "/api/documents/{id}"
  },

  // Turn a flag on ONLY when the backend supports it.
  // In mock mode, autocomplete and documentDetails work from sample data. Semantic never does.
  FEATURES: {
    semantic: false,
    autocomplete: false,
    documentDetails: false
  }
};