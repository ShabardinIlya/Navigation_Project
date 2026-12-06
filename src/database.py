import torch
from archive import list_image_names, read_image
from features import extract_embedding, load_model
from pathlib import Path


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


def save_database(image_names, embeddings, output_path):
    database = {'image_names': image_names, 'embeddings': embeddings}
    torch.save(database, output_path)

    print(f"База фотографий успешно сохранена")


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
