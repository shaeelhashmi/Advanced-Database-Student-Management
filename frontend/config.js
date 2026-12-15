// Configure the FastAPI backend URL.
// Update RENDER_API_URL after deploying the backend service to Render.
(function initConfig() {
  const RENDER_API_URL = "https://advanced-database-student-management-1.onrender.com";

  const params = new URLSearchParams(window.location.search);
  const queryApi = params.get("api");
  if (queryApi) {
    localStorage.setItem("portfolio_api_url", queryApi.replace(/\/+$/, ""));
  }

  const savedApi = localStorage.getItem("portfolio_api_url");
  const isLocalHost =
    window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1" ||
    window.location.protocol === "file:";

  const defaultBase = isLocalHost ? "http://localhost:8000" : RENDER_API_URL;

  window.APP_CONFIG = {
    API_BASE_URL: (savedApi || defaultBase).replace(/\/+$/, ""),
  };
})();

