"""necsora-identity: Necsora component."""

from importlib.metadata import PackageNotFoundError, version

COMPONENT = "necsora-identity"
DESCRIPTION = (
    "Organizations, users, roles and agent clients of a Necsora installation, "
    "linked to an external identity provider"
)
SCHEMA = "necsora_identity"
MULTI_TENANT = False

try:
    __version__ = version(COMPONENT)
except PackageNotFoundError:  # running from a source checkout without installation
    __version__ = "0.0.0"
