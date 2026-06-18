import os
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError


ALLOWED_IMAGE_CONTENT_TYPES = {
    'image/jpeg',
    'image/png',
    'image/webp',
}
ALLOWED_IMAGE_EXTENSIONS = {
    '.jpg',
    '.jpeg',
    '.png',
    '.webp',
}
MAX_IMAGE_UPLOAD_SIZE = 2 * 1024 * 1024


def validate_image_upload(upload):
    if not upload:
        return

    extension = Path(upload.name).suffix.lower()
    content_type = getattr(upload, 'content_type', '')
    size = getattr(upload, 'size', 0)

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError('Unsupported image extension.')

    if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise ValidationError('Unsupported image content type.')

    if size and size > MAX_IMAGE_UPLOAD_SIZE:
        raise ValidationError('Image file is too large.')


def has_csrf_middleware():
    return (
        'django.middleware.csrf.CsrfViewMiddleware'
        in settings.MIDDLEWARE
    )


def uses_environment_secret_key():
    return bool(os.environ.get('DJANGO_SECRET_KEY'))
