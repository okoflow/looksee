"""Find workflows whose detect nodes point at a model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import select

from api.adapters.persistence.models import Workflow
from api.domain.workflow import DetectData, WorkflowGraph

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class SqlAlchemyModelUsage:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def workflows_using(self, model_id: str) -> list[str]:
        rows = await self._session.execute(select(Workflow.name, Workflow.graph))

        return [
            name
            for name, graph in rows
            if any(
                isinstance(node.data, DetectData) and node.data.model_id == model_id
                for node in WorkflowGraph.model_validate(graph).nodes
            )
        ]
