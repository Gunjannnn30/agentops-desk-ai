from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
)
from sqlalchemy import desc
from sqlalchemy.orm import Session, sessionmaker

from app.models.entities import LangGraphCheckpoint, LangGraphCheckpointWrite


class SQLAlchemyCheckpointSaver(BaseCheckpointSaver[str]):
    """Durable SQL-backed LangGraph checkpointer compatible with SQLite and PostgreSQL.

    Persists checkpoints and pending writes so interrupted human-approval runs survive
    server restarts and can be resumed via Command(resume=...).
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        super().__init__()
        self._session_factory = session_factory

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = get_checkpoint_id(config)

        with self._session_factory() as db:
            query = db.query(LangGraphCheckpoint).filter(
                LangGraphCheckpoint.thread_id == thread_id,
                LangGraphCheckpoint.checkpoint_ns == checkpoint_ns,
            )
            if checkpoint_id:
                row = query.filter(LangGraphCheckpoint.checkpoint_id == checkpoint_id).first()
            else:
                row = query.order_by(desc(LangGraphCheckpoint.checkpoint_id)).first()

            if not row:
                return None

            writes_rows = (
                db.query(LangGraphCheckpointWrite)
                .filter(
                    LangGraphCheckpointWrite.thread_id == row.thread_id,
                    LangGraphCheckpointWrite.checkpoint_ns == row.checkpoint_ns,
                    LangGraphCheckpointWrite.checkpoint_id == row.checkpoint_id,
                )
                .order_by(LangGraphCheckpointWrite.idx)
                .all()
            )

            checkpoint = self.serde.loads_typed((row.type, row.checkpoint))
            metadata = self.serde.loads_typed((row.metadata_type, row.metadata_blob))
            pending_writes = [
                (w.task_id, w.channel, self.serde.loads_typed((w.type, w.value)))
                for w in writes_rows
            ]

            parent_config: RunnableConfig | None = None
            if row.parent_checkpoint_id:
                parent_config = {
                    "configurable": {
                        "thread_id": row.thread_id,
                        "checkpoint_ns": row.checkpoint_ns,
                        "checkpoint_id": row.parent_checkpoint_id,
                    }
                }

            return CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": row.thread_id,
                        "checkpoint_ns": row.checkpoint_ns,
                        "checkpoint_id": row.checkpoint_id,
                    }
                },
                checkpoint=checkpoint,
                metadata=metadata,
                parent_config=parent_config,
                pending_writes=pending_writes,
            )

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        with self._session_factory() as db:
            query = db.query(LangGraphCheckpoint)
            if config:
                configurable = config.get("configurable", {})
                if "thread_id" in configurable:
                    query = query.filter(LangGraphCheckpoint.thread_id == configurable["thread_id"])
                if "checkpoint_ns" in configurable:
                    query = query.filter(
                        LangGraphCheckpoint.checkpoint_ns == configurable["checkpoint_ns"]
                    )
            if before:
                before_id = get_checkpoint_id(before)
                if before_id:
                    query = query.filter(LangGraphCheckpoint.checkpoint_id < before_id)

            query = query.order_by(desc(LangGraphCheckpoint.checkpoint_id))
            if limit is not None:
                query = query.limit(limit)

            rows = query.all()

        for row in rows:
            metadata = self.serde.loads_typed((row.metadata_type, row.metadata_blob))
            if filter and not all(metadata.get(k) == v for k, v in filter.items()):
                continue
            checkpoint = self.serde.loads_typed((row.type, row.checkpoint))
            parent_config: RunnableConfig | None = None
            if row.parent_checkpoint_id:
                parent_config = {
                    "configurable": {
                        "thread_id": row.thread_id,
                        "checkpoint_ns": row.checkpoint_ns,
                        "checkpoint_id": row.parent_checkpoint_id,
                    }
                }
            yield CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": row.thread_id,
                        "checkpoint_ns": row.checkpoint_ns,
                        "checkpoint_id": row.checkpoint_id,
                    }
                },
                checkpoint=checkpoint,
                metadata=metadata,
                parent_config=parent_config,
                pending_writes=[],
            )

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = checkpoint["id"]
        parent_checkpoint_id = config["configurable"].get("checkpoint_id")

        c_type, c_blob = self.serde.dumps_typed(checkpoint)
        m_type, m_blob = self.serde.dumps_typed(metadata)

        with self._session_factory() as db:
            existing = (
                db.query(LangGraphCheckpoint)
                .filter(
                    LangGraphCheckpoint.thread_id == thread_id,
                    LangGraphCheckpoint.checkpoint_ns == checkpoint_ns,
                    LangGraphCheckpoint.checkpoint_id == checkpoint_id,
                )
                .first()
            )
            if existing:
                existing.type = c_type
                existing.checkpoint = c_blob
                existing.metadata_type = m_type
                existing.metadata_blob = m_blob
                existing.parent_checkpoint_id = parent_checkpoint_id
            else:
                db.add(
                    LangGraphCheckpoint(
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint_id,
                        parent_checkpoint_id=parent_checkpoint_id,
                        type=c_type,
                        checkpoint=c_blob,
                        metadata_type=m_type,
                        metadata_blob=m_blob,
                    )
                )
            db.commit()

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = config["configurable"]["checkpoint_id"]

        with self._session_factory() as db:
            for idx, (channel, value) in enumerate(writes):
                v_type, v_blob = self.serde.dumps_typed(value)
                existing = (
                    db.query(LangGraphCheckpointWrite)
                    .filter(
                        LangGraphCheckpointWrite.thread_id == thread_id,
                        LangGraphCheckpointWrite.checkpoint_ns == checkpoint_ns,
                        LangGraphCheckpointWrite.checkpoint_id == checkpoint_id,
                        LangGraphCheckpointWrite.task_id == task_id,
                        LangGraphCheckpointWrite.idx == idx,
                    )
                    .first()
                )
                if existing:
                    existing.channel = channel
                    existing.type = v_type
                    existing.value = v_blob
                    existing.task_path = task_path
                else:
                    db.add(
                        LangGraphCheckpointWrite(
                            thread_id=thread_id,
                            checkpoint_ns=checkpoint_ns,
                            checkpoint_id=checkpoint_id,
                            task_id=task_id,
                            idx=idx,
                            channel=channel,
                            type=v_type,
                            value=v_blob,
                            task_path=task_path,
                        )
                    )
            db.commit()

    def delete_thread(self, thread_id: str) -> None:
        with self._session_factory() as db:
            db.query(LangGraphCheckpointWrite).filter(
                LangGraphCheckpointWrite.thread_id == thread_id
            ).delete()
            db.query(LangGraphCheckpoint).filter(
                LangGraphCheckpoint.thread_id == thread_id
            ).delete()
            db.commit()
