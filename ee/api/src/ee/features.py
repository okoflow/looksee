"""Feature slugs a Looksee Enterprise license can unlock."""

MEASUREMENT_FILTERS = "measurement_filters"
ENTERPRISE_INTEGRATIONS = "enterprise_integrations"
# Licensed models from the Looksee model service, which names this slug in its catalog.
MODEL_CATALOG = "model_catalog"

ALL_FEATURES = frozenset({MEASUREMENT_FILTERS, ENTERPRISE_INTEGRATIONS, MODEL_CATALOG})
