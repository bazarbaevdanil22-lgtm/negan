const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const iconPaths = {
  profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2"/>',
  telegram: '<path d="m22 2-7 20-4-9-9-4 20-7ZM22 2 11 13"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7 8 6 8-6"/>',
  logo: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  list: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8m-8 4h8m-8 4h6"/>',
  upload: '<path d="M12 16V4m-4 4 4-4 4 4M4 16v4h16v-4"/>',
  download: '<path d="M12 4v12m-4-4 4 4 4-4M4 16v4h16v-4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 4 4"/>',
  warning: '<path d="M10.3 4.9 3 18a1 1 0 0 0 .9 1.5h16.2A1 1 0 0 0 21 18L13.7 4.9a2 2 0 0 0-3.4 0ZM12 9v4m0 3h.01"/>',
  flag: '<path d="M5 21V4m0 1c5-5 9 4 15-1v10c-6 5-10-4-15 1"/>',
  smile: '<circle cx="12" cy="12" r="9"/><path d="M8 14a4 4 0 0 0 8 0M9 9h.01M15 9h.01"/>',
  spark: '<path d="m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z"/>',
};
function icon(name) {
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + iconPaths[name] + '</svg>';
}
const emotionStyle = {
  "Гнев": ["red", "#ef536b"], "Раздражение": ["orange", "#f18c52"],
  "Тревога/Страх": ["yellow", "#eeb940"], "Разочарование": ["purple", "#9a75e8"],
  "Удовлетворение": ["green", "#36b386"], "Нейтральность": ["blue", "#6488ed"],
};
const statusStyle = {"Новое": "blue", "В работе": "orange", "Решено": "green"};
const priorityStyle = {"Критический": "red", "Высокий": "orange", "Средний": "yellow", "Низкий": "green"};
const channels = ["Чат", "Email", "Звонок", "Соцсети"];
const categories = ["Технический сбой", "Оплата и возвраты", "Качество обслуживания", "Нарушение сроков", "Без жалобы"];
const pageSize = 8;
let dateShort, dateTime, number;
function updateFormats() {
  dateShort = new Intl.DateTimeFormat(ui.locale, {day: "numeric", month: "short", timeZone: "Asia/Tashkent"});
  dateTime = new Intl.DateTimeFormat(ui.locale, {dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Tashkent"});
  number = new Intl.NumberFormat(ui.locale);
  $("#today").textContent = new Intl.DateTimeFormat(ui.locale, {
    day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Tashkent",
  }).format(new Date());
}
updateFormats();
const filterForm = $("#filters");
const dashboardSource = $("#dashboard-source");
const insightsPeriod = $("#insights-period");
const insightsRefresh = $("#insights-refresh");
let insightsRequest = 0;
let latestInsights;
let dashboardVersion = 0;
let offset = 0;
let requestVersion = 0;
let debounce;
let toastTimer;
let chartInstances = [];
let lastSummary;
let latestSummary;
const moveNavIndicator = motion.indicator($(".site-navigation nav"), "[data-view]", "x", {fixedCorners: true});
moveNavIndicator($('[data-view="overview"]'));
let lastAppeals;
let latestAppeals;
let latestBots;
let pendingRefresh;
let activeView = "overview";
let botsVersion = 0;

function safe(value) {
  const container = document.createElement("span");
  container.textContent = String(value);
  return container.innerHTML;
}
function pill(text, color) {
  return '<span class="pill ' + color + '">' + safe(ui.t(text)) + '</span>';
}
async function api(path, options) {
  const response = await fetch(path, {cache: "no-store", ...options});
  if (response.status === 401) location.replace("/");
  if (response.status === 204) return;
  if (response.ok) return response.json();
  const body = await response.json().catch(() => ({}));
  throw new Error(typeof body.detail === "string" ? body.detail
    : response.status === 422 ? "Проверьте заполнение полей." : "Не удалось выполнить запрос.");
}
function notify(message) {
  const toast = $("#toast");
  ui.message(toast, message);
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {toast.hidden = true;}, 4200);
}
function optionLabel(select, value) {
  return ui.t(select.id === "filter-channel" && value === "Email" ? "Почта" : value);
}
function options(select, values) {
  values.forEach(value => select.add(new Option(optionLabel(select, value), value)));
}
function query() {
  return new URLSearchParams([...new FormData(filterForm)].filter(([, value]) => value.trim()));
}
function renderSummary(data) {
  latestSummary = data;
  const snapshot = JSON.stringify(data);
  if (snapshot === lastSummary) return;
  const firstSummary = lastSummary === undefined;
  lastSummary = snapshot;
  const percent = value => value === null ? "—" : number.format(value) + "%";
  const metrics = [
    ["Всего обращений", number.format(data.total), "За всё время", "list", "blue"],
    ["Доля жалоб", percent(data.complaint_rate), "От всех обращений", "flag", "orange"],
    ["Критические инциденты", number.format(data.critical), "Требуют внимания", "warning", "red"],
    ["Индекс удовлетворённости", percent(data.satisfaction), "Доля позитивных обращений", "smile", "green"],
  ];
  $("#metrics").innerHTML = metrics.map(([label, value, caption, symbol, color]) => {
    const content = '<span class="metric-icon ' + color + '">' + icon(symbol)
      + '</span><b>' + value + '</b><small>' + ui.t(caption) + '</small>';
    return symbol === "warning"
      ? '<button id="critical-metric" class="metric metric-link" type="button"><span class="metric-label">'
        + ui.t(label) + '</span>' + content + '</button>'
      : '<article class="metric"><h2>' + ui.t(label) + '</h2>' + content + '</article>';
  }).join("");
  if (firstSummary) motion.reveal($$("#metrics .metric"));
  $("#critical-metric").addEventListener("click", () => {
    filterForm.reset();
    if (dashboardSource.value) {
      filterForm.elements.channel.value = dashboardSource.value === "email" ? "Email" : "Telegram";
    }
    filterForm.elements.priority.value = "Критический";
    filterForm.elements.unresolved.checked = true;
    setView("journal");
  });
  $("#donut-count").textContent = number.format(data.total);
  const emotions = Object.keys(emotionStyle);
  $("#legend").innerHTML = emotions.map(label => '<li><i style="background:' + emotionStyle[label][1]
    + '"></i><span>' + ui.t(label) + '</span><b>' + (data.emotions[label] || 0) + '</b></li>').join("");
  const categoryLabels = Object.keys(data.categories);
  $("#category-empty").hidden = categoryLabels.length > 0;
  $("#category").hidden = categoryLabels.length === 0;
  if (!window.Chart) {
    if (!$("#charts-unavailable")) {
      const message = document.createElement("p");
      message.id = "charts-unavailable";
      message.className = "empty";
      message.textContent = "Графики недоступны. Проверьте подключение к CDN Chart.js.";
      $(".charts").before(message);
    }
    return;
  }
  chartInstances.forEach(chart => chart.destroy());
  Chart.defaults.font.family = "Inter, system-ui, sans-serif";
  const dark = document.documentElement.dataset.theme === "dark";
  Chart.defaults.color = dark ? "#b3c3dc" : "#596980";
  const gridColor = dark ? "#30415a" : "#ebeff6";
  const common = {responsive: true, maintainAspectRatio: false, animation: false, plugins: {legend: {display: false}}};
  chartInstances = [
    new Chart($("#trend"), {
      type: "line",
      data: {labels: Object.keys(data.days).map(day => dateShort.format(new Date(day + "T12:00:00+05:00"))),
        datasets: [{label: ui.t("Обращения"), data: Object.values(data.days), borderColor: "#356aff", backgroundColor: "#346aff15",
          tension: .3, fill: true, pointRadius: 3, pointBackgroundColor: "#fff", pointBorderWidth: 2}]},
      options: {...common, scales: {x: {grid: {display: false}}, y: {beginAtZero: true, ticks: {precision: 0}, grid: {color: gridColor}}}},
    }),
    new Chart($("#emotion"), {
      type: "doughnut",
      data: {labels: data.total ? emotions.map(ui.t) : [ui.t("Нет данных")], datasets: [{
        data: data.total ? emotions.map(label => data.emotions[label] || 0) : [1],
        backgroundColor: data.total ? emotions.map(label => emotionStyle[label][1]) : ["#e6edf7"],
        borderWidth: 0,
      }]},
      options: {...common, cutout: "75%", plugins: {...common.plugins, tooltip: {enabled: data.total > 0}}},
    }),
  ];
  if (categoryLabels.length) chartInstances.push(new Chart($("#category"), {
    type: "bar",
    data: {labels: categoryLabels.map(ui.t), datasets: [{label: ui.t("Жалобы"), data: Object.values(data.categories),
      backgroundColor: ["#376bec", "#6490f3", "#8cacfa", "#b0c7fb"], borderRadius: 5, maxBarThickness: 15}]},
    options: {...common, indexAxis: "y", scales: {x: {beginAtZero: true, ticks: {precision: 0}, grid: {color: gridColor}},
      y: {grid: {display: false}, ticks: {autoSkip: false, font: {size: 10}}}}},
  }));
}
async function loadAppeals() {
  const version = ++requestVersion;
  const params = query();
  params.set("limit", pageSize);
  params.set("offset", offset);
  const result = await api("/api/appeals?" + params);
  if (version !== requestVersion) return;
  if (offset && !result.items.length) {
    offset = 0;
    return loadAppeals();
  }
  latestAppeals = {result, offset};
  renderAppeals(result, offset);
}

function renderAppeals(result, offset) {
  const snapshot = JSON.stringify([ui.locale, offset, result]);
  if (snapshot === lastAppeals) return;
  lastAppeals = snapshot;
  const rows = $("#rows");
  rows.innerHTML = result.items.map(item => '<tr><td><span class="preview">' + safe(item.email_subject || item.text)
    + '</span><span class="customer">' + safe(item.customer || ui.t("Без имени")) + '</span></td><td>'
    + (item.channel === "Email" ? '<span class="email-channel">' + icon("mail") + 'Email</span>' : safe(ui.t(item.channel)))
    + '</td><td>' + pill(item.emotion, emotionStyle[item.emotion][0]) + '</td><td>' + safe(ui.t(item.category))
    + '</td><td>' + pill(item.priority, priorityStyle[item.priority]) + '</td><td>' + pill(item.status, statusStyle[item.status])
    + '</td><td>' + dateShort.format(new Date(item.created_at))
    + '</td><td><button class="icon-button" data-id="' + item.id + '" aria-label="' + ui.t("Открыть обращение №") + item.id
    + '">›</button></td></tr>').join("") || '<tr><td colspan="8" class="empty">' + ui.t("Обращения не найдены") + '</td></tr>';
  $("#journal-count").textContent = ui.t("Найдено обращений") + " · " + number.format(result.total);
  $("#range").textContent = result.total
    ? (offset + 1) + "–" + (offset + result.items.length) + " " + ui.t("из") + " " + number.format(result.total) : ui.t("0 обращений");
  $("#prev").disabled = offset === 0;
  $("#next").disabled = offset + pageSize >= result.total;
  $("#export").disabled = result.total === 0;
  $$("[data-id]", rows).forEach((button, index) => {
    const row = button.closest("tr");
    row.classList.add("ticket-row");
    row.addEventListener("click", () => showDetail(result.items[index]));
  });
}
async function loadDashboard() {
  const version = ++dashboardVersion;
  const source = dashboardSource.value;
  const data = await api("/api/dashboard" + (source ? "?source=" + source : ""));
  if (version === dashboardVersion) renderSummary(data);
}

function refresh(reportErrors = true) {
  if (pendingRefresh) return pendingRefresh;
  pendingRefresh = Promise.allSettled([loadAppeals(), loadDashboard()]).then(results => {
    if (reportErrors && results.some(result => result.status === "rejected")) {
      notify("Не удалось обновить данные. Проверьте, работает ли сервер.");
    }
  }).finally(() => {pendingRefresh = undefined;});
  return pendingRefresh;
}

function renderInsights(data) {
  $("#insights-points").replaceChildren(...data.points.map(point => {
    const item = document.createElement("li");
    item.textContent = point;
    return item;
  }));
  const message = {
    empty: "За этот период обращений нет.",
    unconfigured: "Локальная сводка. AI-провайдер можно подключить в профиле.",
    fallback: "AI-провайдер недоступен. Показана локальная сводка.",
  }[data.engine] || "";
  ui.message($("#insights-status"), message);
  $("#topics-status").textContent = data.topics.length
    ? (data.sample < data.total ? ui.t("Проанализировано обращений") + " · " + number.format(data.sample) : "")
    : ui.t("Повторяющиеся темы пока не найдены.");
  $("#topics-list").replaceChildren(...data.topics.map(topic => {
    const button = document.createElement("button");
    const detail = document.createElement("span");
    const style = {"Негатив": "negative", "Позитив": "positive"}[topic.sentiment] || "neutral";
    button.type = "button";
    button.className = "button secondary topic-" + style;
    detail.className = "topic-emotion";
    detail.textContent = number.format(topic.count) + " · " + ui.t(topic.emotion);
    button.append(topic.term, detail);
    button.addEventListener("click", () => {
      filterForm.reset();
      filterForm.elements.q.value = topic.term;
      const source = dashboardSource.value;
      if (source) filterForm.elements.channel.value = source === "email" ? "Email" : "Telegram";
      setView("journal");
    });
    return button;
  }));
}

async function loadInsights() {
  const request = ++insightsRequest;
  const query = new URLSearchParams({days: insightsPeriod.value});
  if (dashboardSource.value) query.set("source", dashboardSource.value);
  $("#insights-body").setAttribute("aria-busy", "true");
  insightsRefresh.disabled = true;
  ui.message($("#insights-status"), "Готовим сводку…");
  $("#insights-points").replaceChildren();
  $("#topics-list").replaceChildren();
  $("#topics-status").textContent = "";
  latestInsights = undefined;
  try {
    const data = await api("/api/insights?" + query);
    if (request === insightsRequest) {
      latestInsights = data;
      renderInsights(data);
    }
  } catch (error) {
    if (request === insightsRequest) ui.message($("#insights-status"), error.message);
  } finally {
    if (request === insightsRequest) {
      $("#insights-body").setAttribute("aria-busy", "false");
      insightsRefresh.disabled = false;
    }
  }
}
function search() {
  clearTimeout(debounce);
  offset = 0;
  requestVersion += 1;
  debounce = setTimeout(() => loadAppeals().catch(error => notify(error.message)), 140);
}
function highlighted(text, phrases) {
  if (!phrases.length) return safe(text);
  const escaped = [...phrases].sort((a, b) => b.length - a.length)
    .map(phrase => phrase.replace(/[.*+?^$\x7b\x7d()|[\]\\]/g, "\\$&"));
  return text.split(new RegExp("(" + escaped.join("|") + ")", "giu"))
    .map((part, index) => index % 2 ? "<mark>" + safe(part) + "</mark>" : safe(part)).join("");
}
const drawer = $("#detail-dialog");
const replyForm = $("#ticket-reply");
const replyTone = $("#reply-tone");
const detailStatus = $("#detail-status");
let openTicket;
let detailVersion = 0;
let ticketBusy = false;
let replyRequest;
let ticketCanReply = false;

function ticketError(message = "") {
  ui.message($("#ticket-error"), message);
  $("#ticket-error").hidden = !message;
}

function renderTicket(item) {
  $("#detail-title").textContent = ui.t("Обращение №") + item.id;
  $("#detail-meta").textContent = [item.customer || ui.t("Без имени"), item.email_sender, item.channel,
    dateTime.format(new Date(item.created_at))].filter(Boolean).join(" · ");
  detailStatus.value = item.status;
  const fields = [
    ["Эмоция", pill(item.emotion, emotionStyle[item.emotion][0])],
    ["Категория", safe(ui.t(item.category))],
    ["Приоритет", pill(item.priority, priorityStyle[item.priority])],
  ];
  $("#detail-body").innerHTML = '<div class="detail-labels">' + fields.map(([label, value]) =>
    "<div><small>" + ui.t(label) + "</small>" + value + "</div>").join("") + '</div>'
    + '<section><h3>' + safe(item.email_subject || ui.t("Текст обращения"))
    + '</h3><p class="detail-text">' + highlighted(item.text, item.triggers) + '</p></section>';
}

function renderHistory(messages) {
  const history = $("#ticket-history");
  const snapshot = JSON.stringify(messages);
  if (history.dataset.snapshot === snapshot) return;
  history.dataset.snapshot = snapshot;
  $("#history-empty").hidden = messages.length > 0;
  history.replaceChildren(...messages.map(message => {
    const entry = document.createElement("li");
    entry.className = "ticket-message " + message.direction;
    const label = document.createElement("strong");
    label.textContent = ui.t(message.direction === "outgoing" ? "Поддержка" : "Клиент");
    const time = document.createElement("time");
    time.dateTime = message.created_at;
    time.textContent = dateTime.format(new Date(message.created_at));
    const text = document.createElement("p");
    text.textContent = message.text;
    entry.append(label, time, text);
    return entry;
  }));
}

async function loadTicket(reportError = true) {
  const id = openTicket;
  if (id === undefined) return;
  const version = ++detailVersion;
  try {
    const detail = await api("/api/tickets/" + id);
    if (version !== detailVersion || ticketBusy) return;
    renderTicket(detail.ticket);
    renderHistory(detail.messages);
    detailStatus.disabled = false;
    replyForm.hidden = false;
    ticketCanReply = detail.can_reply;
    $("#ticket-send").hidden = !ticketCanReply;
    $("#reply-resolve").hidden = !ticketCanReply;
    $("#ticket-reply-unavailable").hidden = detail.can_reply;
  } catch (error) {
    if (reportError && version === detailVersion) ticketError(error.message);
  }
}

function showDetail(item) {
  openTicket = item.id;
  detailStatus.disabled = true;
  replyForm.hidden = true;
  ticketCanReply = false;
  $("#ticket-reply-unavailable").hidden = true;
  $("#ticket-result").textContent = "";
  ticketError();
  renderHistory([]);
  replyForm.reset();
  replyRequest = undefined;
  renderTicket(item);
  drawer.showModal();
  loadTicket();
}

async function ticketAction(action) {
  if (ticketBusy || openTicket === undefined) return;
  ticketBusy = true;
  detailVersion++;
  const controls = [detailStatus, $("[data-close]", drawer), ...replyForm.elements];
  controls.forEach(control => {control.disabled = true;});
  ticketError();
  $("#ticket-result").textContent = "";
  try {
    await action(openTicket);
  } catch (error) {
    ticketError(error.message);
  } finally {
    ticketBusy = false;
    controls.forEach(control => {control.disabled = false;});
    await loadTicket(false);
  }
}

drawer.addEventListener("cancel", event => {if (ticketBusy) event.preventDefault();});
drawer.addEventListener("close", () => {openTicket = undefined; detailVersion++;});
detailStatus.addEventListener("change", () => {
  const status = detailStatus.value;
  ticketAction(async id => {
    await postJSON("/api/tickets/" + id + "/status", {status});
    $("#ticket-result").textContent = ui.t("Статус сохранён.");
    refresh();
  });
});
$("#ticket-draft").addEventListener("click", () => {
  const field = replyForm.elements.text;
  if (field.value.trim() && !window.confirm(ui.t("Заменить введённый текст черновиком?"))) return;
  ticketAction(async id => {
    const result = $("#ticket-result");
    ui.message(result, "Готовим ответ…");
    result.classList.add("ai-pending");
    let draft;
    try {
      draft = await postJSON("/api/tickets/" + id + "/draft", {tone: replyTone.value});
    } finally {
      result.classList.remove("ai-pending");
      ui.message(result, "");
    }
    field.value = draft.text;
    replyRequest = undefined;
    if (draft.engine !== "ai") {
      ui.message(result, draft.engine === "fallback" ? "AI-провайдер недоступен. Показан локальный черновик."
        : "Локальный черновик. AI-провайдер можно подключить в профиле.");
    }
  });
});
$("#ticket-copy").addEventListener("click", async () => {
  const text = replyForm.elements.text.value.trim();
  if (!text) {ticketError("Введите текст ответа."); return;}
  ticketError();
  try {
    await navigator.clipboard.writeText(text);
    ui.message($("#ticket-result"), "Ответ скопирован.");
  } catch {
    replyForm.elements.text.select();
    ticketError("Текст выделен. Скопируйте его вручную.");
  }
});
replyForm.addEventListener("submit", event => {
  event.preventDefault();
  if (!ticketCanReply) return;
  const text = replyForm.elements.text.value.trim();
  if (!text) {ticketError("Введите текст ответа."); return;}
  const status = replyForm.elements.resolve.checked ? "Решено" : "В работе";
  if (replyRequest?.text !== text || replyRequest?.status !== status) {
    replyRequest = {text, status, request_id: crypto.randomUUID()};
  }
  ticketAction(async id => {
    await postJSON("/api/tickets/" + id + "/reply", replyRequest);
    replyForm.elements.text.value = "";
    replyForm.elements.resolve.checked = false;
    replyRequest = undefined;
    $("#ticket-result").textContent = ui.t("Ответ отправлен.");
    refresh();
  });
});

const views = {
  overview: ["Обзор", "Обзор обращений", "Эмоции, жалобы и динамика обращений из Telegram и Email."],
  journal: ["Журнал обращений", "Журнал обращений", "Поиск и фильтрация обращений из Telegram и Email."],
  integrations: ["Интеграции", "Интеграции", "Подключите Telegram-ботов, чтобы собирать обращения."],
  mail: ["Почта", "Почта", "Подключите ящики, чтобы анализировать входящие письма."],
};

let requestedView = activeView;

function setView(view) {
  const changed = view !== requestedView;
  requestedView = view;
  if (changed) motion.workspace($(".content"), () => applyView(view));
  else if (view === activeView) applyView(view);
}

function localizeView() {
  const [, title, subtitle] = views[activeView];
  $("#page-title").textContent = ui.t(title);
  $("#page-subtitle").textContent = ui.t(subtitle);
  $("#journal-heading").textContent = ui.t(activeView === "journal" ? "Все обращения" : "Последние обращения");
}

function applyView(view) {
  const changed = view !== activeView;
  activeView = view;
  const integrations = view === "integrations";
  const mail = view === "mail";
  $("#overview").hidden = view !== "overview";
  $("#journal").hidden = integrations || mail;
  $("#appeal-actions").hidden = integrations || mail;
  $("#integrations").hidden = !integrations;
  $("#mail").hidden = !mail;
  localizeView();
  $$("[data-view]").forEach(button => {
    const active = button.dataset.view === view;
    button.classList.toggle("active", active);
    if (active) {
      button.setAttribute("aria-current", "page");
      moveNavIndicator(button);
    }
    else button.removeAttribute("aria-current");
  });
  if (integrations) {loadBots(); loadAlertSettings();}
  else if (mail) loadMailboxes();
  else refresh();
  if (view === "overview") requestAnimationFrame(() => chartInstances.forEach(chart => chart.resize()));
  if (view === "overview" && changed) loadInsights();
  if (changed) window.scrollTo({top: 0, behavior: "instant"});
}
function bindForm(form, submit) {
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = $('button[type="submit"]', form);
    const errorNode = $(".form-error", form);
    const label = button.innerHTML;
    errorNode.hidden = true;
    button.disabled = true;
    button.textContent = ui.t("Обрабатываем…");
    try {
      await submit(new FormData(form));
    } catch (error) {
      ui.message(errorNode, error.message);
      errorNode.hidden = false;
    } finally {
      button.disabled = false;
      button.innerHTML = label;
    }
  });
}

function postJSON(path, data, method = "POST") {
  return api(path, {method, headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
}

const mailList = $("#mailboxes");
const mailFeedback = $("#mail-feedback");
const mailPath = "/api/mailboxes";
let mailboxes;
let mailSnapshot;
let mailRequest;
let mailUpdating = false;

function renderMailboxes() {
  if (!mailboxes) return;
  const snapshot = JSON.stringify([ui.locale, mailboxes]);
  if (snapshot === mailSnapshot) return;
  mailSnapshot = snapshot;
  const focused = mailList.contains(document.activeElement) ? document.activeElement : null;
  const focusId = focused?.closest("[data-mailbox]")?.dataset.mailbox;
  const focusAction = focused?.dataset.mailAction;
  mailList.innerHTML = mailboxes.map(box => {
    const status = box.pending ? "Синхронизация…" : box.error ? "Ошибка" : "Активен";
    return '<li class="mailbox" data-mailbox="' + box.id + '"><strong>' + safe(box.address) + '</strong>'
      + '<p>' + safe(box.host) + ' · ' + pill(status, box.error ? "red" : box.pending ? "blue" : "green") + '</p>'
      + (box.error ? '<p class="form-error">' + safe(ui.t(box.error)) + '</p>' : "")
      + (box.last_sync ? '<p>' + ui.t("Последняя проверка") + ' · ' + dateTime.format(new Date(box.last_sync)) + '</p>' : "")
      + '<div class="mailbox-actions"><button class="button secondary" data-mail-action="sync"'
      + (box.pending ? " disabled" : "") + '>' + ui.t("Синхронизировать сейчас") + '</button>'
      + '<button class="button quiet" data-mail-action="disconnect">' + ui.t("Отключить") + '</button></div>'
      + '<label class="check-field"><input type="checkbox" role="switch" data-mail-action="automatic"'
      + (box.automatic ? " checked" : "") + '> ' + ui.t("Автопроверка писем") + '</label></li>';
  }).join("");
  if (focusId && focusAction) {
    $("[data-mailbox='" + focusId + "'] [data-mail-action='" + focusAction + "']", mailList)?.focus({preventScroll: true});
  }
}

function loadMailboxes() {
  if (mailRequest) return mailRequest;
  if (!mailboxes) ui.message(mailFeedback, "Загрузка почтовых ящиков…");
  $("#mail-spinner").hidden = Boolean(mailboxes);
  mailList.setAttribute("aria-busy", "true");
  mailRequest = api(mailPath).then(result => {
    mailboxes = result;
    renderMailboxes();
    ui.message(mailFeedback, result.length ? "" : "Подключите первый почтовый ящик.");
  }).catch(error => ui.message(mailFeedback, error.message)).finally(() => {
    $("#mail-spinner").hidden = true;
    mailList.setAttribute("aria-busy", "false");
    mailRequest = undefined;
  });
  return mailRequest;
}

const mailForm = $("#mail-connect");
bindForm(mailForm, async data => {
  const host = String(data.get("host")).trim().toLowerCase();
  const password = String(data.get("password"));
  await postJSON(mailPath, {
    address: data.get("address"), host, port: Number(data.get("port")),
    password: host === "imap.gmail.com" ? password.replaceAll(" ", "") : password,
    automatic: data.has("automatic"),
  });
  mailForm.reset();
  await mailRequest;
  await loadMailboxes();
});

async function updateMailbox(control) {
  const {mailAction} = control.dataset;
  const path = mailPath + "/" + control.closest("[data-mailbox]").dataset.mailbox;
  if (mailUpdating) {
    if (mailAction === "automatic") control.checked = !control.checked;
    return;
  }
  mailUpdating = true;
  control.disabled = true;
  try {
    if (mailAction === "sync") await postJSON(path + "/sync", {});
    else if (mailAction === "automatic") await postJSON(path, {automatic: control.checked}, "PATCH");
    else await api(path, {method: "DELETE"});
    await mailRequest;
    await loadMailboxes();
  } catch (error) {
    if (mailAction === "automatic") control.checked = !control.checked;
    ui.message(mailFeedback, error.message);
  } finally {
    control.disabled = false;
    mailUpdating = false;
  }
}

mailList.addEventListener("click", event => {
  const control = event.target.closest("button[data-mail-action]");
  if (control) updateMailbox(control);
});
mailList.addEventListener("change", event => {
  if (event.target.matches("input[data-mail-action]")) updateMailbox(event.target);
});

const alertsForm = $("#alerts-form");
const alertTest = $("#alert-test");
let loadedAlertSettings = false;
let loadingAlertSettings = false;

function alertResult(message = "") {
  ui.message($("#alerts-result"), message);
}

async function loadAlertSettings() {
  if (loadedAlertSettings || loadingAlertSettings) return;
  loadingAlertSettings = true;
  try {
    const settings = await api("/api/bots/alerts");
    alertsForm.elements.chat_id.value = settings.chat_id ?? "";
    alertsForm.elements.enabled.checked = settings.enabled;
    $('button[type="submit"]', alertsForm).disabled = false;
    alertTest.disabled = !settings.chat_id;
    loadedAlertSettings = true;
  } catch (error) {
    alertResult(error.message);
  } finally {
    loadingAlertSettings = false;
  }
}

bindForm(alertsForm, async data => {
  alertResult();
  const chatId = data.get("chat_id").trim();
  const enabled = data.has("enabled");
  if (enabled && !chatId) throw new Error("Введите Telegram Chat ID.");
  if (chatId && (!/^\d+$/.test(chatId) || Number(chatId) < 1 || Number(chatId) >= 2 ** 52)) {
    throw new Error("Введите числовой ID личного чата Telegram.");
  }
  const settings = await postJSON("/api/bots/alerts", {chat_id: chatId ? Number(chatId) : null, enabled}, "PUT");
  alertTest.disabled = !settings.chat_id;
  alertResult("Настройки сохранены.");
});

alertTest.addEventListener("click", async () => {
  alertTest.disabled = true;
  alertResult();
  try {
    await postJSON("/api/bots/alerts/test", {});
    alertResult("Тестовое уведомление отправлено.");
  } catch (error) {
    alertResult(error.message);
  } finally {
    alertTest.disabled = !alertsForm.elements.chat_id.value.trim();
  }
});

function botRow(bot) {
  const row = document.createElement("li");
  row.className = "bot-row";
  const identity = document.createElement("strong");
  identity.textContent = "@" + bot.bot_username;
  const status = document.createElement("span");
  status.className = bot.is_active ? "bot-status bot-active" : "bot-status";
  status.textContent = ui.t(bot.is_active ? "Активен • Webhook установлен" : "Отключён");
  const count = document.createElement("span");
  count.className = "bot-count";
  count.textContent = ui.t("Обращений") + ": " + number.format(bot.ticket_count);
  row.append(identity, status, count);
  if (bot.is_active) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button secondary";
    button.textContent = ui.t("Отключить");
    button.setAttribute("aria-label", "Отключить @" + bot.bot_username);
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await postJSON("/api/bots/disconnect", {bot_id: bot.id});
        await loadBots();
        notify("Вебхук отключён.");
      } catch (error) {
        notify(error.message);
      } finally {
        button.disabled = false;
      }
    });
    row.append(button);
  }
  return row;
}

function renderBots(bots) {
  $("#bots-list").replaceChildren(...bots.map(botRow));
  $("#bots-status").textContent = bots.length ? "" : ui.t("Подключите первого Telegram-бота с помощью API-токена.");
}

async function loadBots() {
  const version = ++botsVersion;
  const status = $("#bots-status");
  if (!$("#bots-list").children.length) status.textContent = ui.t("Загружаем ботов…");
  try {
    const bots = await api("/api/bots");
    if (version !== botsVersion) return;
    latestBots = bots;
    renderBots(bots);
  } catch (error) {
    if (version === botsVersion) status.textContent = error.message;
  }
}

bindForm($("#bot-connect"), async data => {
  await postJSON("/api/bots/connect", {bot_token: data.get("bot_token").trim()});
  $("#bot-connect").reset();
  await loadBots();
  notify("Бот подключён, вебхук установлен.");
});

$$("[data-icon]").forEach(element => {element.innerHTML = icon(element.dataset.icon);});
options(filterForm.elements.emotion, Object.keys(emotionStyle));
options(filterForm.elements.category, categories);
options(filterForm.elements.priority, Object.keys(priorityStyle));
options(filterForm.elements.channel, ["Telegram", "Чат", "Email"]);
options(filterForm.elements.status, Object.keys(statusStyle));
options(detailStatus, Object.keys(statusStyle));
options($("#create-form").elements.channel, channels);
$$("[data-view]").forEach(button => button.addEventListener("click", () => setView(button.dataset.view)));
$(".brand").addEventListener("click", event => {event.preventDefault(); setView("overview");});
$$("[data-action]").forEach(button => button.addEventListener("click", () => {
  const dialog = $("#" + button.dataset.action + "-dialog");
  dialog.showModal();
}));
$$("[data-close]").forEach(button => button.addEventListener("click", () => motion.close(button.closest("dialog"))));
filterForm.addEventListener("submit", event => {event.preventDefault(); search();});
filterForm.addEventListener("reset", search);
filterForm.addEventListener("input", search);
$("#export").addEventListener("click", () => {location.href = "/api/export?" + query();});
for (const [selector, step] of [["#prev", -pageSize], ["#next", pageSize]]) {
  $(selector).addEventListener("click", () => {
    offset = Math.max(0, offset + step);
    loadAppeals().catch(error => notify(error.message));
  });
}
bindForm($("#create-form"), async data => {
  const item = await api("/api/appeals", {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(Object.fromEntries(data)),
  });
  $("#create-form").reset();
  await motion.close($("#create-dialog"));
  showDetail(item);
  offset = 0;
  await refresh();
});
bindForm($("#import-form"), async data => {
  $("#import-result").replaceChildren();
  const result = await api("/api/import", {method: "POST", body: data});
  $("#import-result").innerHTML = "<strong>Добавлено обращений · " + result.imported + "</strong>"
    + (result.errors.length ? "<p>Пропущено строк · " + result.errors.length + "</p><ul>"
      + result.errors.map(error => "<li>Строка " + error.row + " — " + safe(error.message) + "</li>").join("") + "</ul>" : "");
  $("#import-form").reset();
  offset = 0;
  await refresh();
});
motion.reveal($$(".charts > .card"));
motion.reveal($$("#integrations > .card"));
motion.reveal([$("#journal")]);
function refreshTheme() {
  if (latestSummary) {
    lastSummary = "";
    renderSummary(latestSummary);
  }
}
document.addEventListener("negan-theme-change", refreshTheme);
document.addEventListener("negan-language-change", () => {
  updateFormats();
  localizeView();
  for (const select of $$("select", filterForm).concat(detailStatus, $("#create-form").elements.channel)) {
    for (const option of select.options) {
      if (option.value) option.textContent = optionLabel(select, option.value);
    }
  }
  refreshTheme();
  if (latestAppeals) renderAppeals(latestAppeals.result, latestAppeals.offset);
  if (latestBots) renderBots(latestBots);
  renderMailboxes();
  if (latestInsights) renderInsights(latestInsights);
});
for (const select of $$(".filter-select select", filterForm)) ui.enhanceSelect(select);
ui.enhanceSelect(dashboardSource);
ui.enhanceSelect(insightsPeriod);
insightsPeriod.addEventListener("change", loadInsights);
insightsRefresh.addEventListener("click", loadInsights);
dashboardSource.addEventListener("change", () => {
  loadDashboard().catch(error => notify(error.message));
  loadInsights();
});
refresh();
loadInsights();

setInterval(() => {
  if (document.hidden) return;
  if (activeView === "mail") {
    if (!mailUpdating) loadMailboxes();
  } else if (activeView !== "integrations") refresh(false);
  if (!ticketBusy && openTicket !== undefined) loadTicket(false);
}, 7000);
