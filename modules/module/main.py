"""UC-02 — ручной ввод показателей теплицы."""

import argparse
from contextlib import closing
from datetime import date
from math import isfinite
from pathlib import Path
import sqlite3
import sys


DATABASE = Path(__file__).with_name("readings.sqlite3")
ALLOWED_GREENHOUSES = {1, 2}
INDICATORS = {
    "temperature": ("температура, °C", 0, 50),
    "humidity": ("влажность, %", 0, 100),
    "illuminance": ("освещённость, лк", 0, 100_000),
    "yield_kg": ("собранный урожай, кг", 0, None),
}


def save_reading(measurement_date, greenhouse, indicator, raw_value):
    if not all(field.strip() for field in (measurement_date, greenhouse, indicator, raw_value)):
        raise ValueError("Заполните дату, номер теплицы, показатель и значение.")

    try:
        day = date.fromisoformat(measurement_date.strip())
    except ValueError:
        raise ValueError("Укажите существующую дату в формате ГГГГ-ММ-ДД.") from None
    if measurement_date.strip() != day.isoformat():
        raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД.")

    try:
        greenhouse_id = int(greenhouse)
    except ValueError:
        raise ValueError("Номер теплицы должен быть целым числом.") from None
    if greenhouse_id not in ALLOWED_GREENHOUSES:
        raise ValueError("Теплица недоступна оператору. Доступны номера 1 и 2.")

    indicator = indicator.strip().lower()
    if indicator not in INDICATORS:
        raise ValueError("Выберите показатель: " + ", ".join(INDICATORS))

    label, minimum, maximum = INDICATORS[indicator]
    try:
        value = float(raw_value.replace(",", "."))
    except ValueError:
        raise ValueError(f"{label}. Введите число.") from None
    if not isfinite(value):
        raise ValueError("Значение должно быть конечным числом.")
    if value < minimum or (maximum is not None and value > maximum):
        limit = f"от {minimum}" if maximum is None else f"от {minimum} до {maximum}"
        raise ValueError(f"{label}. Допустимое значение {limit}.")

    measured_at = f"{day.isoformat()}T00:00:00+00:00"
    with closing(sqlite3.connect(DATABASE)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY,
                greenhouse_id INTEGER NOT NULL,
                indicator TEXT NOT NULL,
                measured_at TEXT NOT NULL,
                value REAL NOT NULL,
                source TEXT NOT NULL
            )
        """)
        cursor = connection.execute(
            """INSERT INTO readings (greenhouse_id, indicator, measured_at, value, source)
               VALUES (?, ?, ?, ?, 'manual')""",
            (greenhouse_id, indicator, measured_at, value),
        )
        return cursor.lastrowid


def main():
    parser = argparse.ArgumentParser(description="Сохранение показания теплицы вручную.")
    parser.add_argument("--date", "--day", dest="day", help="Дата в формате ГГГГ-ММ-ДД.")
    parser.add_argument("--greenhouse", help="Номер теплицы.")
    parser.add_argument("--indicator", help="Код показателя.")
    parser.add_argument("--value", help="Значение показателя.")
    args = parser.parse_args()

    try:
        fields = (args.day, args.greenhouse, args.indicator, args.value)
        if all(field is None for field in fields):
            print("Ручной ввод показаний. Доступные теплицы: 1, 2.")
            for code, (label, _, _) in INDICATORS.items():
                print(f"  {code} — {label}")
            fields = (
                input("Дата (ГГГГ-ММ-ДД): "),
                input("Номер теплицы: "),
                input("Код показателя: "),
                input("Значение: "),
            )
        elif any(field is None for field in fields):
            parser.error("Укажите все четыре параметра: --date, --greenhouse, --indicator, --value.")
        reading_id = save_reading(*fields)
    except (ValueError, sqlite3.Error, EOFError) as error:
        print(f"Показание не сохранено. {error}", file=sys.stderr)
        return 1

    print(f"Показание сохранено. Номер записи: {reading_id}. База: {DATABASE.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
