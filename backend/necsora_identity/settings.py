from necsora_core import ComponentSettings
from pydantic import Field


class Settings(ComponentSettings):
    """Configuration read from environment variables.

    Standard variables (PORT, LOG_LEVEL, AUTH_MODE, OIDC_*, OTEL_*) come from
    ComponentSettings. Component-specific variables start with NECSORA_IDENTITY_.
    """

    db_url: str = Field(description="Database URL (DB_URL), e.g. postgresql://user:pass@host/db")
    bus_url: str | None = Field(
        default=None,
        description="Event broker URL (BUS_URL), e.g. nats://localhost:4222; "
        "unset = in-process only (development)",
    )
    necsora_identity_migrate_on_start: bool = Field(
        default=True, description="Apply database migrations at startup"
    )

    necsora_identity_clerk_secret_key: str = Field(
        default="", description="Secret key of the Clerk instance; empty = no synchronization"
    )
    necsora_identity_clerk_customer: str = Field(
        default="", description="Customer tenant (the token's `tid`) whose users are synchronized"
    )
    necsora_identity_clerk_scopes: str = Field(
        default="",
        description="Scopes a role named after them gives to a Clerk account, space separated",
    )
    necsora_identity_clerk_api_url: str = "https://api.clerk.com/v1"

    necsora_identity_frontend_dir: str = Field(
        default="", description="Directory of the built frontend; empty = not served"
    )
    necsora_identity_frontend_tenant: str = Field(
        default="demo", description="Application tenant the frontend works in"
    )
    necsora_identity_frontend_clerk_publishable_key: str = Field(
        default="", description="Publishable key of Clerk for the sign-in; empty = no sign-in"
    )
    necsora_identity_frontend_admin_only: bool = Field(
        default=False, description="The top bar has only Admin, notifications, settings and photo"
    )
    necsora_identity_frontend_clerk_jwt_template: str = Field(
        default="", description="Clerk JWT template that adds the claims, if one is used"
    )

    @property
    def migrate_on_start(self) -> bool:
        return self.necsora_identity_migrate_on_start
