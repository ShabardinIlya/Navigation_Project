import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

import torch
from archive import list_image_names, read_image
from features import extract_embedding, load_model


def build_embeddings(model, archive_path):
    image_names = list_image_names(archive_path)

    if len(image_names) == 0:
        raise ValueError("В архиве нет изображений")

    embeddings = []

    for ind, image_name in enumerate(image_names, start=1):
        image = read_image(archive_path, image_name)
        embedding = extract_embedding(model, image)
        embeddings.append(embedding)

        print(f"{ind}/{len(image_names)}. {image_name}")

    embeddings = torch.stack(embeddings)

    return image_names, embeddings


def save_database(image_names, embeddings, output_path, archive_digest=None):
    database = {'image_names': image_names, 'embeddings': embeddings}
    if archive_digest is not None:
        database['archive_sha256'] = archive_digest

    output_path = Path(output_path)
    with NamedTemporaryFile(dir=output_path.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        torch.save(database, temporary_path)
        temporary_path.replace(output_path)
    finally:
        temporary_path.unlink(missing_ok=True)

    print("База фотографий успешно сохранена")


def archive_sha256(archive_path):
    with open(archive_path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def ensure_database(model, archive_path, database_path):
    digest = archive_sha256(archive_path)
    if database_path.exists():
        database = torch.load(database_path, map_location='cpu', weights_only=True)
        if database.get('archive_sha256') == digest:
            print("Фотоархив не изменился. Использую сохранённый индекс.")
            return database['image_names'], database['embeddings']

    print("Строю индекс по текущему photos.zip.", flush=True)
    image_names, embeddings = build_embeddings(model, archive_path)
    if archive_sha256(archive_path) != digest:
        raise ValueError("photos.zip изменился во время обработки. Запусти отчёт ещё раз.")
    save_database(image_names, embeddings, database_path, archive_digest=digest)
    return image_names, embeddings


def load_database(database_path):
    database = torch.load(database_path, map_location='cpu', weights_only=True)

    image_names, embeddings = database['image_names'], database['embeddings']
    return image_names, embeddings


if __name__ == "__main__":
    archive_path = Path(__file__).resolve().parent.parent / "data" / "photos.zip"
    output_path = Path(__file__).resolve().parent.parent / "data" / "embeddings.pt"

    model = load_model()
    image_names, embeddings = build_embeddings(model, archive_path)
    print(len(image_names), embeddings.shape)

    save_database(image_names, embeddings, output_path)
