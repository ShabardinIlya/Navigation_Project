"""Сохранение результатов поиска в один HTML-файл."""

from base64 import b64encode
from html import escape
from io import BytesIO
from pathlib import Path


def photo_card(image, image_name, label):
    thumbnail = image.copy()
    thumbnail.thumbnail((420, 420))
    with BytesIO() as buffer:
        thumbnail.save(buffer, format="JPEG", quality=88)
        encoded = b64encode(buffer.getvalue()).decode("ascii")

    return (
        f'<figure><img src="data:image/jpeg;base64,{encoded}" alt="{escape(label)}">'
        f'<figcaption><strong>{escape(label)}</strong><br>{escape(image_name)}</figcaption></figure>'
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
img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: contain; }
figcaption { padding-top: 8px; font-size: 14px; overflow-wrap: anywhere; }
</style>
</head>
<body>
<h1>Похожие фотографии</h1>
<p>В каждой группе сначала показан тестовый снимок, затем до пяти результатов из базы.</p>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n".join(sections) + "\n</body></html>\n", encoding="utf-8")


def main():
    import sys

    project_dir = Path(__file__).resolve().parent.parent
    # При прямом запуске src уже в пути импортов. Корень нужен для src.search.
    sys.path.insert(0, str(project_dir))
    from archive import list_image_names, read_image
    from database import load_database
    from features import extract_embedding, load_model
    from Navigation_Project.src.search import find_similar

    data_dir = project_dir / "data"
    test_archive = data_dir / "base_test_model.zip"
    base_archive = data_dir / "photos.zip"
    output_path = project_dir / "outputs" / "review" / "index.html"
    image_names, embeddings = load_database(data_dir / "embeddings.pt")
    query_names = list_image_names(test_archive)
    if not query_names:
        raise ValueError("В тестовом архиве нет фотографий")

    model = load_model()
    sections = []
    for number, query_name in enumerate(query_names, start=1):
        print(f"Тестовый снимок {number}/{len(query_names)}", flush=True)
        query_image = read_image(test_archive, query_name)
        query_embedding = extract_embedding(model, query_image)
        results = find_similar(query_embedding, image_names, embeddings)

        cards = [photo_card(query_image, query_name, "Тестовый снимок")]
        for rank, (image_name, score) in enumerate(results, start=1):
            image = read_image(base_archive, image_name)
            cards.append(photo_card(image, image_name, f"Место {rank} · близость {score:.3f}"))
        sections.append(
            f'<section><h2>Запрос {number}</h2><div class="photos">'
            + "".join(cards) + "</div></section>"
        )

    save_report(output_path, sections)
    print(f"Открой в браузере {output_path}")


if __name__ == "__main__":
    main()
