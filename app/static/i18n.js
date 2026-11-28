const interfaceText = `
Язык|Til|Language
Тема|Mavzu|Theme
Светлая|Yorugʻ|Light
Тёмная|Qorongʻi|Dark
Основная навигация|Asosiy navigatsiya|Main navigation
Обзор|Umumiy koʻrinish|Overview
Журнал обращений|Murojaatlar jurnali|Ticket log
Импорт данных|Maʼlumotlarni import qilish|Import data
Интеграции|Integratsiyalar|Integrations
Почта|Pochta|Mail
AI-резюме за период|Davr uchun AI xulosasi|AI summary for the period
Период сводки|Xulosa davri|Summary period
Последние 14 дней|Oxirgi 14 kun|Last 14 days
Последние 30 дней|Oxirgi 30 kun|Last 30 days
Обновить сводку|Xulosani yangilash|Refresh summary
Частые темы и ключевые слова|Koʻp uchraydigan mavzular va kalit soʻzlar|Common topics and keywords
Готовим сводку…|Xulosa tayyorlanmoqda…|Preparing summary…
За этот период обращений нет.|Bu davrda murojaatlar yoʻq.|No tickets in this period.
Локальная сводка. AI-провайдер можно подключить в профиле.|Mahalliy xulosa. AI provayderini profilda ulash mumkin.|Local summary. You can connect an AI provider in your profile.
AI-провайдер недоступен. Показана локальная сводка.|AI provayderi ishlamayapti. Mahalliy xulosa koʻrsatildi.|The AI provider is unavailable. Showing a local summary.
Проанализировано обращений|Tahlil qilingan murojaatlar|Tickets analyzed
Повторяющиеся темы пока не найдены.|Takrorlanuvchi mavzular hali topilmadi.|No recurring topics found yet.
Тон ответа|Javob ohangi|Reply tone
Вежливый и эмпатичный|Xushmuomala va hamdard|Polite and empathetic
Официальный|Rasmiy|Formal
Краткий|Qisqa|Brief
Сгенерировать AI-ответ|AI javobini yaratish|Generate AI reply
Отправить клиенту|Mijozga yuborish|Send to customer
Скопировать|Nusxalash|Copy
Ответ скопирован.|Javob nusxalandi.|Reply copied.
Текст выделен. Скопируйте его вручную.|Matn belgilandi. Uni qoʻlda nusxalang.|Text selected. Copy it manually.
Готовим ответ…|Javob tayyorlanmoqda…|Preparing reply…
Заменить введённый текст черновиком?|Kiritilgan matn qoralama bilan almashtirilsinmi?|Replace the current text with the draft?
AI-провайдер недоступен. Показан локальный черновик.|AI provayderi ishlamayapti. Mahalliy qoralama koʻrsatildi.|The AI provider is unavailable. Showing a local draft.
Локальный черновик. AI-провайдер можно подключить в профиле.|Mahalliy qoralama. AI provayderini profilda ulash mumkin.|Local draft. You can connect an AI provider in your profile.
Для отправки нужен активный бот или почтовый ящик этого обращения.|Yuborish uchun shu murojaatning boti yoki pochta qutisi faol boʻlishi kerak.|Sending requires this ticket’s active bot or mailbox.
На этом сервере SMTP недоступен. Скопируйте ответ для отправки из почты.|Bu serverda SMTP ishlamaydi. Javobni pochtadan yuborish uchun nusxalang.|SMTP is unavailable on this server. Copy the reply to send it from your mailbox.
Почтовый сервер не принял ответ. Проверьте доступ к SMTP и пароль приложения.|Pochta serveri javobni qabul qilmadi. SMTP ruxsati va ilova parolini tekshiring.|The mail server rejected the reply. Check SMTP access and the app password.
Эмоции, жалобы и динамика обращений из Telegram и Email.|Telegram va Email murojaatlarining hissiyotlari, shikoyatlari va dinamikasi.|Emotions, complaints, and ticket trends from Telegram and email.
Поиск и фильтрация обращений из Telegram и Email.|Telegram va Email murojaatlarini qidirish va filtrlash.|Search and filter Telegram and email tickets.
Подключите ящики, чтобы анализировать входящие письма.|Kiruvchi xatlarni tahlil qilish uchun pochta qutilarini ulang.|Connect mailboxes to analyze incoming email.
Источник обращений|Murojaat manbasi|Ticket source
Все источники|Barcha manbalar|All sources
Telegram-боты|Telegram botlari|Telegram bots
Подключить почту|Pochtani ulash|Connect email
Подключение по IMAP с паролем приложения.|Ilova paroli orqali IMAP ulanishi.|Connect over IMAP with an app password.
Адрес почты|Pochta manzili|Email address
IMAP-сервер|IMAP serveri|IMAP server
Порт|Port|Port
Пароль приложения|Ilova paroli|App password
Автопроверка писем|Xatlarni avtomatik tekshirish|Check email automatically
Входящие письма могут отправляться провайдеру анализа, выбранному в профиле.|Kiruvchi xatlar profilda tanlangan tahlil provayderiga yuborilishi mumkin.|Incoming emails may be sent to the analysis provider selected in your profile.
Подключённые ящики|Ulangan pochta qutilari|Connected mailboxes
Синхронизация…|Sinxronlanmoqda…|Syncing…
Ошибка|Xato|Error
Активен|Faol|Active
Последняя проверка|Oxirgi tekshiruv|Last checked
Синхронизировать сейчас|Hozir sinxronlash|Sync now
Загрузка почтовых ящиков…|Pochta qutilari yuklanmoqda…|Loading mailboxes…
Подключите первый почтовый ящик.|Birinchi pochta qutingizni ulang.|Connect your first mailbox.
Выберите разрешённый IMAP-сервер и порт 993.|Ruxsat etilgan IMAP serverini va 993-portni tanlang.|Choose an allowed IMAP server and port 993.
Проверьте адрес почты и пароль приложения.|Pochta manzili va ilova parolini tekshiring.|Check your email address and app password.
На сервере не настроено шифрование почтовых паролей.|Serverda pochta parollarini shifrlash sozlanmagan.|Mailbox password encryption is unavailable on the server.
IMAP отклонил вход. Проверьте пароль приложения и доступ к IMAP.|IMAP kirishni rad etdi. Ilova paroli va IMAP ruxsatini tekshiring.|IMAP rejected the login. Check the app password and IMAP access.
Не удалось подключиться к IMAP-серверу.|IMAP serveriga ulanib boʻlmadi.|Could not connect to the IMAP server.
Почтовый ящик не найден.|Pochta qutisi topilmadi.|Mailbox not found.
Синхронизация не удалась. Проверьте доступ к IMAP и пароль приложения.|Sinxronlash amalga oshmadi. IMAP ruxsati va ilova parolini tekshiring.|Sync failed. Check IMAP access and the app password.
Не удалось обработать входящие письма.|Kiruvchi xatlarni qayta ishlab boʻlmadi.|Could not process incoming email.
Профиль|Profil|Profile
Выйти|Chiqish|Sign out
Здравствуйте!|Salom!|Hello!
Здравствуйте,|Salom,|Hello,
Обзор обращений|Murojaatlar sharhi|Ticket overview
Эмоции, жалобы и динамика обращений из ваших Telegram-ботов.|Telegram botlaringizdagi murojaatlar, shikoyatlar va hissiyotlar.|Emotions, complaints, and trends from your Telegram bots.
Поиск и фильтрация сообщений из ваших Telegram-ботов.|Telegram botlaringiz xabarlarini qidiring va filtrlang.|Search and filter messages from your Telegram bots.
Подключите Telegram-ботов, чтобы собирать обращения.|Murojaatlarni yigʻish uchun Telegram botlarini ulang.|Connect Telegram bots to collect tickets.
Импорт|Import|Import
Новое обращение|Yangi murojaat|New ticket
Показатели|Koʻrsatkichlar|Metrics
Графики|Diagrammalar|Charts
Всего обращений|Jami murojaatlar|Total tickets
За всё время|Barcha vaqt uchun|All time
Доля жалоб|Shikoyatlar ulushi|Complaint rate
От всех обращений|Barcha murojaatlardan|Of all tickets
Критические инциденты|Jiddiy hodisalar|Critical incidents
Требуют внимания|Eʼtibor talab qiladi|Need attention
Индекс удовлетворённости|Qoniqish indeksi|Satisfaction index
Доля позитивных обращений|Ijobiy murojaatlar ulushi|Share of positive tickets
Динамика обращений|Murojaatlar dinamikasi|Ticket trends
Количество обращений по дням|Kunlar boʻyicha murojaatlar soni|Tickets by day
Последние 7 дней|Oxirgi 7 kun|Last 7 days
Распределение эмоций|Hissiyotlar taqsimoti|Emotion distribution
Доминирующая эмоция|Ustun hissiyot|Dominant emotion
обращений|murojaat|tickets
Категории жалоб|Shikoyat toifalari|Complaint categories
Количество обращений с жалобами по категориям|Toifalar boʻyicha shikoyatlar soni|Complaints by category
Жалоб пока нет|Hozircha shikoyatlar yoʻq|No complaints yet
Последние обращения|Soʻnggi murojaatlar|Recent tickets
Все обращения|Barcha murojaatlar|All tickets
Экспорт CSV|CSV eksporti|Export CSV
Поиск по тексту|Matn boʻyicha qidirish|Search by text
Эмоция|Hissiyot|Emotion
Все эмоции|Barcha hissiyotlar|All emotions
Категория|Toifa|Category
Все категории|Barcha toifalar|All categories
Приоритет|Ustuvorlik|Priority
Все приоритеты|Barcha ustuvorliklar|All priorities
Канал|Kanal|Channel
Все каналы|Barcha kanallar|All channels
Статус|Holat|Status
Все статусы|Barcha holatlar|All statuses
Только нерешённые|Faqat hal qilinmagan|Unresolved only
Сбросить|Tozalash|Reset
Обращение|Murojaat|Ticket
Дата|Sana|Date
Просмотр|Koʻrish|View
Предыдущая страница|Oldingi sahifa|Previous page
Следующая страница|Keyingi sahifa|Next page
Telegram-бот|Telegram bot|Telegram bot
Сообщения боту появятся в журнале после автоматического анализа.|Bot xabarlari avtomatik tahlildan keyin jurnalda koʻrinadi.|Bot messages appear in the log after automatic analysis.
API-токен|API tokeni|API token
Введите API-токен от @BotFather|@BotFather bergan API tokenini kiriting|Enter the API token from @BotFather
Подключить бота|Botni ulash|Connect bot
Как получить токен|Tokenni qanday olish mumkin|How to get a token
Откройте чат|Chatni oching|Open a chat with
в Telegram.|Telegram ilovasida.|in Telegram.
Отправьте|Yuboring|Send
и выберите имя и username бота.|va bot nomi hamda foydalanuvchi nomini tanlang.|and choose a bot name and username.
Скопируйте токен из ответа BotFather и вставьте его в форму.|BotFather javobidagi tokenni nusxalab, shaklga kiriting.|Copy the token from BotFather and paste it into the form.
Уведомления о критических обращениях|Jiddiy murojaatlar haqida bildirishnomalar|Critical ticket notifications
Откройте чат с каждым подключённым ботом и отправьте /start, чтобы получать уведомления.|Bildirishnomalar uchun har bir ulangan botga /start yuboring.|Send /start to each connected bot to receive notifications.
Например, 123456789|Masalan, 123456789|For example, 123456789
Уведомления включены|Bildirishnomalar yoqilgan|Notifications enabled
Сохранить|Saqlash|Save
Отправить тестовое уведомление|Sinov bildirishnomasini yuborish|Send test notification
Подключённые боты|Ulangan botlar|Connected bots
Подключите первого Telegram-бота с помощью API-токена.|API tokeni orqali birinchi Telegram botingizni ulang.|Connect your first Telegram bot using its API token.
Загружаем ботов…|Botlar yuklanmoqda…|Loading bots…
Активен • Webhook установлен|Faol • Webhook oʻrnatilgan|Active • Webhook configured
Отключён|Uzilgan|Disconnected
Отключить|Uzish|Disconnect
Без имени|Nomsiz|Unnamed
Обращения не найдены|Murojaatlar topilmadi|No tickets found
Найдено обращений|Topilgan murojaatlar|Tickets found
Обращений|Murojaatlar|Tickets
0 обращений|0 murojaat|0 tickets
Чат|Chat|Chat
Звонок|Qoʻngʻiroq|Call
Соцсети|Ijtimoiy tarmoqlar|Social media
Гнев|Gʻazab|Anger
Раздражение|Asabiylik|Irritation
Тревога/Страх|Xavotir/Qoʻrquv|Anxiety/Fear
Разочарование|Umidsizlik|Disappointment
Удовлетворение|Qoniqish|Satisfaction
Нейтральность|Betaraflik|Neutral
Технический сбой|Texnik nosozlik|Technical issue
Оплата и возвраты|Toʻlov va qaytarish|Payments and refunds
Качество обслуживания|Xizmat sifati|Service quality
Нарушение сроков|Muddat buzilishi|Missed deadlines
Без жалобы|Shikoyatsiz|No complaint
Критический|Jiddiy|Critical
Высокий|Yuqori|High
Средний|Oʻrta|Medium
Низкий|Past|Low
Новое|Yangi|New
В работе|Jarayonda|In progress
Решено|Hal qilindi|Resolved
Закрыть|Yopish|Close
Текст обращения|Murojaat matni|Ticket text
Вставьте сообщение клиента|Mijoz xabarini kiriting|Paste the customer message
Имя клиента|Mijoz ismi|Customer name
(необязательно)|(ixtiyoriy)|(optional)
Например, Анна|Masalan, Anna|For example, Anna
Проанализировать|Tahlil qilish|Analyze
Импорт обращений|Murojaatlarni import qilish|Import tickets
Выберите файл|Faylni tanlang|Choose a file
До 5 МБ и 500 строк|5 MB va 500 qatorgacha|Up to 5 MB and 500 rows
Скачать пример CSV|CSV namunasini yuklash|Download CSV example
Импортировать|Import qilish|Import
Статус обращения|Murojaat holati|Ticket status
Переписка|Suhbat|Conversation
Ответов пока нет.|Hozircha javoblar yoʻq.|No replies yet.
Ответ клиенту|Mijozga javob|Reply to customer
Отметить решённым после отправки|Yuborgandan keyin hal qilingan deb belgilash|Mark as resolved after sending
Сгенерировать черновик (AI)|Qoralama yaratish (AI)|Generate draft (AI)
Отправить ответ|Javob yuborish|Send reply
Ответ доступен для обращений активного Telegram-бота.|Javob faqat faol Telegram bot murojaatlari uchun mavjud.|Replies are available for tickets from active Telegram bots.
Поддержка|Qoʻllab-quvvatlash|Support
Клиент|Mijoz|Customer
Имя|Ism|Name
API анализа|Tahlil API|Analysis API
Адрес API|API manzili|API address
Модель|Model|Model
API-ключ|API kaliti|API key
Удалить сохранённый ключ|Saqlangan kalitni oʻchirish|Delete saved key
Новые обращения могут отправляться провайдеру API для анализа.|Yangi murojaatlar tahlil uchun API provayderiga yuborilishi mumkin.|New tickets may be sent to the API provider for analysis.
Сохранить настройки API|API sozlamalarini saqlash|Save API settings
Ключ сохранён. Оставьте поле пустым, чтобы сохранить ключ для текущего адреса.|Kalit saqlangan. Shu manzil uchun uni saqlash maqsadida maydonni boʻsh qoldiring.|Key saved. Leave blank to keep it for this address.
Введите ключ выбранного провайдера. При пустом поле используются настройки сервера.|Provayder kalitini kiriting. Maydon boʻsh boʻlsa, server sozlamalari ishlatiladi.|Enter your provider key. Leave blank to use server settings.
Настройки сохранены.|Sozlamalar saqlandi.|Settings saved.
Смена пароля|Parolni almashtirish|Change password
Текущий пароль|Joriy parol|Current password
Новый пароль|Yangi parol|New password
Повторите новый пароль|Yangi parolni takrorlang|Confirm new password
Пароль изменён.|Parol oʻzgartirildi.|Password changed.
Изменить пароль|Parolni oʻzgartirish|Change password
Анализ обращений|Murojaatlar tahlili|Support analytics
Аналитика поддержки|Qoʻllab-quvvatlash tahlili|Support analytics
NEGAN / Аналитика поддержки|NEGAN / Qoʻllab-quvvatlash tahlili|NEGAN / Support analytics
Добавьте текст для отдельного анализа. В журнале отображаются обращения из ботов.|Alohida tahlil uchun matn kiriting. Jurnalda bot murojaatlari koʻrsatiladi.|Enter text to analyze separately. The log shows tickets from bots.
Загрузите CSV или XLSX для отдельного пакетного анализа. В журнале отображаются обращения из ботов.|Paketli tahlil uchun CSV yoki XLSX yuklang. Jurnalda bot murojaatlari koʻrsatiladi.|Upload a CSV or XLSX file for separate batch analysis. The log shows tickets from bots.
Укажите заголовок «Текст» в первой строке. Столбцы «Канал» и «Имя клиента» необязательны. По умолчанию используется канал «Чат». В XLSX обрабатывается первый лист.|Birinchi qatorda «Текст» sarlavhasini kiriting. «Канал» va «Имя клиента» ustunlari ixtiyoriy. Standart kanal — chat. XLSX faylining birinchi varagʻi ishlatiladi.|Use the header «Текст» in the first row. The «Канал» and «Имя клиента» columns are optional. The default channel is Chat. For XLSX, the first sheet is used.
Вход и регистрация|Kirish va roʻyxatdan oʻtish|Sign in and registration
Вход в аккаунт|Akkauntga kirish|Sign in
Создание аккаунта|Akkaunt yaratish|Create an account
Режим формы|Shakl rejimi|Form mode
Войти|Kirish|Sign in
Регистрация|Roʻyxatdan oʻtish|Register
Зарегистрироваться|Roʻyxatdan oʻtish|Create account
Логин|Login|Username
Пароль|Parol|Password
Минимум 6 символов|Kamida 6 ta belgi|At least 6 characters
Введите имя.|Ismingizni kiriting.|Enter your name.
Введите логин.|Loginni kiriting.|Enter your username.
Введите пароль.|Parolni kiriting.|Enter your password.
Обрабатываем…|Bajarilmoqda…|Working…
Текст обращения|Murojaat matni|Ticket text
Статус сохранён.|Holat saqlandi.|Status saved.
Ответ отправлен.|Javob yuborildi.|Reply sent.
Обращения|Murojaatlar|Tickets
Жалобы|Shikoyatlar|Complaints
Нет данных|Maʼlumot yoʻq|No data
из|dan|of
Обращение №|Murojaat №|Ticket #
Открыть обращение №|Murojaatni ochish №|Open ticket #
Введите текст ответа.|Javob matnini kiriting.|Enter a reply.
Вебхук отключён.|Webhook uzildi.|Webhook disconnected.
Бот подключён, вебхук установлен.|Bot ulandi va webhook oʻrnatildi.|Bot connected and webhook configured.
Тестовое уведомление отправлено.|Sinov bildirishnomasi yuborildi.|Test notification sent.
Неверный логин или пароль.|Login yoki parol notoʻgʻri.|Invalid username or password.
Проверьте введённые данные.|Kiritilgan maʼlumotlarni tekshiring.|Check the details you entered.
`;

const labels = new Map(interfaceText.trim().split("\n").map(line => {
  const [key, uz, en] = line.split("|");
  return [key, {uz, en}];
}));

const ui = (() => {
  const root = document.documentElement;
  const t = value => labels.get(value)?.[root.lang] ?? value;
  const locale = () => ({uz: "uz-UZ", en: "en-GB", ru: "ru-RU"}[root.lang] ?? "ru-RU");
  const titleParts = document.title.split(" · ");
  const textNodes = [];
  const attributes = [];
  const messages = new Map();
  function message(node, source) {
    if (source) messages.set(node, source);
    else messages.delete(node);
    node.textContent = t(source);
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const source = node.data.trim();
    if (labels.has(source) && !node.parentElement.matches("script, style")) {
      textNodes.push({node, original: node.data, source});
    }
  }
  for (const node of document.querySelectorAll("[aria-label], [placeholder]")) {
    for (const attr of ["aria-label", "placeholder"]) {
      const source = node.getAttribute(attr);
      if (labels.has(source)) attributes.push({node, attr, source});
    }
  }

  function localizeStatic() {
    for (const {node, original, source} of textNodes) {
      if (node.isConnected) node.data = original.replace(source, t(source));
    }
    for (const {node, attr, source} of attributes) node.setAttribute(attr, t(source));
    for (const [node, source] of messages) {
      if (node.isConnected) node.textContent = t(source);
      else messages.delete(node);
    }
    document.title = titleParts.map(t).join(" · ");
  }

  localizeStatic();
  const languages = document.getElementById("ui-language");
  const themes = document.getElementById("ui-theme");
  languages.value = root.lang;
  themes.value = root.dataset.theme === "dark" ? "dark" : "light";
  languages.addEventListener("change", () => {
    const language = languages.value;
    try {localStorage.setItem("negan-language", language);} catch {}
    if (new URL(location.href).searchParams.has("lang")) {
      const url = new URL(location.href);
      url.searchParams.delete("lang");
      history.replaceState(history.state, "", url);
    }
    motion.crossfade(() => {
      if (language === root.lang) return;
      root.lang = language;
      localizeStatic();
      document.dispatchEvent(new Event("negan-language-change"));
    });
  });
  themes.addEventListener("change", () => {
    const theme = themes.value;
    try {localStorage.setItem("negan-theme", theme);} catch {}
    motion.crossfade(() => {
      root.dataset.theme = theme;
      document.dispatchEvent(new Event("negan-theme-change"));
    });
  });
  function enhanceSelect(select) {
    const container = select.parentElement;
    const trigger = document.createElement("button");
    const popup = document.createElement("div");
    const label = () => select.getAttribute("aria-label");
    const options = Array.from(select.options);
    popup.id = select.id + "-options";
    popup.className = "preference-popup";
    popup.setAttribute("role", "group");
    trigger.type = "button";
    trigger.className = "preference-trigger";
    trigger.setAttribute("aria-controls", popup.id);
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    const easing = "cubic-bezier(0.22, 1, 0.36, 1)";
    let animation;
    let expanded = false;
    const buttons = options.map(option => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "preference-option";
      button.textContent = option.textContent;
      button.addEventListener("click", async () => {
        select.value = option.value;
        update();
        if (select.form) select.dispatchEvent(new Event("input", {bubbles: true}));
        await close(true);
        select.dispatchEvent(new Event("change", {bubbles: true}));
      });
      return button;
    });

    function update() {
      trigger.textContent = options[select.selectedIndex].textContent;
      trigger.setAttribute("aria-label", label() + ": " + trigger.textContent);
      popup.setAttribute("aria-label", label());
      buttons.forEach((button, index) => {
        button.textContent = options[index].textContent;
        button.setAttribute("aria-pressed", String(index === select.selectedIndex));
      });
    }
    function animatePopup(opening) {
      const current = popup.hidden
        ? {opacity: 0, transform: "translateY(-6px) scale(.98)"}
        : {opacity: getComputedStyle(popup).opacity, transform: getComputedStyle(popup).transform};
      animation?.cancel();
      animation = undefined;
      if (opening) {
        popup.hidden = false;
        if (container.classList.contains("filter-select")) {
          const viewportRight = root.clientWidth - 8;
          const right = container.getBoundingClientRect().left + popup.offsetWidth;
          popup.style.setProperty("--popup-offset", Math.min(0, viewportRight - right) + "px");
        }
      }
      if (reducedMotion.matches || !popup.animate) {
        popup.hidden = !opening;
        return Promise.resolve();
      }
      const end = opening
        ? {opacity: 1, transform: "none"}
        : {opacity: 0, transform: "translateY(-6px) scale(.98)"};
      const run = popup.animate([current, end], {duration: opening ? 350 : 220, easing, fill: "forwards"});
      animation = run;
      return run.finished.then(() => {
        if (animation !== run) return;
        if (!opening) popup.hidden = true;
        animation = undefined;
        run.cancel();
      }, () => {});
    }
    function close(restoreFocus = false) {
      if (!expanded) return Promise.resolve();
      expanded = false;
      trigger.setAttribute("aria-expanded", "false");
      if (restoreFocus) trigger.focus();
      popup.inert = true;
      return animatePopup(false);
    }
    function open() {
      if (expanded) return;
      expanded = true;
      trigger.setAttribute("aria-expanded", "true");
      popup.inert = false;
      animatePopup(true);
      buttons[select.selectedIndex].focus();
    }
    trigger.addEventListener("click", () => expanded ? close() : open());
    trigger.addEventListener("keydown", event => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      event.preventDefault();
      open();
    });
    popup.addEventListener("keydown", event => {
      if (event.key === "Escape") {
        event.preventDefault();
        close(true);
        return;
      }
      const step = event.key === "ArrowDown" ? 1 : event.key === "ArrowUp" ? -1 : 0;
      if (!step) return;
      event.preventDefault();
      const current = buttons.indexOf(document.activeElement);
      buttons[(current + step + buttons.length) % buttons.length].focus();
    });
    container.addEventListener("focusout", event => {
      if (!container.contains(event.relatedTarget)) close();
    });
    document.addEventListener("pointerdown", event => {
      if (!container.contains(event.target)) close();
    });
    select.addEventListener("change", update);
    document.addEventListener("negan-language-change", update);
    select.form?.addEventListener("reset", () => queueMicrotask(update));
    popup.append(...buttons);
    container.append(trigger, popup);
    select.hidden = true;
    popup.hidden = true;
    popup.inert = true;
    trigger.setAttribute("aria-expanded", "false");
    update();
  }

  enhanceSelect(languages);
  enhanceSelect(themes);
  return {t, message, enhanceSelect, get locale() {return locale();}};
})();
