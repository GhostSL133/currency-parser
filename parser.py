import os
import json
import logging
import argparse
from datetime import datetime
from pathlib import Path

import requests
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("currency_fetcher.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)

API_BASE_URL = "https://v6.exchangerate-api.com/v6"
DEFAULT_OUTPUT_DIR = Path("output")

def get_api_key() -> str:
    api_key = os.environ.get("EXCHANGE_RATE_API_KEY")
    if not api_key:
        logger.warning("Переменная окружения EXCHANGE_RATE_API_KEY не найдена.")
        api_key = input("Введите ваш API-ключ ExchangeRate-API: ").strip()
        if not api_key:
            logger.error("API-ключ не может быть пустым.")
            raise ValueError("API-ключ обязателен.")
    return api_key

def fetch_rates(api_key: str) -> dict:
    url = f"{API_BASE_URL}/{api_key}/latest/USD"
    logger.info(f"Отправка запроса к {url} ...")
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        if data.get("result") != "success":
            error_msg = data.get("error-type", "Неизвестная ошибка API")
            logger.error(f"API вернул ошибку: {error_msg}")
            raise RuntimeError(f"Ошибка API: {error_msg}")
        logger.info("Данные успешно получены.")
        return data
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при запросе к API: {e}")
        raise

def backup_json(data: dict, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = output_dir / f"raw_backup_{timestamp}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info(f"Резервная копия JSON сохранена: {filename}")
    return filename

def parse_to_dataframe(data: dict) -> pd.DataFrame:
    rates = data.get("conversion_rates")
    if not rates:
        logger.error("В ответе отсутствует поле conversion_rates.")
        raise ValueError("Некорректный ответ API: нет данных о курсах.")
    df = pd.DataFrame(list(rates.items()), columns=["Currency", "Rate_to_USD"])
    logger.info(f"DataFrame создан, записей: {len(df)}")
    return df

def save_dataframe(df: pd.DataFrame, output_dir: Path, base_name: str = "currency_rates"):
    output_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = output_dir / f"{base_name}.xlsx"
    df.to_excel(xlsx_path, index=False)
    logger.info(f"Сохранён XLSX: {xlsx_path}")
    csv_path = output_dir / f"{base_name}.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    logger.info(f"Сохранён CSV: {csv_path}")
    return xlsx_path, csv_path

def main():
    parser = argparse.ArgumentParser(
        description="Получение курсов валют к USD и сохранение в XLSX/CSV."
    )
    parser.add_argument(
        "-o", "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Папка для сохранения файлов (по умолчанию: output/)"
    )
    parser.add_argument(
        "-f", "--filename",
        default="currency_rates",
        help="Базовое имя выходных файлов (без расширения)"
    )
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    base_filename = args.filename
    logger.info("=== Запуск скрипта ===")
    try:
        api_key = get_api_key()
        data = fetch_rates(api_key)
        backup_json(data, output_dir)
        df = parse_to_dataframe(data)
        save_dataframe(df, output_dir, base_filename)
        logger.info("Скрипт успешно завершён.")
        print(f"\nРезультаты сохранены в папку: {output_dir.absolute()}")
        print(f"   - {base_filename}.xlsx")
        print(f"   - {base_filename}.csv")
    except Exception as e:
        logger.critical(f"Критическая ошибка: {e}")
        print(f"\nОшибка: {e}. Подробности в логе currency_fetcher.log.")
        return 1
    return 0

if __name__ == "__main__":
    exit(main())