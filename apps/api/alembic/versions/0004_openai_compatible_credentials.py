"""Accept OpenAI-compatible model connections as credentials for AI check nodes."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_PREVIOUS_TYPES = ("telegram_bot", "slack_webhook", "discord_webhook", "smtp", "mqtt")
_TYPES = (*_PREVIOUS_TYPES, "openai_compatible")


def _type_check(types: tuple[str, ...]) -> str:
    return "type IN ({})".format(", ".join(f"'{name}'" for name in types))


def upgrade() -> None:
    op.drop_constraint("credential_type", "credentials", type_="check")
    op.create_check_constraint("credential_type", "credentials", _type_check(_TYPES))


def downgrade() -> None:
    op.execute("DELETE FROM credentials WHERE type = 'openai_compatible'")
    op.drop_constraint("credential_type", "credentials", type_="check")
    op.create_check_constraint("credential_type", "credentials", _type_check(_PREVIOUS_TYPES))
