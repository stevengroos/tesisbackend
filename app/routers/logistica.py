from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import datetime
import pytz

# Importaciones relativas
from ..database import get_db
from .. import models, schemas, security

router = APIRouter(
    tags=["Logística y Despachos"]
)

# ==========================================
# HOSPITALES Y AUDITORÍA
# ==========================================
@router.get("/hospitales/", response_model=List[schemas.Hospital])
def listar_hospitales(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.Hospital).all()

@router.post("/hospitales/", response_model=schemas.Hospital)
def crear_hospital(hosp: schemas.HospitalCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    nuevo = models.Hospital(**hosp.model_dump())
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return nuevo

@router.put("/hospitales/{hospital_id}", response_model=schemas.Hospital)
def actualizar_hospital(hospital_id: int, h_upd: schemas.HospitalCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_h = db.query(models.Hospital).filter(models.Hospital.id == hospital_id).first()
    if not db_h: 
        raise HTTPException(status_code=404, detail="Hospital no encontrado")
    
    campos = ["nombre", "direccion"]
    for campo in campos:
        v_viejo = str(getattr(db_h, campo)) if getattr(db_h, campo) else ""
        v_nuevo = str(getattr(h_upd, campo)) if getattr(h_upd, campo) else ""
        
        if v_viejo != v_nuevo:
            log = models.AuditoriaProducto(
                hospital_id=hospital_id,
                campo_modificado=campo,
                valor_anterior=v_viejo,
                valor_nuevo=v_nuevo,
                usuario=current_user.username
            )
            db.add(log)

    db_h.nombre = h_upd.nombre
    db_h.direccion = h_upd.direccion
    db.commit()
    db.refresh(db_h)
    return db_h

@router.get("/hospitales/auditoria/{hospital_id}")
def obtener_auditoria_hospital(hospital_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    logs = db.query(models.AuditoriaProducto).filter(
        models.AuditoriaProducto.hospital_id == hospital_id
    ).order_by(models.AuditoriaProducto.fecha_cambio.desc()).all()
    return logs

# ==========================================
# GESTIÓN DE ENVÍOS / DESPACHOS
# ==========================================
@router.get("/envios/historial")
def historial_completo(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    query = db.query(
        models.Envio.id, 
        models.Envio.fecha_salida, 
        models.Envio.estado_envio, 
        models.Hospital.nombre.label("hospital_nombre")
    ).outerjoin(models.Hospital, models.Envio.hospital_id == models.Hospital.id).order_by(models.Envio.id.desc()).all() 
    
    return [{
        "id": r.id, 
        "fecha_salida": r.fecha_salida.strftime("%d/%m/%Y"), 
        "estado_envio": r.estado_envio, 
        "hospital_nombre": r.hospital_nombre if r.hospital_nombre else "Stock Lab"
    } for r in query]

@router.get("/envios/{envio_id}/detalle")
def detalle_envio_tags(envio_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.envio_id == envio_id).all()

@router.post("/envios/por-lote")
def despachar_lote(envio: schemas.EnvioLoteCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    zona_py = pytz.timezone('America/Asuncion')
    fecha_actual_py = datetime.now(zona_py).replace(tzinfo=None)
    
    nuevo_envio = models.Envio(hospital_id=envio.hospital_id, fecha_salida=fecha_actual_py, estado_envio="EN_TRANSITO")
    db.add(nuevo_envio)
    db.commit()
    db.refresh(nuevo_envio)
    
    db.query(models.EtiquetaRFID).filter(
        models.EtiquetaRFID.lote_id == envio.lote_id, 
        models.EtiquetaRFID.estado.in_(["EN_LABORATORIO", "FABRICADA"])
    ).update({"envio_id": nuevo_envio.id, "estado": "EN_TRANSITO"}, synchronize_session=False)
    
    db.commit()
    return nuevo_envio