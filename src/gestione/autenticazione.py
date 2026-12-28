import hmac
from abc import ABC, abstractmethod
from dataclasses import dataclass

from django.utils import timezone

from gestione.models import ApiKeyClient, calcola_hash_chiave


@dataclass(frozen=True)
class EsitoAutenticazione:
    autorizzato: bool
    codice_http: int = 200
    codice_errore: str = ""
    motivo: str = ""
    client_nome: str | None = None
    
class IAutenticazione(ABC):
    @abstractmethod
    def valida_chiave(self, chiave: str | None) -> EsitoAutenticazione:
        """Valida l'API key passata nell'header HTTP X-API-Key."""

class AutenticazioneApiKeyDjango(IAutenticazione):
    def valida_chiave(self, chiave: str | None) -> EsitoAutenticazione:
        if not chiave or not chiave.strip():
            return EsitoAutenticazione(
                autorizzato=False,
                codice_http=401,
                codice_errore="api_key_mancante",
                motivo="API key mancante. Includere l'header X-API-Key.",
            )

        hash_ricevuto = calcola_hash_chiave(chiave.strip())
        record = ApiKeyClient.objects.filter(chiave_hash=hash_ricevuto).first()

        if record is None or not hmac.compare_digest(record.chiave_hash, hash_ricevuto):
            return EsitoAutenticazione(
                autorizzato=False,
                codice_http=401,
                codice_errore="api_key_non_valida",
                motivo="API key non valida.",
            )

        if not record.attiva or record.revocata_il is not None:
            return EsitoAutenticazione(
                autorizzato=False,
                codice_http=403,
                codice_errore="api_key_revocata",
                motivo="API key revocata.",
            )

        if record.e_scaduta():
            return EsitoAutenticazione(
                autorizzato=False,
                codice_http=403,
                codice_errore="api_key_scaduta",
                motivo="API key scaduta.",
            )

        record.ultimo_utilizzo_il = timezone.now()
        record.save(update_fields=["ultimo_utilizzo_il"])
        return EsitoAutenticazione(autorizzato=True, client_nome=record.nome_client)


