from django.db import models
from django.utils import timezone


class ArchivableQuerySet(models.QuerySet):
    def activas(self):
        return self.filter(archivada_en__isnull=True)

    def archivadas(self):
        return self.filter(archivada_en__isnull=False)


class Archivable(models.Model):
    """Algo que se oculta sin borrarlo, para no perder su historial."""

    archivada_en = models.DateTimeField(null=True, blank=True, editable=False)

    objects = ArchivableQuerySet.as_manager()

    class Meta:
        abstract = True

    @property
    def archivada(self):
        return self.archivada_en is not None

    def archivar(self):
        if not self.archivada:
            self.archivada_en = timezone.now()
            self.save(update_fields=["archivada_en"])

    def restaurar(self):
        self.archivada_en = None
        self.save(update_fields=["archivada_en"])
