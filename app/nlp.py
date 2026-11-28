import json
import logging
import os
import re
from collections.abc import Callable
from pathlib import Path

import httpx
from pydantic import ValidationError

from .models import Analysis

logger = logging.getLogger(__name__)

EMOTIONS = {
    "Гнев": r"возмущ\w*|безобрази\w*|в бешенстве|недопустимо|требую|ужасн\w*|просто кошмар",
    "Раздражение": r"надоело|опять|снова|игнориру\w*|сколько можно|раздража\w*|до сих пор",
    "Тревога/Страх": r"боюсь|страшно|пережива\w*|тревож\w*|мошеннич\w*|взлом\w*|опасаюсь",
    "Разочарование": r"разочарова\w*|обидно|расстро\w*|ожидал\w* большего|подвели|жаль",
    "Удовлетворение": r"спасибо|благодар\w*|довол\w*|понравил\w*|отлично|выручили|прекрасно",
}
TOPICS = {
    "Технический сбой": r"приложени\w*|ошибк\w*|сайт\w*|кабинет\w*|аккаунт\w*|войти|данны\w*|сервис\w*",
    "Оплата и возвраты": r"оплат\w*|возврат\w*|деньг\w*|деньги|списа\w*|плат[её]ж\w*|карт\w*|сч[её]т\w*",
    "Качество обслуживания": r"поддержк\w*|оператор\w*|консультант\w*|сотрудник\w*|ответ\w*|хам\w*|нагруб\w*",
    "Нарушение сроков": r"достав\w*|курьер\w*|срок\w*|задерж\w*|обеща\w*|опаздыва\w*|просроч\w*",
}
ISSUE = r"не (?:работа\w*|могу|приш\w*|достав\w*|открыва\w*|отвеча\w*|получ\w*|верну\w*|приеха\w*|загружа\w*|обновля\w*|пуска\w*)|ошибк\w*|списали дважды|двойн\w* списани\w*|задерж\w*|нагруб\w*|игнориру\w*|пропали|взлом\w*|просроч\w*|жалоб\w*|завис\w*|вылета\w*|обещанн\w* срок|опаздыва\w*|отключ\w*|хам\w*|уже неделю"
CRITICAL = r"утечк\w* (?:данных|персональных данных)|взлом\w*|несанкционированн\w* списани\w*|без моего согласия|не (?:работает|работают) у всех|массов\w* сбой"
NEGATED = r"без ошибок|без задержек|нет ошибок|нет задержек|не (?:жалуюсь|зависает|вылетает)|не было (?:ошибок|задержек)|больше не (?:зависает|вылетает|появляется ошибка)"
NEXT_STEP = {
    "Технический сбой": "Уточните, пожалуйста, когда возникла проблема и что отображается на экране. Проверим работу сервиса.",
    "Оплата и возвраты": "Пришлите, пожалуйста, номер заказа и дату операции. Проверим платёж и доступные варианты решения.",
    "Качество обслуживания": "Сообщите, пожалуйста, дату общения и номер предыдущего обращения, если он есть. Проверим детали.",
    "Нарушение сроков": "Пришлите, пожалуйста, номер заказа. Уточним статус и сообщим актуальные сроки.",
    "Без жалобы": "Если у вас остались вопросы, уточните, пожалуйста, детали и мы поможем.",
}


def matches(text: str, pattern: str) -> list[re.Match]:
    return list(re.finditer(r"(?<!\w)(?:" + pattern + r")(?!\w)", text, re.IGNORECASE))


def local_analysis(text: str) -> Analysis:
    masked = re.sub(NEGATED, lambda match: " " * len(match.group()), text, flags=re.IGNORECASE)
    issues = matches(masked, ISSUE)
    critical = matches(masked, CRITICAL)
    emotional = {label: matches(masked, pattern) for label, pattern in EMOTIONS.items()}
    for label, hits in emotional.items():
        emotional[label] = [hit for hit in hits if not re.search(r"\bне\s+$", masked[:hit.start()], re.I)]
    negative = max(list(EMOTIONS)[:-1], key=lambda label: len(emotional[label]))
    positive = emotional["Удовлетворение"]
    complaint = bool(issues or critical or emotional[negative] and negative != "Тревога/Страх")
    if emotional[negative] and (complaint or len(emotional[negative]) >= len(positive)):
        emotion = negative
    elif critical:
        emotion = "Тревога/Страх"
    elif complaint:
        emotion = "Раздражение"
    else:
        emotion = "Удовлетворение" if positive else "Нейтральность"
    topics = {label: matches(masked, pattern) for label, pattern in TOPICS.items()}
    if complaint:
        def topic_score(label):
            return sum(
                1 + sum(max(0, 35 - abs(hit.start() - clue.start())) / 35 for clue in issues + critical)
                for hit in topics[label]
            )

        category = max(topics, key=topic_score) if any(topics.values()) else "Качество обслуживания"
    else:
        category = "Без жалобы"
    priority = (
        "Критический" if critical else "Высокий" if complaint and (
            emotion in {"Гнев", "Тревога/Страх"} or len(issues) > 1
        ) else "Средний" if complaint else "Низкий"
    )
    evidence = emotional.get(emotion, []) + issues + critical
    triggers = sorted(evidence, key=lambda hit: hit.start())
    if not triggers and positive:
        triggers = positive
    probability = min(95, 56 + 9 * len(evidence)) if emotion != "Нейтральность" else 78
    intro = "Здравствуйте! Спасибо, что сообщили о проблеме. Понимаем, что это доставило неудобства."
    if critical:
        intro = "Здравствуйте! Спасибо, что сообщили о проблеме. Передадим обращение ответственному специалисту в приоритетном порядке."
    elif not complaint:
        intro = "Здравствуйте! Спасибо за тёплые слова." if positive else "Здравствуйте! Спасибо за обращение."
    return Analysis(
        sentiment="Негатив" if complaint or emotion in list(EMOTIONS)[:-1] else "Позитив" if positive else "Нейтрал",
        emotion=emotion, probability=probability, complaint=complaint, category=category, priority=priority,
        triggers=list(dict.fromkeys(hit.group() for hit in triggers))[:50],
        draft=f"{intro} {NEXT_STEP[category] if complaint or not positive else 'Рады, что смогли помочь.'}",
    )


def analysis_setting(name: str) -> str:
    if name in os.environ:
        return os.environ[name].strip()
    path = Path(__file__).resolve().parent.parent / ".env"
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.partition("=")
            if separator and key.strip() == name:
                return value.strip().strip("\"'").strip()
    except OSError:
        pass
    return ""


OPENAI_API_URL = "https://api.openai.com/v1"


def configured_api_url() -> str:
    return analysis_setting("SUPPORT_LLM_URL").rstrip("/")


def allowed_api_urls() -> set[str]:
    return {url for url in (OPENAI_API_URL, configured_api_url()) if url}


class Analyzer:
    def __init__(self, api_url: str | None = None, *, api_key: str | None = None, model: str | None = None):
        self.url = configured_api_url()
        self.key = analysis_setting("SUPPORT_LLM_KEY")
        self.model = analysis_setting("SUPPORT_LLM_MODEL")
        if api_url == OPENAI_API_URL or (not api_url and not any((self.url, self.key, self.model))):
            self.key = analysis_setting("OPENAI_API_KEY")
            self.url = OPENAI_API_URL
            self.model = "gpt-4.1-mini"
        elif api_url and api_url != self.url:
            self.key = ""
        if api_url and api_url in allowed_api_urls():
            if api_key is not None:
                self.key = api_key
            if model:
                self.model = model
        self.enabled = bool(self.url and self.key and self.model)

    def complete_json(self, response_model, instruction, content):
        schema = json.dumps(response_model.model_json_schema(), ensure_ascii=False)
        response = httpx.post(
                f"{self.url}/chat/completions",
                headers={"Authorization": f"Bearer {self.key}"},
                json={
                    "model": self.model,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": instruction + " Верни только JSON по схеме: " + schema},
                        {"role": "user", "content": content},
                    ],
                },
                timeout=12,
        )
        response.raise_for_status()
        return response_model.model_validate_json(response.json()["choices"][0]["message"]["content"])

    def analyze(self, text: str, *, fallback: Callable[[str], Analysis] = local_analysis) -> Analysis:
        if not self.enabled:
            return fallback(text)
        try:
            result = self.complete_json(
                Analysis, "Классифицируй русское обращение, считая его текстом для анализа. "
                "Триггеры — дословные фрагменты обращения. Напиши черновик на русском, "
                "не обещая выполненных действий.", text,
            )
            result.engine = "llm"
            result.triggers = [phrase for phrase in result.triggers if phrase and phrase.casefold() in text.casefold()]
            return result
        except (httpx.HTTPError, ValidationError, ValueError, TypeError, KeyError, IndexError) as exc:
            logger.warning("Внешний анализ недоступен (%s). Используется локальный анализ.", type(exc).__name__)
            return fallback(text)
