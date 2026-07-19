from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from pydantic import BaseModel

# Importaciones relativas
from ..database import get_db
from .. import models, security

router = APIRouter(
    tags=["Operaciones RFID y Trazabilidad"]
)

# --- VARIABLES GLOBALES DE SESIÓN (ANTENAS RFID) ---
LOTE_ACTIVO_ID = None      
ENVIO_RECEPCION_ID = None  

# ==========================================
# 1. CONTROL DE SESIONES RFID
# ==========================================
@router.get("/lotes/activo")
def obtener_lote_activo(current_user: models.Usuario = Depends(security.get_current_user)):
    return {"lote_id": LOTE_ACTIVO_ID}

@router.post("/lotes/{lote_id}/activar")
def activar_lote(lote_id: int, current_user: models.Usuario = Depends(security.get_current_user)):
    global LOTE_ACTIVO_ID, ENVIO_RECEPCION_ID
    ENVIO_RECEPCION_ID = None 
    LOTE_ACTIVO_ID = lote_id
    return {"status": "Registro Activo", "lote_id": LOTE_ACTIVO_ID}

@router.post("/lotes/desactivar")
def desactivar_escaneo(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    global LOTE_ACTIVO_ID, ENVIO_RECEPCION_ID
    if ENVIO_RECEPCION_ID:
        ampollas_no_leidas = db.query(models.EtiquetaRFID).filter(
            models.EtiquetaRFID.envio_id == ENVIO_RECEPCION_ID,
            models.EtiquetaRFID.estado == "EN_TRANSITO"
        )
        conteo_faltantes = ampollas_no_leidas.count()
        ampollas_no_leidas.update({"estado": "FALTANTE"}, synchronize_session=False)
        envio = db.query(models.Envio).filter(models.Envio.id == ENVIO_RECEPCION_ID).first()
        if envio:
            envio.estado_envio = "FINALIZADO_CON_FALTANTES" if conteo_faltantes > 0 else "RECIBIDO"
        db.commit()
    LOTE_ACTIVO_ID = None
    ENVIO_RECEPCION_ID = None
    return {"status": "Sesión finalizada"}

@router.post("/envios/{envio_id}/iniciar-recepcion")
def iniciar_recepcion(envio_id: int, current_user: models.Usuario = Depends(security.get_current_user)):
    global ENVIO_RECEPCION_ID, LOTE_ACTIVO_ID
    LOTE_ACTIVO_ID = None 
    ENVIO_RECEPCION_ID = envio_id
    return {"status": "Modo Recepción Activo", "envio_id": envio_id}

@router.get("/lotes/disponibles")
def lotes_disponibles_para_envio(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(
        models.Lote, func.count(models.EtiquetaRFID.epc).label("cantidad")
    ).join(models.EtiquetaRFID, models.Lote.id == models.EtiquetaRFID.lote_id)\
     .filter(models.EtiquetaRFID.estado == "EN_LABORATORIO")\
     .group_by(models.Lote.id).all()
    return [{"id": l.id, "codigo_lote": l.codigo_lote, "fecha_vencimiento": l.fecha_vencimiento, "disponibles": c} for l, c in resultados]

# ==========================================
# 2. RECEPCIÓN DE LECTURAS (HARDWARE)
# ==========================================
@router.post("/ampollas/")
def procesar_lectura_rfid(data: dict, db: Session = Depends(get_db)):
    global LOTE_ACTIVO_ID, ENVIO_RECEPCION_ID
    if LOTE_ACTIVO_ID:
        nueva = models.EtiquetaRFID(epc=data["epc"], lote_id=LOTE_ACTIVO_ID, estado="EN_LABORATORIO")
        db.add(nueva)
        try: 
            db.commit()
            return {"status": "registrada"}
        except IntegrityError: 
            db.rollback()
            return {"status": "duplicada"}
            
    if ENVIO_RECEPCION_ID:
        ampolla = db.query(models.EtiquetaRFID).filter(
            models.EtiquetaRFID.epc == data["epc"], 
            models.EtiquetaRFID.envio_id == ENVIO_RECEPCION_ID
        ).first()
        if ampolla:
            if ampolla.estado == "RECIBIDO": 
                return {"status": "ya_estaba_recibida"}
            ampolla.estado = "RECIBIDO"
            db.commit()
            return {"status": "recepcion_confirmada"}
            
    return {"status": "error"}

# ==========================================
# 3. TRAZABILIDAD INVERSA (BÚSQUEDA POR EPC)
# ==========================================
@router.get("/trazabilidad/{epc}")
def obtener_trazabilidad_unitaria(epc: str, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    etiqueta = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.epc == epc).first()
    if not etiqueta: raise HTTPException(status_code=404, detail="Etiqueta RFID no encontrada")

    lote = etiqueta.lote
    producto = lote.producto if lote else None
    
    envio_info = None
    if etiqueta.envio_id:
        envio = db.query(models.Envio).filter(models.Envio.id == etiqueta.envio_id).first()
        hospital = db.query(models.Hospital).filter(models.Hospital.id == envio.hospital_id).first() if envio else None
        envio_info = {
            "id_envio": envio.id if envio else None,
            "fecha_salida": envio.fecha_salida if envio else None,
            "hospital": hospital.nombre if hospital else "Desconocido"
        }

    return {
        "epc": etiqueta.epc, "estado_actual": etiqueta.estado,
        "producto": {"nombre": producto.nombre if producto else "Desconocido", "sku": producto.sku if producto else "N/A"},
        "lote": {"codigo": lote.codigo_lote if lote else "N/A", "vencimiento": lote.fecha_vencimiento if lote else "N/A"},
        "logistica": envio_info
    }

# ==========================================
# 4. CONTROL DE INVENTARIO CIEGO (SÚPER BUSCADOR)
# ==========================================
class LecturaInventario(BaseModel):
    epc: str

@router.post("/rfid/control-inventario")
def procesar_lectura_inventario(datos: LecturaInventario, db: Session = Depends(get_db)):
    activo = db.query(models.ActivoFijo).filter(models.ActivoFijo.epc_rfid == datos.epc).first()
    if activo and activo.estado != "DE_BAJA":
        return {"tipo_hallazgo": "ACTIVO_FIJO", "epc": activo.epc_rfid, "nombre": activo.nombre, "ubicacion_asignada": activo.ubicacion_asignada, "estado": activo.estado}

    ampolla = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.epc == datos.epc).first()
    if ampolla:
        lote = db.query(models.Lote).filter(models.Lote.id == ampolla.lote_id).first()
        producto = db.query(models.Producto).filter(models.Producto.id == lote.producto_id).first() if lote else None
        return {"tipo_hallazgo": "MEDICAMENTO", "epc": ampolla.epc, "lote_codigo": lote.codigo_lote if lote else "Desconocido", "producto_nombre": producto.nombre if producto else "Desconocido", "estado_actual": ampolla.estado}

    return {"tipo_hallazgo": "DESCONOCIDO", "epc": datos.epc, "mensaje": "Etiqueta no registrada en el sistema."}