from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

# Importaciones relativas
from ..database import get_db
from .. import models, security

router = APIRouter(
    tags=["Logística Inversa (Bajas)"]
)

# ==========================================
# LOGÍSTICA INVERSA (MÓDULO DE BAJAS)
# ==========================================
@router.post("/ampollas/baja")
def registrar_baja_ampolla(data: dict, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    epc = data.get("epc"); motivo = data.get("motivo")
    etiqueta = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.epc == epc).first()
    
    if not etiqueta: raise HTTPException(status_code=404, detail="Etiqueta RFID no encontrada")
    if etiqueta.estado == "DADO_DE_BAJA": raise HTTPException(status_code=400, detail="Ya dada de baja.")

    log = models.AuditoriaProducto(lote_id=etiqueta.lote_id, campo_modificado=f"BAJA_EPC [{epc}]", valor_anterior=etiqueta.estado, valor_nuevo=f"BAJA: {motivo}", usuario=current_user.username)
    etiqueta.estado = "DADO_DE_BAJA"
    db.add(log)
    db.commit()
    return {"status": "ok", "mensaje": "Unidad dada de baja"}

@router.post("/lotes/{lote_id}/baja")
def registrar_baja_lote_completo(lote_id: int, data: dict, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    motivo = data.get("motivo")
    lote = db.query(models.Lote).filter(models.Lote.id == lote_id).first()
    
    if not lote: raise HTTPException(status_code=404, detail="Lote no encontrado.")

    ampollas = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.lote_id == lote_id, models.EtiquetaRFID.estado != "DADO_DE_BAJA")
    cantidad = ampollas.count()
    
    if cantidad == 0: raise HTTPException(status_code=400, detail="Sin unidades activas.")

    ampollas.update({"estado": "DADO_DE_BAJA"}, synchronize_session=False)
    log = models.AuditoriaProducto(lote_id=lote_id, campo_modificado="BAJA_MASIVA_LOTE", valor_anterior=f"{cantidad} unidades", valor_nuevo=f"BAJA: {motivo}", usuario=current_user.username)
    db.add(log)
    db.commit()
    return {"status": "ok", "mensaje": f"{cantidad} unidades dadas de baja."}

@router.get("/lotes/activos-baja")
def lotes_activos_para_baja(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(
        models.Lote, func.count(models.EtiquetaRFID.epc).label("cantidad")
    ).join(models.EtiquetaRFID, models.Lote.id == models.EtiquetaRFID.lote_id)\
     .filter(models.EtiquetaRFID.estado != "DADO_DE_BAJA")\
     .group_by(models.Lote.id).all()
     
    return [{"id": l.id, "codigo_lote": l.codigo_lote, "fecha_vencimiento": l.fecha_vencimiento, "activas": c} for l, c in resultados if c > 0]