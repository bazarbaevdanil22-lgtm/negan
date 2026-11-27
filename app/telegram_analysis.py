"""Small supervised text classifier for incoming Russian Telegram messages."""

import math
import re
from collections import Counter
from dataclasses import dataclass

from .models import Analysis
from .nlp import NEXT_STEP, local_analysis

# Labeled examples are intentionally bundled so inference never needs a network connection.
EXAMPLES = (
    ("возмутительно приложение опять падает требую исправить ошибку", "Гнев", "Технический сбой", "Высокий"),
    ("безобразие дважды сняли оплату верните мои деньги", "Гнев", "Оплата и возвраты", "Высокий"),
    ("ужасное обслуживание оператор хамит это недопустимо", "Гнев", "Качество обслуживания", "Высокий"),
    ("я в ярости курьер опоздал и заказ до сих пор не привезли", "Гнев", "Нарушение сроков", "Высокий"),
    ("снова не открывается личный кабинет и зависает экран", "Раздражение", "Технический сбой", "Средний"),
    ("надоело опять списали деньги дважды за один заказ", "Раздражение", "Оплата и возвраты", "Высокий"),
    ("сколько можно ждать оператор до сих пор игнорирует сообщения", "Раздражение", "Качество обслуживания", "Средний"),
    ("опять задержали доставку уже неделю жду посылку", "Раздражение", "Нарушение сроков", "Высокий"),
    ("боюсь что взломали аккаунт и украли данные", "Тревога/Страх", "Технический сбой", "Критический"),
    ("переживаю списали деньги без моего согласия мошенники", "Тревога/Страх", "Оплата и возвраты", "Критический"),
    ("страшно потерять деньги платеж прошел но заказ пропал", "Тревога/Страх", "Оплата и возвраты", "Высокий"),
    ("опасаюсь утечки персональных данных после массового сбоя", "Тревога/Страх", "Технический сбой", "Критический"),
    ("разочарован качество поддержки консультант бросил разговор", "Разочарование", "Качество обслуживания", "Средний"),
    ("меня подвели срок доставки прошел подарок не доставили", "Разочарование", "Нарушение сроков", "Средний"),
    ("обидно что возврат не пришел деньги обещали вчера", "Разочарование", "Оплата и возвраты", "Средний"),
    ("жаль ожидал большего сайт совсем не загружается", "Разочарование", "Технический сбой", "Средний"),
    ("спасибо большое отличный сервис очень доволен", "Удовлетворение", "Без жалобы", "Низкий"),
    ("благодарю выручили быстро помогли прекрасная поддержка", "Удовлетворение", "Без жалобы", "Низкий"),
    ("все понравилось курьер приехал вовремя отлично", "Удовлетворение", "Без жалобы", "Низкий"),
    ("спасибо оперативно вернули деньги все получилось", "Удовлетворение", "Без жалобы", "Низкий"),
    ("здравствуйте как изменить адрес в личном кабинете", "Нейтральность", "Без жалобы", "Низкий"),
    ("подскажите пожалуйста где посмотреть номер заказа", "Нейтральность", "Без жалобы", "Низкий"),
    ("какие способы оплаты доступны и как оформить доставку", "Нейтральность", "Без жалобы", "Низкий"),
    ("добрый день когда вы работаете можно уточнить информацию", "Нейтральность", "Без жалобы", "Низкий"),
)


def features(text: str) -> Counter:
    return Counter(word[:5] for word in re.findall(r"[а-яё]{3,}", text.casefold()))


@dataclass
class Classifier:
    counts: dict[str, Counter]
    vocabulary: set[str]

    @classmethod
    def train(cls, label_column: int):
        counts: dict[str, Counter] = {}
        for example in EXAMPLES:
            counts.setdefault(example[label_column], Counter()).update(features(example[0]))
        return cls(counts, {term for counts_by_label in counts.values() for term in counts_by_label})

    def predict(self, terms: Counter) -> tuple[str, int] | None:
        known = self.vocabulary.intersection(terms)
        if len(known) < 2:
            return None
        scores = {}
        for label, counts in self.counts.items():
            total = counts.total() + len(self.vocabulary)
            scores[label] = sum(min(terms[term], 2) * math.log((counts[term] + 1) / total) for term in known)
        ranked = sorted(scores, key=scores.get, reverse=True)
        best = ranked[0]
        confidence = 1 / sum(math.exp(score - scores[best]) for score in scores.values())
        return (best, round(confidence * 100)) if confidence >= .72 else None


EMOTION, CATEGORY, PRIORITY = (Classifier.train(index) for index in (1, 2, 3))


def analyze(text: str) -> Analysis:
    baseline = local_analysis(text)
    if baseline.priority == "Критический":
        return baseline
    terms = features(text)
    emotion = EMOTION.predict(terms)
    category = CATEGORY.predict(terms)
    priority = PRIORITY.predict(terms)
    labels = baseline.model_dump()
    if emotion and baseline.emotion in {"Нейтральность", "Раздражение"}:
        labels.update(emotion=emotion[0], probability=emotion[1])
    if category and category[0] != "Без жалобы":
        labels.update(category=category[0], complaint=True)
        if labels["category"] != baseline.category:
            labels["draft"] = (
                "Здравствуйте! Спасибо, что сообщили о проблеме. " + NEXT_STEP[category[0]]
            )
    if labels["complaint"]:
        labels.update(sentiment="Негатив", priority=(
            priority[0] if priority and priority[0] in {"Критический", "Высокий", "Средний"}
            else baseline.priority if baseline.complaint else "Средний"
        ))
        if labels["emotion"] == "Удовлетворение":
            labels.update(emotion=baseline.emotion if baseline.complaint else "Раздражение",
                          probability=baseline.probability)
    else:
        labels["sentiment"] = ("Позитив" if labels["emotion"] == "Удовлетворение" else
                               "Нейтрал" if labels["emotion"] == "Нейтральность" else "Негатив")
    return Analysis.model_validate(labels)
