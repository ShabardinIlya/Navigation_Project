import torch
from torchvision import transforms
from archive import list_image_names, read_image
from pathlib import Path


def load_model():
    model = torch.hub.load('facebookresearch/dinov2', 'dinov2_vits14')
    model.to('cpu')
    model.eval()
    return model


def prepare_image(image):
    preprocess = transforms.Compose([transforms.Resize(256),
                                     transforms.CenterCrop(224),
                                     transforms.ToTensor(),
                                     transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])
    tensor = preprocess(image)
    return tensor.unsqueeze(0)


def extract_embedding(model, image):
    tensor = prepare_image(image)

    with torch.inference_mode():
        embedding = model(tensor)
        embedding = torch.nn.functional.normalize(embedding, p=2, dim=1)
        return embedding.squeeze(0)


if __name__ == '__main__':
    model = load_model()

    archive_path = Path(__file__).resolve().parent.parent / "data" / "photos.zip"
    image_names = list_image_names(archive_path)
    if len(image_names) != 0:
        image = read_image(archive_path, image_names[0])
        embedding = extract_embedding(model, image)
        print(embedding.shape)
        print(embedding.norm().item())
