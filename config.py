"""Configuracion de FinanzAI leida desde el archivo .env (opcional).

Reglas
------
* Ninguna variable es obligatoria: si el .env no existe, esta vacio o le falta
  una clave, la aplicacion sigue funcionando con el modo local.
* Los secretos se guardan como ``SecretStr``: nunca se imprimen ni se muestran en
  la interfaz. Para usarlos hay que pedirlos explicitamente con
  ``ajustes.token_banxico``.
* El .env vive en la raiz del proyecto y NUNCA se versiona (ver .gitignore).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parent
ARCHIVO_ENV = RAIZ / ".env"


class Ajustes(BaseSettings):
    """Variables de entorno del proyecto (todas opcionales)."""

    model_config = SettingsConfigDict(
        env_file=ARCHIVO_ENV,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    #: Token gratuito del SIE de Banxico (https://www.banxico.org.mx/SieAPIRest/).
    banxico_token: SecretStr | None = None

    #: Clave de DeepSeek para el asistente conversacional (opcional).
    deepseek_api_key: SecretStr | None = None

    @field_validator("banxico_token", "deepseek_api_key", mode="before")
    @classmethod
    def _texto_vacio_es_none(cls, valor: object) -> object:
        """``BANXICO_TOKEN=`` o ``DEEPSEEK_API_KEY=`` equivalen a no tener valor."""
        if valor is None:
            return None
        if isinstance(valor, SecretStr):
            valor = valor.get_secret_value()
        texto = str(valor).strip()
        return texto or None

    @staticmethod
    def _plano(secreto: SecretStr | None) -> str | None:
        if secreto is None:
            return None
        return secreto.get_secret_value()

    @property
    def token_banxico(self) -> str | None:
        """Token en texto plano, o ``None`` si no esta configurado."""
        return self._plano(self.banxico_token)

    @property
    def clave_deepseek(self) -> str | None:
        """Clave de DeepSeek en texto plano, o ``None`` si no esta configurada."""
        return self._plano(self.deepseek_api_key)


#: Instancia unica que importa el resto de la aplicacion.
ajustes = Ajustes()
