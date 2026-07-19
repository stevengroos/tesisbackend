from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

# Importaciones relativas
from ..database import get_db
from .. import models, schemas, security

router = APIRouter(
    tags=["Activos Fijos"]
)

# ==========================================
# MÓDULO DE ACTIVOS FIJOS (CRUD CON AUDITORÍA)
# ==========================================

@router.post("/activos/", response_model=schemas.ActivoFijoOut)
def registrar_activo(activo: schemas.ActivoFijoCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_activo = db.query(models.ActivoFijo).filter(models.ActivoFijo.epc_rfid == activo.epc_rfid).first()
    db_producto = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.epc == activo.epc_rfid).first()
    
    if db_activo or db_producto:
        raise HTTPException(status_code=400, detail="Esta etiqueta RFID ya está registrada en el sistema.")
    
    nuevo_activo = models.ActivoFijo(**activo.model_dump())
    db.add(nuevo_activo)
    db.commit()
    db.refresh(nuevo_activo)
    return nuevo_activo

@router.get("/activos/", response_model=List[schemas.ActivoFijoOut])
def obtener_activos(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.ActivoFijo).order_by(models.ActivoFijo.estado.asc(), models.ActivoFijo.id.desc()).all()

@router.put("/activos/{activo_id}", response_model=schemas.ActivoFijoOut)
def actualizar_activo(activo_id: int, activo_upd: schemas.ActivoFijoCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_activo = db.query(models.ActivoFijo).filter(models.ActivoFijo.id == activo_id).first()
    if not db_activo:
        raise HTTPException(status_code=404, detail="Activo no encontrado")
    
    if db_activo.epc_rfid != activo_upd.epc_rfid:
        existente = db.query(models.ActivoFijo).filter(models.ActivoFijo.epc_rfid == activo_upd.epc_rfid).first()
        if existente:
            raise HTTPException(status_code=400, detail="El nuevo código EPC ya está en uso")

    # AUDITORÍA DE EDICIÓN
    campos = ["epc_rfid", "nombre", "tipo", "ubicacion_asignada"]
    for campo in campos:
        v_viejo = str(getattr(db_activo, campo))
        v_nuevo = str(getattr(activo_upd, campo))
        if v_viejo != v_nuevo:
            log = models.AuditoriaProducto(
                activo_id=activo_id, campo_modificado=campo.upper(),
                valor_anterior=v_viejo, valor_nuevo=v_nuevo, usuario=current_user.username
            )
            db.add(log)

    db_activo.epc_rfid = activo_upd.epc_rfid
    db_activo.nombre = activo_upd.nombre
    db_activo.tipo = activo_upd.tipo
    db_activo.ubicacion_asignada = activo_upd.ubicacion_asignada
    db.commit()
    db.refresh(db_activo)
    return db_activo

@router.delete("/activos/{activo_id}")
def dar_de_baja_activo(activo_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_activo = db.query(models.ActivoFijo).filter(models.ActivoFijo.id == activo_id).first()
    if not db_activo:
        raise HTTPException(status_code=404, detail="Activo no encontrado")
    
    # AUDITORÍA DE BAJA
    log = models.AuditoriaProducto(activo_id=activo_id, campo_modificado="ESTADO", valor_anterior=db_activo.estado, valor_nuevo="DE_BAJA", usuario=current_user.username)
    db.add(log)

    db_activo.estado = "DE_BAJA"
    db.commit()
    return {"status": "ok", "mensaje": "Activo dado de baja correctamente"}

@router.put("/activos/{activo_id}/reactivar")
def reactivar_activo(activo_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_activo = db.query(models.ActivoFijo).filter(models.ActivoFijo.id == activo_id).first()
    if not db_activo:
        raise HTTPException(status_code=404, detail="Activo no encontrado")
    
    # AUDITORÍA DE REACTIVACIÓN
    log = models.AuditoriaProducto(activo_id=activo_id, campo_modificado="ESTADO", valor_anterior=db_activo.estado, valor_nuevo="ACTIVO", usuario=current_user.username)
    db.add(log)

    db_activo.estado = "ACTIVO"
    db.commit()
    return {"status": "ok", "mensaje": "Activo reactivado correctamente"}

@router.get("/activos/auditoria/{activo_id}")
def obtener_auditoria_activo(activo_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    logs = db.query(models.AuditoriaProducto).filter(
        models.AuditoriaProducto.activo_id == activo_id
    ).order_by(models.AuditoriaProducto.fecha_cambio.desc()).all()
    return logs