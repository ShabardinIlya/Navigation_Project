import math
from zipfile import ZipFile
from PIL import Image, ExifTags


def dms_to_decimal(dms):
    degrees, minutes, seconds = map(float, dms)
    if not all(map(math.isfinite, (degrees, minutes, seconds))):
        raise ValueError("Координаты содержат NaN или бесконечность")
    if degrees < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
        raise ValueError("Некорректные градусы, минуты или секунды")
    return degrees + minutes / 60 + seconds / 3600


def get_coords(file):
    with Image.open(file) as image:
        gps = image.getexif().get_ifd(ExifTags.IFD.GPSInfo)

    if not gps:
        return None

    required_tags = (
        ExifTags.GPS.GPSLatitude,
        ExifTags.GPS.GPSLongitude,
        ExifTags.GPS.GPSLatitudeRef,
        ExifTags.GPS.GPSLongitudeRef,
    )

    if any(tag not in gps for tag in required_tags):
        return None

    lat_raw = gps[ExifTags.GPS.GPSLatitude]
    lon_raw = gps[ExifTags.GPS.GPSLongitude]

    if not all(
            isinstance(value, (tuple, list)) and len(value) == 3
            for value in (lat_raw, lon_raw)
    ):
        raise ValueError("Некорректный формат GPS-координат")

    lat_ref = gps[ExifTags.GPS.GPSLatitudeRef]
    lon_ref = gps[ExifTags.GPS.GPSLongitudeRef]

    if isinstance(lat_ref, bytes):
        lat_ref = lat_ref.decode("ascii")

    if isinstance(lon_ref, bytes):
        lon_ref = lon_ref.decode("ascii")

    if lat_ref not in ("N", "S"):
        raise ValueError("Некорректное полушарие широты")

    if lon_ref not in ("E", "W"):
        raise ValueError("Некорректное полушарие долготы")

    lat = dms_to_decimal(lat_raw)
    lon = dms_to_decimal(lon_raw)

    if not all(map(math.isfinite, (lat, lon))):
        raise ValueError("Координаты содержат NaN или бесконечность")

    if not (0 <= lat <= 90 and 0 <= lon <= 180):
        raise ValueError("Координаты вне допустимого диапазона")

    if lat_ref == "S":
        lat = -lat

    if lon_ref == "W":
        lon = -lon

    return lat, lon


def read_archive_coords(archive_path, image_name):
    with ZipFile(archive_path) as archive:
        with archive.open(image_name) as stream:
            return get_coords(stream)


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(
        math.radians, (lat1, lon1, lat2, lon2)
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2)
            * math.sin(dlon / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return 2 * 6371.0 * 1000 * math.asin(math.sqrt(a))
