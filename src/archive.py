from zipfile import ZipFile
from pathlib import PurePosixPath, Path
from PIL import Image, ImageOps

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png'}


def list_image_names(archive_path):
    image_names = []

    with ZipFile(archive_path, mode='r') as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue

            name = entry.filename
            extension = PurePosixPath(name).suffix.lower()

            if extension in IMAGE_EXTENSIONS:
                image_names.append(name)

    return sorted(image_names)


def read_image(archive_path, image_name):
    with ZipFile(archive_path, mode='r') as archive:
        with archive.open(image_name) as stream:
            with Image.open(stream) as image:
                oriented_image = ImageOps.exif_transpose(image)
                rgb_image = oriented_image.convert('RGB')
                return rgb_image.copy()


if __name__ == '__main__':
    archive_path = Path(__file__).resolve().parent.parent / "data" / "photos.zip"
    imgs = list_image_names(archive_path)
    if len(imgs) == 0:
        print(0)
    else:
        print(len(imgs))
        img = read_image(archive_path, imgs[0])
        print(img.size)
        img.show()
