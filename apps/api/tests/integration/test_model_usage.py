from api.adapters.persistence.model_usage import SqlAlchemyModelUsage
from api.adapters.persistence.models import Workflow


async def test_finds_workflows_whose_detect_node_uses_the_model(postgres_sessions, basic_graph):
    async with postgres_sessions() as session:
        session.add_all(
            [
                Workflow(name="Doorway", graph=basic_graph.model_dump(mode="json")),
                Workflow(name="Empty", graph={}),
            ]
        )
        await session.commit()

        usage = SqlAlchemyModelUsage(session)

        assert await usage.workflows_using("people") == ["Doorway"]
        assert await usage.workflows_using("coco") == []
