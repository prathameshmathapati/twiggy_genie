from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # backend/.env, wherever the server is started from
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://twiggy:twiggy-local-only@127.0.0.1:5433/twiggy"

    speed_kmh: float = 25.0
    road_factor: float = 1.3

    # Extra hostnames /mcp answers to, comma separated. Render sets RENDER_EXTERNAL_HOSTNAME itself.
    public_hosts: str = ""
    render_external_hostname: str = ""
    auth_rate_limit_per_minute: int = 60

    # Genie. "groq" or "anthropic". Anthropic credentials are read by its SDK from the environment.
    llm_provider: Literal["groq", "anthropic"] = "groq"
    groq_api_key: SecretStr = SecretStr("")
    agent_model: str = ""  # empty: the provider's default, below
    agent_effort: str = ""
    agent_max_steps: int = 10
    chat_rate_limit_per_minute: int = 20
    # Genie calls /mcp over HTTP like any external client. Set MCP_URL only if it is elsewhere.
    mcp_url: str = ""
    port: int = 8000
    web_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Current weather for the suggestions on the home page. Empty turns it off.
    weather_url: str = "https://api.open-meteo.com/v1/forecast"

    token_ttl_days: int = 30
    confirmation_ttl_seconds: int = 600
    high_value_threshold: int = 2000
    max_quantity_per_dish: int = 50

    accepted_after_seconds: int = 30
    preparing_after_seconds: int = 60
    out_for_delivery_after_seconds: int = 180
    delivered_after_seconds: int = 360

    @property
    def public_host_list(self) -> list[str]:
        names = [*self.public_hosts.split(","), self.render_external_hostname]
        return [n.strip() for n in names if n.strip()]

    @property
    def web_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.web_origins.split(",") if o.strip()]

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Hosts such as Neon hand out postgres:// URLs; SQLAlchemy needs the driver named."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
