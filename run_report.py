"""Выбери функцию в блоке __main__ и запусти файл в PyCharm."""

import sys
import webbrowser
from pathlib import Path
from zipfile import BadZipFile, ZipFile

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
BASE_ARCHIVE = DATA_DIR / "photos.zip"
TEST_ARCHIVE = DATA_DIR / "base_test_model.zip"
DATABASE_PATH = DATA_DIR / "embeddings.pt"

# Модули проекта используют импорты вида `from archive import ...`.
sys.path.insert(0, str(PROJECT_DIR / "src"))


def check_coordinates(archive_path=BASE_ARCHIVE):
    """Посчитать, у скольких снимков читаются GPS-координаты."""
    from src.archive import list_image_names
    from src.metadata import get_coords

    image_names = list_image_names(archive_path)
    with_gps = missing_gps = errors = 0
    with ZipFile(archive_path) as archive:
        for name in image_names:
            try:
                with archive.open(name) as stream:
                    coords = get_coords(stream)
            except (BadZipFile, OSError, ValueError, TypeError, KeyError, ArithmeticError) as error:
                errors += 1
                print(f"Ошибка чтения GPS: {name} ({error})")
            else:
                if coords is None:
                    missing_gps += 1
                else:
                    with_gps += 1
    print(f"{Path(archive_path).name}: {len(image_names)} фото")
    print(f"С GPS: {with_gps} | Без GPS: {missing_gps} | Ошибок чтения: {errors}")
    return with_gps, missing_gps, errors


def update_embeddings():
    """Обновить индекс, если изменился photos.zip."""
    from src.database import ensure_database
    from src.features import load_model

    image_names, embeddings = ensure_database(load_model(), BASE_ARCHIVE, DATABASE_PATH)
    print(f"В индексе {len(image_names)} фото. Размерность: {tuple(embeddings.shape)}")


def generate_report(open_browser=True):
    """Обновить индекс при необходимости и собрать HTML-отчёт."""
    from src.photo_report import main

    report_path = main(refresh_index=True)
    if open_browser:
        webbrowser.open(report_path.as_uri())
    return report_path


if __name__ == "__main__":
    # check_coordinates()             # Проверить базу photos.zip
    # check_coordinates(TEST_ARCHIVE) # Проверить тестовый архив
    # update_embeddings()             # Обновить только индекс
    generate_report()                 # Обновить индекс и открыть HTML
