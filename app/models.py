from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Channel = Literal["Чат", "Email", "Звонок", "Соцсети", "Telegram"]
Source = Literal["telegram", "email"]
Emotion = Literal["Гнев", "Раздражение", "Тревога/Страх", "Разочарование", "Удовлетворение", "Нейтральность"]
Category = Literal["Технический сбой", "Оплата и возвраты", "Качество обслуживания", "Нарушение сроков", "Без жалобы"]
TicketStatus = Literal["Новое", "В работе", "Решено"]
Priority = Literal["Критический", "Высокий", "Средний", "Низкий"]


class AppealInput(BaseModel, str_strip_whitespace=True):
    text: str = Field(min_length=1, max_length=10000)
    channel: Channel
    customer: str = Field(default="", max_length=120)


class Analysis(BaseModel):
    sentiment: Literal["Позитив", "Нейтрал", "Негатив"]
    emotion: Emotion
    probability: int = Field(ge=0, le=100)
    complaint: bool
    category: Category
    priority: Priority
    triggers: list[str] = Field(max_length=50)
    draft: str = Field(min_length=1, max_length=2500)
    engine: Literal["local", "llm"] = "local"

    @model_validator(mode="after")
    def check_category(self):
        if self.complaint != (self.category != "Без жалобы"):
            raise ValueError("Категория должна соответствовать признаку жалобы")
        return self


class Appeal(AppealInput, Analysis):
    id: int
    created_at: datetime
    demo: bool
    status: TicketStatus = "Новое"
    email_subject: str | None = None
    email_sender: str | None = None
