"""Every node kind the API accepts can be placed and configured in Studio.

Studio's TypeScript already forces its own schema, catalog, and inspector form
to agree with each other; nothing else ties them to the API's node union.
"""

import re
import typing
from pathlib import Path

import pytest

from api.domain.workflow.nodes import NodeDataUnion

ROOT = Path(__file__).resolve().parents[3]
STUDIO = ROOT / "apps/studio/src"
SCHEMA = STUDIO / "entities/workflow/model/schema.ts"
CATALOG = STUDIO / "features/workflow/node-configuration/config/node-catalog.ts"
NODE_FORM = STUDIO / "features/workflow/node-configuration/ui/node-form.tsx"

API_KINDS = sorted(node_type.model_fields["kind"].default for node_type in typing.get_args(NodeDataUnion))


def _schema_node_kinds() -> set[str]:
    source = SCHEMA.read_text()
    start = source.index("const nodeDataSchema")
    end = source.index("]);", start)

    return set(re.findall(r'kind: z\.literal\("([a-z_]+)"\)', source[start:end]))


def _catalog_kinds() -> set[str]:
    return set(re.findall(r"^  ([a-z_]+): \{$", CATALOG.read_text(), flags=re.MULTILINE))


def _form_kinds() -> set[str]:
    return set(re.findall(r'case "([a-z_]+)":', NODE_FORM.read_text()))


def test_studio_schema_knows_exactly_the_api_node_kinds():
    assert _schema_node_kinds() == set(API_KINDS)


@pytest.mark.parametrize("kind", API_KINDS)
def test_every_api_node_kind_has_a_studio_catalog_entry(kind):
    assert kind in _catalog_kinds(), f"add {kind} to {CATALOG.relative_to(ROOT)}"


@pytest.mark.parametrize("kind", API_KINDS)
def test_every_api_node_kind_has_an_inspector_form(kind):
    assert kind in _form_kinds(), f"add a form for {kind} to {NODE_FORM.relative_to(ROOT)}"
