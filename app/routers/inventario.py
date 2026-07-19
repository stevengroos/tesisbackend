from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List

# Importaciones relativas
from ..database import get_db
from .. import models, schemas, security

# Creamos el router
router = APIRouter(
    tags=["Catálogo e Inventario"]
)

# ==========================================
# PRODUCTOS Y AUDITORÍA
# ==========================================
@router.get("/productos/", response_model=List[schemas.Producto])
def listar_productos(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.Producto).all()

@router.post("/productos/", response_model=schemas.Producto)
def crear_producto(producto: schemas.ProductoCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    nuevo = models.Producto(**producto.model_dump())
    db.add(nuevo)
    try:
        db.commit(); db.refresh(nuevo); return nuevo
    except IntegrityError:
        db.rollback(); raise HTTPException(status_code=400, detail="SKU Duplicado")

@router.put("/productos/{producto_id}", response_model=schemas.Producto)
def actualizar_producto(producto_id: int, p_upd: schemas.ProductoCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_p = db.query(models.Producto).filter(models.Producto.id == producto_id).first()
    if not db_p: raise HTTPException(status_code=404, detail="Producto no encontrado")

    campos = ["nombre", "sku", "principio_activo", "descripcion"]
    for campo in campos:
        v_viejo = str(getattr(db_p, campo)) if getattr(db_p, campo) else ""
        v_nuevo = str(getattr(p_upd, campo)) if getattr(p_upd, campo) else ""
        if v_viejo != v_nuevo:
            log = models.AuditoriaProducto(
                producto_id=producto_id, campo_modificado=campo,
                valor_anterior=v_viejo, valor_nuevo=v_nuevo,
                usuario=current_user.username
            )
            db.add(log)

    db_p.nombre, db_p.sku = p_upd.nombre, p_upd.sku
    db_p.principio_activo, db_p.descripcion = p_upd.principio_activo, p_upd.descripcion
    db.commit(); db.refresh(db_p); return db_p

@router.get("/productos/auditoria/{producto_id}")
def obtener_auditoria_producto(producto_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    logs = db.query(models.AuditoriaProducto).filter(
        models.AuditoriaProducto.producto_id == producto_id
    ).order_by(models.AuditoriaProducto.fecha_cambio.desc()).all()
    return logs

# ==========================================
# GESTIÓN DE LOTES Y AUDITORÍA
# ==========================================
@router.get("/lotes/", response_model=List[schemas.Lote])
def listar_lotes(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.Lote).all()

@router.get("/productos/{producto_id}/lotes", response_model=List[schemas.Lote])
def lotes_por_producto(producto_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.Lote).filter(models.Lote.producto_id == producto_id).all()

@router.post("/lotes/", response_model=schemas.Lote)
def crear_lote(lote: schemas.LoteCreate, db: Session = Depends(get_db)):
    lote_existente = db.query(models.Lote).filter(models.Lote.codigo_lote == lote.codigo_lote).first()
    if lote_existente:
        raise HTTPException(status_code=400, detail=f"El código de lote '{lote.codigo_lote}' ya está registrado. Por favor, usa uno diferente.")

    nuevo = models.Lote(codigo_lote=lote.codigo_lote, fecha_vencimiento=lote.fecha_vencimiento, producto_id=lote.producto_id)
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return nuevo

@router.put("/lotes/{lote_id}", response_model=schemas.Lote)
def actualizar_lote(lote_id: int, lote_upd: schemas.LoteCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_lote = db.query(models.Lote).filter(models.Lote.id == lote_id).first()
    if not db_lote: 
        raise HTTPException(status_code=404, detail="Lote no encontrado")
    
    campos = ["codigo_lote", "producto_id", "fecha_vencimiento"]
    for campo in campos:
        v_viejo = str(getattr(db_lote, campo))
        v_nuevo = str(getattr(lote_upd, campo))
        
        if v_viejo != v_nuevo:
            log = models.AuditoriaProducto(lote_id=lote_id, campo_modificado=campo, valor_anterior=v_viejo, valor_nuevo=v_nuevo, usuario=current_user.username)
            db.add(log)

    db_lote.codigo_lote = lote_upd.codigo_lote
    db_lote.producto_id = lote_upd.producto_id
    db_lote.fecha_vencimiento = lote_upd.fecha_vencimiento
    db.commit(); db.refresh(db_lote)
    return db_lote

@router.delete("/lotes/{lote_id}")
def eliminar_lote(lote_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_lote = db.query(models.Lote).filter(models.Lote.id == lote_id).first()
    if not db_lote: raise HTTPException(status_code=404, detail="Lote no encontrado")
    db.delete(db_lote); db.commit()
    return {"status": "Lote eliminado correctamente"}

@router.get("/lotes/auditoria/{lote_id}")
def obtener_auditoria_lote(lote_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    logs = db.query(models.AuditoriaProducto).filter(
        models.AuditoriaProducto.lote_id == lote_id
    ).order_by(models.AuditoriaProducto.fecha_cambio.desc()).all()
    return logs