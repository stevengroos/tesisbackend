from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from datetime import datetime, timedelta
from fastapi.responses import StreamingResponse
import pandas as pd
import io

# Importaciones relativas
from ..database import get_db
from .. import models, schemas, security

router = APIRouter(
    tags=["Dashboard y Métricas"]
)

# ==========================================
# WIDGETS Y TENDENCIAS (DASHBOARD REAL)
# ==========================================
@router.get("/metricas")
def metricas_globales(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    total = db.query(models.EtiquetaRFID).count()
    entregadas = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.estado == "RECIBIDO").count()
    extraviadas = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.estado == "FALTANTE").count()
    return {"fabricadas": total, "entregadas": entregadas, "extraviadas": extraviadas}

@router.get("/metricas/tendencias")
def obtener_tendencias_mensuales(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    hoy = datetime.now()
    meses_espanol = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    tendencias = []
    
    for i in range(5, -1, -1):
        fecha_objetivo = hoy - timedelta(days=30 * i)
        mes_num = fecha_objetivo.month
        anio_num = fecha_objetivo.year
        
        envios_mes = db.query(models.Envio).filter(
            extract('month', models.Envio.fecha_salida) == mes_num,
            extract('year', models.Envio.fecha_salida) == anio_num
        ).count()
        
        alertas_mes = db.query(models.AuditoriaProducto).filter(
            extract('month', models.AuditoriaProducto.fecha_cambio) == mes_num,
            extract('year', models.AuditoriaProducto.fecha_cambio) == anio_num,
            models.AuditoriaProducto.campo_modificado.like("%BAJA%")
        ).count()
        
        tendencias.append({"mes": meses_espanol[mes_num - 1], "Despachos": envios_mes, "Alertas": alertas_mes})

    return tendencias

@router.get("/metricas/top-productos")
def obtener_top_productos(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(
        models.Producto.nombre,
        func.count(models.EtiquetaRFID.epc).label("total")
    ).join(models.Lote, models.Producto.id == models.Lote.producto_id)\
     .join(models.EtiquetaRFID, models.Lote.id == models.EtiquetaRFID.lote_id)\
     .group_by(models.Producto.nombre)\
     .order_by(func.count(models.EtiquetaRFID.epc).desc())\
     .limit(5).all()
    
    return [{"nombre": r[0], "cantidad": r[1]} for r in resultados]

@router.get("/metricas/distribucion-hospitales")
def obtener_distribucion_hospitales(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(
        models.Hospital.nombre,
        func.count(models.EtiquetaRFID.epc).label("total")
    ).join(models.Envio, models.Hospital.id == models.Envio.hospital_id)\
     .join(models.EtiquetaRFID, models.Envio.id == models.EtiquetaRFID.envio_id)\
     .filter(models.EtiquetaRFID.estado == "RECIBIDO")\
     .group_by(models.Hospital.nombre).all()
    
    return [{"hospital": r[0], "unidades": r[1]} for r in resultados]

@router.get("/lotes/{lote_id}/detalle_ampollas")
def dashboard_detalle(lote_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    res = db.query(models.EtiquetaRFID, models.Hospital).select_from(models.EtiquetaRFID).outerjoin(models.Envio, models.EtiquetaRFID.envio_id == models.Envio.id).outerjoin(models.Hospital, models.Envio.hospital_id == models.Hospital.id).filter(models.EtiquetaRFID.lote_id == lote_id).all()
    return [{"epc": a.epc, "estado": a.estado, "hospital": h.nombre if h else "Laboratorio"} for a, h in res]

# ==========================================
# CENTRO DE ALERTAS INTELIGENTES
# ==========================================
@router.get("/alertas/")
def obtener_alertas_sistema(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    alertas = []
    hoy = datetime.now().date()
    
    lotes_vencidos = db.query(models.Lote).filter(models.Lote.fecha_vencimiento < hoy).all()
    for lote in lotes_vencidos:
        alertas.append({
            "id": f"venc_{lote.id}", "tipo": "peligro", "titulo": "Lote Vencido",
            "mensaje": f"El lote {lote.codigo_lote} venció el {lote.fecha_vencimiento.strftime('%d/%m/%Y')}."
        })
        
    limite_vencimiento = hoy + timedelta(days=30)
    lotes_proximos = db.query(models.Lote).filter(models.Lote.fecha_vencimiento >= hoy, models.Lote.fecha_vencimiento <= limite_vencimiento).all()
    for lote in lotes_proximos:
        alertas.append({
            "id": f"prox_{lote.id}", "tipo": "advertencia", "titulo": "Lote Próximo a Vencer",
            "mensaje": f"El lote {lote.codigo_lote} vencerá el {lote.fecha_vencimiento.strftime('%d/%m/%Y')}."
        })

    ampollas_faltantes = db.query(models.EtiquetaRFID).filter(models.EtiquetaRFID.estado == "FALTANTE").count()
    if ampollas_faltantes > 0:
        alertas.append({
            "id": "faltantes_global", "tipo": "peligro", "titulo": "Unidades Faltantes",
            "mensaje": f"Hay {ampollas_faltantes} unidades marcadas como FALTANTES en el sistema. Revise los últimos despachos."
        })
    return alertas

# ==========================================
# AUDITORÍA GLOBAL Y EXPORTACIÓN
# ==========================================
@router.get("/auditoria/global")
def obtener_auditoria_global(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(
        models.AuditoriaProducto,
        models.Producto.nombre.label("producto_nombre"),
        models.Lote.codigo_lote.label("lote_codigo"),
        models.Hospital.nombre.label("hospital_nombre"),
        models.ActivoFijo.nombre.label("activo_nombre")
    ).outerjoin(models.Producto, models.AuditoriaProducto.producto_id == models.Producto.id)\
     .outerjoin(models.Lote, models.AuditoriaProducto.lote_id == models.Lote.id)\
     .outerjoin(models.Hospital, models.AuditoriaProducto.hospital_id == models.Hospital.id)\
     .outerjoin(models.ActivoFijo, models.AuditoriaProducto.activo_id == models.ActivoFijo.id)\
     .order_by(models.AuditoriaProducto.fecha_cambio.desc()).limit(300).all()

    logs = []
    for audit, prod_nom, lote_cod, hosp_nom, act_nom in resultados:
        entidad = "SISTEMA"; detalle = "Configuración"
        if prod_nom: entidad = "PRODUCTO"; detalle = prod_nom
        elif lote_cod: entidad = "LOTE"; detalle = f"Lote: {lote_cod}"
        elif hosp_nom: entidad = "HOSPITAL"; detalle = hosp_nom
        elif act_nom: entidad = "ACTIVO FIJO"; detalle = act_nom 

        logs.append({
            "id": audit.id, "entidad": entidad, "detalle_entidad": detalle,
            "campo_modificado": audit.campo_modificado, "valor_anterior": audit.valor_anterior,
            "valor_nuevo": audit.valor_nuevo, "fecha_cambio": audit.fecha_cambio, "usuario": audit.usuario
        })
    return logs

@router.get("/auditoria/exportar/excel")
def exportar_auditoria_excel(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(
        models.AuditoriaProducto,
        models.Producto.nombre.label("producto_nombre"),
        models.Lote.codigo_lote.label("lote_codigo"),
        models.Hospital.nombre.label("hospital_nombre"),
        models.ActivoFijo.nombre.label("activo_nombre") 
    ).outerjoin(models.Producto, models.AuditoriaProducto.producto_id == models.Producto.id)\
     .outerjoin(models.Lote, models.AuditoriaProducto.lote_id == models.Lote.id)\
     .outerjoin(models.Hospital, models.AuditoriaProducto.hospital_id == models.Hospital.id)\
     .outerjoin(models.ActivoFijo, models.AuditoriaProducto.activo_id == models.ActivoFijo.id)\
     .order_by(models.AuditoriaProducto.fecha_cambio.desc()).all()

    data = []
    for audit, prod_nom, lote_cod, hosp_nom, act_nom in resultados:
        entidad = "SISTEMA"; detalle = "Configuración"
        if prod_nom: entidad = "PRODUCTO"; detalle = prod_nom
        elif lote_cod: entidad = "LOTE"; detalle = lote_cod
        elif hosp_nom: entidad = "HOSPITAL"; detalle = hosp_nom
        elif act_nom: entidad = "ACTIVO FIJO"; detalle = act_nom

        data.append({
            "ID": audit.id, "Fecha": audit.fecha_cambio.strftime("%d/%m/%Y %H:%M"),
            "Entidad": entidad, "Referencia": detalle, "Campo": audit.campo_modificado,
            "Valor Anterior": audit.valor_anterior, "Valor Nuevo": audit.valor_nuevo, "Usuario": audit.usuario
        })

    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Auditoria')
    
    output.seek(0)
    return StreamingResponse(output, headers={'Content-Disposition': 'attachment; filename="auditoria_rfid.xlsx"'}, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')