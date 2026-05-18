from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from dependencies.auth import get_current_user
from database.database import get_db
from database.models import VideoTask
from schemas.video_schemas import HistoryItem, HistoryResponse

router = APIRouter(tags=["history"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=HistoryResponse)
def get_history(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    query = (
        db.query(VideoTask)
        .order_by(VideoTask.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    items = query.all()
    total = db.query(VideoTask).count()

    return HistoryResponse(
        items=[_to_history_item(t) for t in items],
        total=total,
    )


@router.delete("/{task_id}")
def delete_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return {"message": "Deleted"}


def _to_history_item(task: VideoTask) -> HistoryItem:
    return HistoryItem(
        id=task.id,
        task_id=task.task_id,
        type=task.type,
        status=task.status,
        original_idea=task.original_idea,
        kling_prompt=task.kling_prompt,
        output_url=task.output_url,
        thumbnail_url=task.thumbnail_url,
        created_at=task.created_at,
    )
