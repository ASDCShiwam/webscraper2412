from django.core.management.base import BaseCommand
from seo.views import apply_decay

class Command(BaseCommand):
    help = "Apply ranking decay to all indexed SEO documents in Elasticsearch."

    def handle(self, *args, **options):
        apply_decay()
        self.stdout.write(self.style.SUCCESS("Decay applied successfully."))
