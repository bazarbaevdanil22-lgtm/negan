async function authRequest(path, body) {
  const response = await fetch("/api/auth/" + path, body === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body),
  });
  if (response.status === 204) return;
  if (response.status === 404 && path === "analysis-settings") {
    throw new Error("Эта версия сервера не поддерживает настройки API. Откройте «Контур» на http://127.0.0.1:8007/.");
  }
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Проверьте введённые данные.");
  }
  return data;
}

function setAuthError(element, message = "") {
  ui.message(element, message);
  element.hidden = !message;
}

function bindSignIn(form) {
  const login = form.elements.login;
  const nameField = form.elements.name;
  const nameLabel = document.getElementById("registration-name-label");
  const password = form.elements.password;
  const title = document.getElementById("auth-title");
  const submit = document.getElementById("auth-submit");
  const error = document.getElementById("auth-error");
  const modes = [...document.querySelectorAll("[data-mode]")];
  let mode = "login";
  let requestedMode = mode;
  const moveIndicator = motion.indicator(document.querySelector(".auth-modes"), "[data-mode]", "x");
  moveIndicator(modes[0]);

  function updateFormLabels() {
    const registering = mode === "register";
    title.textContent = ui.t(registering ? "Создание аккаунта" : "Вход в аккаунт");
    submit.textContent = ui.t(registering ? "Зарегистрироваться" : "Войти");
  }
  document.addEventListener("negan-language-change", updateFormLabels);

  function setBusy(busy) {
    for (const control of [...form.elements, ...modes]) control.disabled = busy;
    nameField.disabled = busy || mode !== "register";
  }

  for (const button of modes) {
    button.addEventListener("click", () => {
      if (requestedMode === button.dataset.mode) return;
      requestedMode = button.dataset.mode;
      moveIndicator(button);
      motion.swap(form, () => {
        mode = button.dataset.mode;
        const registering = mode === "register";
        nameLabel.hidden = nameField.hidden = nameField.disabled = !registering;
        nameField.required = registering;
        updateFormLabels();
        password.autocomplete = registering ? "new-password" : "current-password";
        password.value = "";
        for (const option of modes) option.setAttribute("aria-pressed", String(option === button));
        setAuthError(error);
      });
    });
  }

  form.addEventListener("input", () => setAuthError(error));
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (mode !== requestedMode) return;
    const username = login.value.trim();
    const secret = password.value;
    const name = nameField.value.trim();
    if (mode === "register" && !name) {
      setAuthError(error, "Введите имя.");
      nameField.focus();
      return;
    }
    if (!username) {
      setAuthError(error, "Введите логин.");
      login.focus();
      return;
    }
    if (!secret.trim() || [...secret].length < 6) {
      setAuthError(error, secret.trim() ? "Пароль должен содержать минимум 6 символов." : "Введите пароль.");
      password.focus();
      return;
    }
    setAuthError(error);
    setBusy(true);
    try {
      const credentials = {login: username, password: secret};
      if (mode === "register") credentials.name = name;
      await authRequest(mode, credentials);
      location.replace("/");
    } catch (failure) {
      setBusy(false);
      setAuthError(error, failure instanceof TypeError ? "Не удалось связаться с сервером." : failure.message);
    }
  });

  const url = new URL(location.href);
  if (url.searchParams.has("google_error")) {
    const messages = new Map([
      ["unconfigured", "Вход через Google ещё не настроен."],
      ["expired", "Попытка входа устарела. Попробуйте снова."],
      ["cancelled", "Вход через Google отменён."],
    ]);
    setAuthError(error, messages.get(url.searchParams.get("google_error")) ?? "Не удалось войти через Google.");
    url.searchParams.delete("google_error");
    history.replaceState(null, "", url);
  }
}

function bindAccount(logout) {
  const name = document.getElementById("account-name");
  const error = document.getElementById("account-error");

  const setName = document.getElementById("edit-profile");
  const profileDialog = document.getElementById("profile-dialog");
  const profile = document.getElementById("profile-form");
  const password = document.getElementById("password-form");
  const analysis = document.getElementById("analysis-settings-form");
  const address = analysis.elements.api_url;
  const model = analysis.elements.model;
  const apiKey = analysis.elements.api_key;
  const remove = analysis.elements.remove_api_key;
  const analysisSubmit = analysis.querySelector('[type="submit"]');
  const analysisError = analysis.querySelector(".form-error");
  const analysisResult = document.getElementById("analysis-settings-result");
  let analysisSettingsLoaded = false;
  let displayName = "";

  function showAnalysisSettings(settings) {
    address.value = settings.api_url;
    model.value = settings.model;
    apiKey.value = "";
    remove.checked = false;
    document.getElementById("analysis-remove-key").hidden = !settings.has_api_key;
    document.getElementById("analysis-key-hint").textContent = ui.t(settings.has_api_key
      ? "Ключ сохранён. Оставьте поле пустым, чтобы сохранить ключ для текущего адреса."
      : "Введите ключ выбранного провайдера. При пустом поле используются настройки сервера.");
  }

  function greet(updatedName) {
    displayName = updatedName || "";
    name.textContent = displayName ? ui.t("Здравствуйте,") + " " + displayName + "!" : ui.t("Здравствуйте!");
  }

  document.addEventListener("negan-language-change", () => greet(displayName));

  authRequest("session").then(session => {
    if (session.login) greet(session.name);
    else location.replace("/");
  }).catch(() => setAuthError(error, "Не удалось проверить сессию."));

  setName.addEventListener("click", () => {
    profile.elements.name.value = displayName;
    password.reset();
    document.getElementById("password-result").hidden = true;
    for (const message of profileDialog.querySelectorAll(".form-error")) setAuthError(message);
    profileDialog.showModal();
    if (!analysisSettingsLoaded) {
      address.disabled = true;
      authRequest("analysis-settings").then(settings => {
        showAnalysisSettings(settings);
        if (!settings.api_url) address.value = "https://api.openai.com/v1";
        address.disabled = analysisSubmit.disabled = false;
        analysisSettingsLoaded = true;
      }).catch(failure => setAuthError(analysisError, failure.message));
    }
  });
  profileDialog.addEventListener("close", () => {
    password.reset();
    apiKey.value = "";
    remove.checked = false;
  });
  profile.addEventListener("submit", async event => {
    event.preventDefault();
    const field = profile.elements.name;
    const message = profile.querySelector(".form-error");
    const submit = profile.querySelector('[type="submit"]');
    if (!field.value.trim()) {
      setAuthError(message, "Введите имя.");
      return;
    }
    setAuthError(message);
    submit.disabled = true;
    try {
      const saved = await authRequest("profile", {name: field.value.trim()});
      greet(saved.name);
      await motion.close(profileDialog);
    } catch (failure) {
      setAuthError(message, failure.message);
    } finally {
      submit.disabled = false;
    }
  });

  analysis.addEventListener("submit", async event => {
    event.preventDefault();
    setAuthError(analysisError);
    analysisResult.textContent = "";
    analysisSubmit.disabled = true;
    try {
      const settings = await authRequest("analysis-settings", {
        api_url: address.value.trim(),
        model: model.value.trim(),
        api_key: apiKey.value.trim() || null,
        remove_api_key: remove.checked,
      });
      showAnalysisSettings(settings);
      analysisResult.textContent = ui.t("Настройки сохранены.");
    } catch (failure) {
      setAuthError(analysisError, failure.message);
    } finally {
      analysisSubmit.disabled = false;
    }
  });

  password.addEventListener("submit", async event => {
    event.preventDefault();
    const {current_password, new_password, confirmation} = password.elements;
    const message = password.querySelector(".form-error");
    const result = document.getElementById("password-result");
    const submit = password.querySelector('[type="submit"]');
    result.hidden = true;
    setAuthError(message);
    if (!new_password.value.trim() || [...new_password.value].length < 6) {
      setAuthError(message, "Новый пароль должен содержать минимум 6 символов.");
      return;
    }
    if (new_password.value !== confirmation.value) {
      setAuthError(message, "Новые пароли не совпадают.");
      confirmation.focus();
      return;
    }
    submit.disabled = true;
    try {
      await authRequest("password", {current_password: current_password.value, new_password: new_password.value});
      password.reset();
      result.hidden = false;
    } catch (failure) {
      setAuthError(message, failure.message);
    } finally {
      submit.disabled = false;
    }
  });

  logout.addEventListener("click", async () => {
    logout.disabled = true;
    setAuthError(error);
    try {
      await authRequest("logout", {});
      location.replace("/");
    } catch {
      logout.disabled = false;
      setAuthError(error, "Не удалось завершить сессию. Попробуйте ещё раз.");
    }
  });
}

const authForm = document.getElementById("auth-form");
const logoutButton = document.getElementById("logout");
if (authForm) bindSignIn(authForm);
if (logoutButton) bindAccount(logoutButton);
