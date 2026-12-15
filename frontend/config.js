// Configure the FastAPI backend URL.
(function initConfig() {
  const RENDER_API_URL = "https://advanced-database-student-management-1.onrender.com";

  const isLocalHost =
    window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1" ||
    window.location.protocol === "file:";

  const defaultBase = isLocalHost ? "http://localhost:8000" : RENDER_API_URL;

  window.APP_CONFIG = {
    API_BASE_URL: defaultBase.replace(/\/+$/, ""),
  };
})();
