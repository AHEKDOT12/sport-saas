import os

from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def check_secret_key_from_environment(app_configs, **kwargs):
    if os.environ.get('DJANGO_SECRET_KEY'):
        return []

    return [
        Warning(
            'DJANGO_SECRET_KEY is not set in environment variables.',
            hint='Load SECRET_KEY from DJANGO_SECRET_KEY in production.',
            id='organizations.W001',
        )
    ]


@register(Tags.security, deploy=True)
def check_admin_url_not_default(app_configs, **kwargs):
    admin_url = os.environ.get('DJANGO_ADMIN_URL')

    if admin_url and admin_url.strip('/').lower() != 'admin':
        return []

    return [
        Warning(
            'Administrative URL appears to use the default admin path.',
            hint='Use a non-default DJANGO_ADMIN_URL in production.',
            id='organizations.W002',
        )
    ]
