"""Сохранение результатов поиска в один HTML-файл."""

import argparse
from base64 import b64encode
from html import escape
from io import BytesIO
import math
from pathlib import Path


def photo_card(image, image_name, label, gps_text="", selected=False):
    thumbnail = image.copy()
    thumbnail.thumbnail((420, 420))
    with BytesIO() as buffer:
        thumbnail.save(buffer, format="JPEG", quality=88)
        encoded = b64encode(buffer.getvalue()).decode("ascii")

    style = ' class="selected"' if selected else ""
    gps = f'<span class="gps">{escape(gps_text)}</span>' if gps_text else ""
    return (
        f'<figure{style}><img src="data:image/jpeg;base64,{encoded}" alt="{escape(label)}">'
        f'<figcaption><strong>{escape(label)}</strong>{gps}{escape(image_name)}</figcaption></figure>'
    )


def save_report(output_path, sections):
    header = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Похожие фотографии</title>
<style>
body { max-width: 1450px; margin: 32px auto; padding: 0 20px;
       background: #f3f5f7; color: #17212b; font: 16px system-ui, sans-serif; }
section { background: white; padding: 18px; margin: 20px 0; border: 1px solid #dce2e8; }
.photos { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 160px), 1fr)); gap: 14px; }
figure { margin: 0; background: #f3f5f7; padding: 8px; }
figure:first-child { background: #e7f4ff; }
figure.selected { background: #e5f5ec; }
.gps { display: block; margin: 4px 0; }
.estimate { margin: 0 0 16px; }
img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: contain; }
figcaption { padding-top: 8px; font-size: 14px; overflow-wrap: anywhere; }
</style>
</head>
<body>
<h1>Похожие фотографии</h1>
<p>В каждой группе сначала показан тестовый снимок, затем до пяти результатов из базы.</p>
<p>Зелёным отмечены снимки, чьи координаты использованы для оценки.</p>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n".join(sections) + "\n</body></html>\n", encoding="utf-8")


def main(refresh_index=False):
    import sys

    project_dir = Path(__file__).resolve().parent.parent
    # search.py использует импорты от пакета Navigation_Project.
    sys.path.insert(0, str(project_dir.parent))
    # Модули archive, database и features используются и при запуске из корня.
    sys.path.insert(0, str(project_dir / "src"))
    from archive import list_image_names, read_image
    from coordinates import DEFAULT_MAX_DISTANCE_M, estimate_location
    from database import ensure_database, load_database
    from features import extract_embedding, load_model
    from metadata import read_archive_coords
    from Navigation_Project.src.search import find_similar

    parser = argparse.ArgumentParser(description="Собрать отчёт по тестовым фотографиям")
    parser.add_argument("--max-distance-m", type=float, default=DEFAULT_MAX_DISTANCE_M,
                        help="Максимальное расстояние между снимками одной группы")
    args = parser.parse_args()
    if not math.isfinite(args.max_distance_m) or args.max_distance_m <= 0:
        parser.error("--max-distance-m должен быть положительным числом")

    data_dir = project_dir / "data"
    test_archive = data_dir / "base_test_model.zip"
    base_archive = data_dir / "photos.zip"
    database_path = data_dir / "embeddings.pt"
    output_path = project_dir / "outputs" / "review" / "index.html"
    query_names = list_image_names(test_archive)
    if not query_names:
        raise ValueError("В тестовом архиве нет фотографий")

    model = load_model()
    if refresh_index:
        image_names, embeddings = ensure_database(model, base_archive, database_path)
    else:
        image_names, embeddings = load_database(database_path)
    if (embeddings.ndim != 2 or len(image_names) != len(embeddings)
            or sorted(image_names) != list_image_names(base_archive)):
        raise ValueError("Индекс не соответствует архиву photos.zip. Запусти src/database.py заново.")
    sections = []
    gps_cache = {}
    for number, query_name in enumerate(query_names, start=1):
        print(f"Тестовый снимок {number}/{len(query_names)}", flush=True)
        query_image = read_image(test_archive, query_name)
        query_embedding = extract_embedding(model, query_image)
        results = find_similar(query_embedding, image_names, embeddings)

        candidate_gps = []
        for image_name, _ in results:
            if image_name not in gps_cache:
                try:
                    coords = read_archive_coords(base_archive, image_name)
                    gps_text = ("GPS отсутствует" if coords is None
                                else f"GPS: {coords[0]:.6f}, {coords[1]:.6f}")
                except (OSError, ValueError, TypeError, KeyError, ZeroDivisionError, OverflowError):
                    coords, gps_text = None, "GPS не удалось прочитать"
                gps_cache[image_name] = coords, gps_text
            candidate_gps.append(gps_cache[image_name])

        estimate, ranks, reason = estimate_location(
            [coords for coords, _ in candidate_gps], args.max_distance_m
        )
        if estimate is None:
            summary = f"Итог не определён. {reason}"
        else:
            used = ", ".join(str(rank) for rank in ranks)
            summary = (f"Оценка места съёмки: {estimate[0]:.6f}, {estimate[1]:.6f}. "
                       f"Кандидаты: {used}. Порог согласия: {args.max_distance_m:g} м.")

        cards = [photo_card(query_image, query_name, "Тестовый снимок")]
        for rank, (image_name, score) in enumerate(results, start=1):
            image = read_image(base_archive, image_name)
            _, gps_text = candidate_gps[rank - 1]
            cards.append(photo_card(image, image_name, f"Место {rank} · близость {score:.3f}",
                                    gps_text, selected=rank in ranks))
        sections.append(
            f'<section><h2>Запрос {number}</h2><p class="estimate">{escape(summary)}</p>'
            '<div class="photos">'
            + "".join(cards) + "</div></section>"
        )

    save_report(output_path, sections)
    print(f"Открой в браузере {output_path}")
    return output_path


if __name__ == "__main__":
    main()
