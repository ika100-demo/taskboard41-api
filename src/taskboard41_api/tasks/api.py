"""Task HTTP endpoints."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Request

from taskboard41_api.tasks.models import Task, TaskCreate
from taskboard41_api.tasks.store import TaskStore

_log = structlog.get_logger(__name__)


def get_task_store(request: Request) -> TaskStore:
    store: TaskStore = request.app.state.task_store
    return store


router = APIRouter(tags=["tasks"])

StoreDep = Annotated[TaskStore, Depends(get_task_store)]


@router.post("/tasks", status_code=201, response_model=Task)
def create_task(payload: TaskCreate, store: StoreDep) -> Task:
    """Create a task."""
    task = store.add(payload.title, payload.due_date)
    _log.info("task_created", id=task.id)
    return task


@router.get("/tasks", response_model=list[Task])
def list_tasks(store: StoreDep) -> list[Task]:
    """List tasks in creation order."""
    return store.list()
