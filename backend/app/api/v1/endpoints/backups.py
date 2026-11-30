"""
Endpoints de API para Gerenciamento de Backups (S3 / Backblaze B2).
Exclusivo para Super Administradores.
"""
import re
from math import ceil
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.file_validation import read_upload_with_limit
from app.models.user import User
from app.models.backup import BackupHistory, BackupSchedule
from app.api.v1.endpoints.users import require_superadmin
from app.schemas.backup import (
    BackupManualRequest,
    BackupRenameRequest,
    BackupScheduleUpdate,
    BackupScheduleResponse,
    BackupHistoryResponse,
    BackupDashboardStats,
    PaginatedBackupsResponse,
)
from app.schemas.user import BulkDeleteRequest
from app.services.storage import check_b2_connection, download_backup_file, delete_backup_file, rename_backup_file
from app.services.backup_service import create_backup_record, restore_db_dump
from app.services.scheduler import setup_scheduler, parse_frequency_to_timedelta

router = APIRouter(prefix="/backups", tags=["Backups"])

def to_utc_aware(dt: Optional[datetime]) -> Optional[datetime]:
    """Garante que o datetime possua tzinfo UTC para serialização ISO com Z."""
    if not dt:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def format_file_size(size_in_bytes: int) -> str:
    """Formata bytes em B, KB, MB, GB."""
    if size_in_bytes < 1024:
        return f"{size_in_bytes} B"
    elif size_in_bytes < 1024 * 1024:
        return f"{size_in_bytes / 1024:.2f} KB"
    elif size_in_bytes < 1024 * 1024 * 1024:
        return f"{size_in_bytes / (1024 * 1024):.2f} MB"
    return f"{size_in_bytes / (1024 * 1024 * 1024):.2f} GB"

def get_frequency_label(freq: str) -> str:
    labels = {
        "1h": "A cada 1 hora(s)",
        "6h": "A cada 6 hora(s)",
        "12h": "A cada 12 hora(s)",
        "24h": "A cada 24 hora(s)",
        "7d": "A cada 7 dia(s)",
    }
    return labels.get(freq, "A cada 6 hora(s)")

@router.get("/dashboard-stats", response_model=BackupDashboardStats)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    schedule = db.query(BackupSchedule).first()
    b2_info = check_b2_connection()

    last_backup = db.query(BackupHistory).filter(BackupHistory.status == "success").order_by(BackupHistory.id.desc()).first()
    agg_row = (
        db.query(
            func.count(BackupHistory.id),
            func.coalesce(func.sum(BackupHistory.file_size_bytes), 0),
        )
        .filter(BackupHistory.status == "success")
        .first()
    )
    current_count = int(agg_row[0] or 0) if agg_row else 0
    total_bytes = int(agg_row[1] or 0) if agg_row else 0

    frequency_label = get_frequency_label(schedule.frequency) if schedule else "A cada 6 hora(s)"
    retention_max = schedule.retention_max if schedule else 30

    now_utc = datetime.now(timezone.utc)
    next_date = None
    if schedule and schedule.is_active:
        sched_next = to_utc_aware(schedule.next_run_at)
        # Se a data de próximo backup já passou ou está nula, recalcula para a próxima execução futura
        if not sched_next or sched_next < now_utc:
            delta = parse_frequency_to_timedelta(schedule.frequency)
            schedule.next_run_at = now_utc + delta
            db.commit()
            db.refresh(schedule)
        next_date = to_utc_aware(schedule.next_run_at)

    last_backup_date = to_utc_aware(last_backup.created_at) if (last_backup and last_backup.created_at) else None

    return BackupDashboardStats(
        last_backup_filename=last_backup.filename if last_backup else None,
        last_backup_date=last_backup_date,
        next_backup_date=next_date,
        frequency_label=frequency_label,
        current_count=current_count,
        retention_max=retention_max,
        total_bytes_used=total_bytes,
        total_size_formatted=f"{format_file_size(total_bytes)} utilizados",
        b2_connected=b2_info["connected"],
        b2_status=b2_info["status"],
        b2_bucket=b2_info["bucket"],
    )

@router.get("/list", response_model=PaginatedBackupsResponse)
def list_backups(
    page: int = Query(1, ge=1, description="Página atual"),
    limit: int = Query(20, ge=1, le=100, description="Itens por página (máx 100)"),
    backup_type: Optional[str] = Query(None, description="Filtrar por tipo ('all', 'automatic', 'manual', 'imported')"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    query = db.query(BackupHistory)
    if backup_type and backup_type != "all":
        query = query.filter(BackupHistory.backup_type == backup_type)

    total = query.count()
    total_pages = max(1, ceil(total / limit))
    safe_page = max(1, min(page, total_pages))

    backups = (
        query
        .order_by(BackupHistory.created_at.desc(), BackupHistory.id.desc())
        .offset((safe_page - 1) * limit)
        .limit(limit)
        .all()
    )
    items = []
    for b in backups:
        dto = BackupHistoryResponse.model_validate(b)
        dto.file_size_formatted = format_file_size(b.file_size_bytes)
        dto.created_at = to_utc_aware(dto.created_at)
        items.append(dto)

    return PaginatedBackupsResponse(
        items=items,
        total=total,
        page=safe_page,
        limit=limit,
        total_pages=total_pages,
    )

@router.post("/manual", response_model=BackupHistoryResponse, status_code=status.HTTP_201_CREATED)
def trigger_manual_backup(
    payload: Optional[BackupManualRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    """Gera um dump imediato compactado e salva no S3/B2 com nome customizado ou padrão."""
    try:
        custom_name = payload.custom_name if payload else None
        history = create_backup_record(db, backup_type="manual", custom_name=custom_name)
        dto = BackupHistoryResponse.model_validate(history)
        dto.file_size_formatted = format_file_size(history.file_size_bytes)
        dto.created_at = to_utc_aware(dto.created_at)
        return dto
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar backup manual: {str(e)}")

@router.post("/import", response_model=BackupHistoryResponse, status_code=status.HTTP_201_CREATED)
async def import_external_backup(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    """Recebe um arquivo de dump externo (.dump, .dump.gz, .sql) e envia diretamente para o S3."""
    valid_extensions = [".dump", ".dump.gz", ".sql", ".gz", ".tar"]
    filename = file.filename
    if not any(filename.lower().endswith(ext) for ext in valid_extensions):
        raise HTTPException(
            status_code=400,
            detail="Formato inválido. Apenas arquivos .dump, .dump.gz e .sql são aceitos."
        )

    content = await read_upload_with_limit(file, 500 * 1024 * 1024, "500 MB", chunk_size=1024 * 1024)

    try:
        history = create_backup_record(
            db,
            backup_type="imported",
            custom_bytes=content,
            original_filename=filename
        )
        dto = BackupHistoryResponse.model_validate(history)
        dto.file_size_formatted = format_file_size(history.file_size_bytes)
        dto.created_at = to_utc_aware(dto.created_at)
        return dto
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao importar backup: {str(e)}")

@router.get("/download/{backup_id}")
def download_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    """Faz download do arquivo de backup."""
    backup = db.query(BackupHistory).filter(BackupHistory.id == backup_id).first()
    if not backup:
        raise HTTPException(status_code=404, detail="Backup não encontrado.")

    try:
        file_bytes = download_backup_file(backup.s3_key, backup.filename)
        return Response(
            content=file_bytes,
            media_type="application/gzip",
            headers={"Content-Disposition": f'attachment; filename="{backup.filename}"'}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao baixar arquivo: {str(e)}")

@router.post("/restore/{backup_id}")
def restore_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    """Restaura o banco de dados a partir do arquivo de backup selecionado."""
    backup = db.query(BackupHistory).filter(BackupHistory.id == backup_id).first()
    if not backup:
        raise HTTPException(status_code=404, detail="Backup não encontrado.")

    try:
        file_bytes = download_backup_file(backup.s3_key, backup.filename)
        restore_db_dump(file_bytes)
        return {"message": f"Banco de dados restaurado com sucesso a partir de {backup.filename}!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao restaurar banco de dados: {str(e)}")

@router.patch("/{backup_id}/rename", response_model=BackupHistoryResponse)
def rename_backup(
    backup_id: int,
    payload: BackupRenameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    """Renomeia um arquivo de backup no S3 e atualiza o registro no banco."""
    backup = db.query(BackupHistory).filter(BackupHistory.id == backup_id).first()
    if not backup:
        raise HTTPException(status_code=404, detail="Backup não encontrado.")

    new_name = payload.new_name.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="O novo nome do backup não pode estar vazio.")

    # Higieniza o nome
    clean_name = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', new_name)
    # Garante que termina com .dump.gz se for dump ou mantém extensão original
    if not clean_name.lower().endswith(('.dump.gz', '.sql', '.dump', '.gz', '.tar')):
        clean_name = f"{clean_name}.dump.gz"

    # Verifica se já existe outro backup com o mesmo nome
    existing = db.query(BackupHistory).filter(
        BackupHistory.filename == clean_name,
        BackupHistory.id != backup_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Já existe um backup registrado com esse nome.")

    schedule = db.query(BackupSchedule).first()
    folder = schedule.destination_folder if schedule else None

    try:
        new_s3_key = rename_backup_file(backup.s3_key, backup.filename, clean_name, folder)
        backup.filename = clean_name
        backup.s3_key = new_s3_key
        db.commit()
        db.refresh(backup)

        dto = BackupHistoryResponse.model_validate(backup)
        dto.file_size_formatted = format_file_size(backup.file_size_bytes)
        dto.created_at = to_utc_aware(dto.created_at)
        return dto
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao renomear backup: {str(e)}")

@router.delete("/{backup_id}")
def delete_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    backup = db.query(BackupHistory).filter(BackupHistory.id == backup_id).first()
    if not backup:
        raise HTTPException(status_code=404, detail="Backup não encontrado.")

    try:
        delete_backup_file(backup.s3_key, backup.filename)
        db.delete(backup)
        db.commit()
        return {"message": "Backup excluído com sucesso."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao excluir backup: {str(e)}")

@router.post("/bulk-delete")
def bulk_delete_backups(
    data: BulkDeleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    if not data.ids:
        raise HTTPException(status_code=400, detail="Nenhum backup selecionado.")

    backups = db.query(BackupHistory).filter(BackupHistory.id.in_(data.ids)).all()
    count = 0
    for b in backups:
        try:
            delete_backup_file(b.s3_key, b.filename)
            db.delete(b)
            count += 1
        except Exception:
            pass
    db.commit()
    return {"message": f"{count} backup(s) excluído(s) com sucesso.", "deleted_count": count}

@router.get("/schedule", response_model=BackupScheduleResponse)
def get_schedule(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    schedule = db.query(BackupSchedule).first()
    if not schedule:
        schedule = BackupSchedule(
            is_active=True,
            frequency="6h",
            destination_folder="projetobase/backups/",
            retention_max=30
        )
        db.add(schedule)
        db.commit()
        db.refresh(schedule)

    dto = BackupScheduleResponse.model_validate(schedule)
    dto.last_run_at = to_utc_aware(dto.last_run_at)
    dto.next_run_at = to_utc_aware(dto.next_run_at)
    dto.updated_at = to_utc_aware(dto.updated_at)
    return dto

@router.put("/schedule", response_model=BackupScheduleResponse)
def update_schedule(
    data: BackupScheduleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin)
):
    schedule = db.query(BackupSchedule).first()
    if not schedule:
        schedule = BackupSchedule()
        db.add(schedule)

    schedule.is_active = data.is_active
    schedule.frequency = data.frequency
    schedule.destination_folder = data.destination_folder
    schedule.retention_max = max(1, data.retention_max)
    schedule.updated_at = datetime.now(timezone.utc)

    if schedule.is_active:
        delta = parse_frequency_to_timedelta(schedule.frequency)
        schedule.next_run_at = datetime.now(timezone.utc) + delta
    else:
        schedule.next_run_at = None

    db.commit()
    db.refresh(schedule)

    # Reconfigura o scheduler em background
    setup_scheduler()

    dto = BackupScheduleResponse.model_validate(schedule)
    dto.last_run_at = to_utc_aware(dto.last_run_at)
    dto.next_run_at = to_utc_aware(dto.next_run_at)
    dto.updated_at = to_utc_aware(dto.updated_at)
    return dto
