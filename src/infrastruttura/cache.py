from django.core.cache import cache

from domain.porte import ICache


class CacheDjango(ICache):
    """Adattatore di ICache basato sul cache framework di Django (ADR-001, ADR-003)."""

    def leggi(self, chiave: str) -> object | None:
        return cache.get(chiave)

    def scrivi(self, chiave: str, valore: object, ttl_secondi: int) -> None:
        cache.set(chiave, valore, timeout=ttl_secondi)
