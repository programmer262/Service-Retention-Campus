from django.apps import AppConfig


class TrackerConfig(AppConfig):
    name = 'Tracker'

    def ready(self):
        from . import signals
