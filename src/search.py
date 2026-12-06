import torch
from pathlib import Path

from Navigation_Project.src.database import load_database
from Navigation_Project.src.archive import list_image_names, read_image
from Navigation_Project.src.features import load_model, extract_embedding


def find_similar(query_embedding, image_names, embeddings, top_k=5):
    if top_k < 1:
        raise ValueError("top_k должно быть натуральным")

    scores = embeddings @ query_embedding
    k = min(top_k, len(image_names))
    top_scores, top_indices = torch.topk(scores, k=k)

    results = []
    for score, index in zip(top_scores, top_indices):
        results.append((image_names[index.item()], score.item()))

    return results


if __name__ == "__main__":
    database_path = Path(__file__).resolve().parent.parent / "data" / "embeddings.pt"
    test_archive_path = Path(__file__).resolve().parent.parent / "data" / "base_test_model.zip"

    image_names, embeddings = load_database(database_path)
    query_names = list_image_names(test_archive_path)

    if len(query_names) == 0:
        raise ValueError("Отсутствуют фотографии")

    query_image = read_image(test_archive_path, query_names[0])

    model = load_model()
    query_embedding = extract_embedding(model, query_image)

    results = find_similar(query_embedding, image_names, embeddings, top_k=5)
    print(results)
