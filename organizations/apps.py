from django.apps import AppConfig


class OrganizationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'organizations'
    verbose_name = 'Organizations'

    def ready(self):
        import organizations.checks  # noqa: F401
        import organizations.signals  # noqa: F401
