(() => {
  const requested = new URLSearchParams(location.search).get("lang");
  if (["uz", "ru", "en"].includes(requested)) document.documentElement.lang = requested;
  try {
    const language = requested ?? localStorage.getItem("negan-language");
    const theme = localStorage.getItem("negan-theme");
    if (["uz", "ru", "en"].includes(language)) document.documentElement.lang = language;
    if (theme === "dark") document.documentElement.dataset.theme = "dark";
  } catch {
    // The default interface works when browser storage is unavailable.
  }
})();
