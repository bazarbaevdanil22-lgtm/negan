import csv
import io
import zipfile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError

from .models import AppealInput

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 500
ALIASES = {
    "text": {"text", "текст", "обращение", "текст обращения"},
    "channel": {"channel", "канал", "источник"},
    "customer": {"customer", "имя", "клиент", "имя клиента"},
}
CHANNELS = {
    "чат": "Чат", "chat": "Чат", "email": "Email", "e-mail": "Email", "почта": "Email",
    "звонок": "Звонок", "call": "Звонок", "соцсети": "Соцсети", "социальные сети": "Соцсети",
}


def parse_rows(rows):
    header = next(rows, ())
    names = [str(cell or "").strip().casefold() for cell in header]
    columns = {key: next((index for index, name in enumerate(names) if name in aliases), None)
               for key, aliases in ALIASES.items()}
    if columns["text"] is None:
        raise ValueError("Добавьте столбец «Текст» или text в первую строку.")
    appeals, errors = [], []
    for number, row in enumerate(rows, start=2):
        if number > MAX_ROWS + 1:
            raise ValueError(f"Допустимо до {MAX_ROWS} строк данных в файле.")
        if not any(str(value or "").strip() for value in row):
            continue

        def cell(key):
            index = columns[key]
            return str(row[index]).strip() if index is not None and index < len(row) and row[index] is not None else ""

        channel = cell("channel") or "Чат"
        try:
            appeals.append((number, AppealInput(text=cell("text"), customer=cell("customer"),
                                               channel=CHANNELS.get(channel.casefold(), channel))))
        except ValidationError as exc:
            descriptions = {"text": "текст должен содержать от 1 до 10 000 знаков",
                            "channel": "неизвестный канал", "customer": "имя длиннее 120 знаков"}
            errors.append({"row": number, "message": ", ".join(descriptions[error["loc"][0]] for error in exc.errors())})
    if not appeals and not errors:
        raise ValueError("В файле нет обращений.")
    return appeals, errors


def parse_file(filename, content):
    filename = filename.casefold()
    if filename.endswith(".csv"):
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            decoded = content.decode("cp1251")
        stream = io.StringIO(decoded, newline="")
        try:
            first_line = stream.readline()
            stream.seek(0)
            try:
                dialect = csv.Sniffer().sniff(first_line, delimiters=",;\t")
            except csv.Error:
                dialect = "excel"
            return parse_rows(iter(csv.reader(stream, dialect=dialect, strict=True)))
        except csv.Error as exc:
            raise ValueError("Нарушена структура CSV.") from exc
    if filename.endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 40 * 1024 * 1024:
                    raise ValueError("Размер распакованного XLSX превышает 40 МБ.")
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            try:
                sheet = workbook.worksheets[0]
                return parse_rows(sheet.iter_rows(values_only=True, max_col=min(sheet.max_column or 256, 256)))
            finally:
                workbook.close()
        except (zipfile.BadZipFile, InvalidFileException, IndexError, KeyError, SyntaxError, TypeError, OSError) as exc:
            raise ValueError("Не удалось прочитать XLSX.") from exc
    raise ValueError("Поддерживаются файлы CSV и XLSX.")
