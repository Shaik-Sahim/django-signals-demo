from django.apps import AppConfig


class DemoConfig(AppConfig):
    name = 'demo'

    def ready(self):
        # Import signal receivers so they get connected when the app loads.
        import demo.signals  # noqa: F401
