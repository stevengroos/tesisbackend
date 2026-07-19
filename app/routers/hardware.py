from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime
import pytz
import json
import pandas as pd
import io
from fastapi.responses import StreamingResponse
import time

# Importaciones relativas
from ..database import get_db
from .. import models, security

router = APIRouter(
    tags=["Hardware, RFID y Monitoreo"]
)

# =========================================================
# 1. SIMULADOR DE HARDWARE Y RFID
# =========================================================
ultima_lectura_rfid = None

class DatosLectura(BaseModel):
    epc: str
    ubicacion: str

@router.post("/rfid/recibir")
def recibir_lectura_antena(datos: DatosLectura):
    global ultima_lectura_rfid
    ultima_lectura_rfid = datos.epc
    return {"status": "ok", "mensaje": "Código recibido por el ERP"}

@router.get("/rfid/ultima-lectura")
def obtener_ultima_lectura():
    return {"epc": ultima_lectura_rfid}


# =========================================================
# 2. HISTORIAL DE ESCANEOS (CONTEO CÍCLICO)
# =========================================================
class ReporteEscaneoCreate(BaseModel):
    nombre_reporte: str  
    total_medicamentos: int
    total_activos: int
    total_desconocidos: int
    datos_escaneo: dict
    ruta_coordenadas: list = [] 

@router.post("/rfid/historial-escaneos")
def guardar_reporte_escaneo(reporte: ReporteEscaneoCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    zona_py = pytz.timezone('America/Asuncion')
    fecha_actual_py = datetime.now(zona_py).replace(tzinfo=None)
    detalles_json = json.dumps(reporte.datos_escaneo)

    nuevo_registro = models.RegistroEscaneo(
        nombre_reporte=reporte.nombre_reporte, 
        fecha_escaneo=fecha_actual_py,
        usuario=current_user.username,
        total_medicamentos=reporte.total_medicamentos,
        total_activos=reporte.total_activos,
        total_desconocidos=reporte.total_desconocidos,
        datos_escaneo=detalles_json,
        ruta_coordenadas=reporte.ruta_coordenadas, 
        estado="FINALIZADO"
    )
    db.add(nuevo_registro)
    
    log = models.AuditoriaProducto(
        campo_modificado="NUEVO_CONTEO_INVENTARIO",
        valor_anterior="N/A",
        valor_nuevo=f"[{reporte.nombre_reporte}] Med: {reporte.total_medicamentos} | Act: {reporte.total_activos}",
        usuario=current_user.username
    )
    db.add(log)
    db.commit()
    db.refresh(nuevo_registro)
    return {"status": "ok", "id": nuevo_registro.id}

@router.get("/rfid/historial-escaneos")
def obtener_historial_escaneos(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(models.RegistroEscaneo).order_by(models.RegistroEscaneo.id.desc()).all()
    lista = []
    for r in resultados:
        try: detalles = json.loads(r.datos_escaneo) if r.datos_escaneo else {}
        except: detalles = {} 
        lista.append({
            "id": r.id, "nombre_reporte": r.nombre_reporte or "Auditoría General", 
            "fecha": r.fecha_escaneo.strftime("%d/%m/%Y %H:%M"), "usuario": r.usuario,
            "total_medicamentos": r.total_medicamentos, "total_activos": r.total_activos,
            "total_desconocidos": r.total_desconocidos, "datos_escaneo": detalles,
            "ruta_coordenadas": r.ruta_coordenadas if r.ruta_coordenadas else [],
            "estado": r.estado
        })
    return lista

@router.get("/rfid/historial-escaneos/exportar/csv")
def exportar_historial_csv(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    resultados = db.query(models.RegistroEscaneo).order_by(models.RegistroEscaneo.id.desc()).all()
    data = [{"ID Reporte": r.id, "Nombre": r.nombre_reporte, "Fecha": r.fecha_escaneo.strftime("%d/%m/%Y"), "Med": r.total_medicamentos, "Act": r.total_activos} for r in resultados]
    df = pd.DataFrame(data)
    output = io.StringIO()
    df.to_csv(output, index=False, encoding='utf-8-sig') 
    output.seek(0)
    return StreamingResponse(output, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=historial_auditorias.csv"})

@router.get("/rfid/historial-escaneos/{reporte_id}/exportar/csv")
def exportar_detalle_reporte_csv(reporte_id: int, db: Session = Depends(get_db)):
    reporte = db.query(models.RegistroEscaneo).filter(models.RegistroEscaneo.id == reporte_id).first()
    
    if not reporte:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")

    data_csv = []
    try:
        detalles = json.loads(reporte.datos_escaneo) if reporte.datos_escaneo else {}
    except:
        detalles = {}

    medicamentos = detalles.get("medicamentos", {})
    for lote_cod, items in medicamentos.items():
        for item in items:
            data_csv.append({
                "Tipo": "Medicamento",
                "EPC": item.get("epc", ""),
                "Lote Asignado": lote_cod,
                "Nombre / Detalle": item.get("producto_nombre", "")
            })

    activos = detalles.get("activos", [])
    for activo in activos:
        data_csv.append({
            "Tipo": "Activo Fijo",
            "EPC": activo.get("epc", ""),
            "Lote Asignado": "-",
            "Nombre / Detalle": activo.get("nombre", "Equipo detectado")
        })

    desconocidos = detalles.get("desconocidos", [])
    for epc in desconocidos:
        data_csv.append({
            "Tipo": "Etiqueta Desconocida",
            "EPC": epc,
            "Lote Asignado": "-",
            "Nombre / Detalle": "No registrado en sistema"
        })

    df = pd.DataFrame(data_csv)
    
    if df.empty:
        df = pd.DataFrame(columns=["Tipo", "EPC", "Lote Asignado", "Nombre / Detalle"])

    output = io.StringIO()
    df.to_csv(output, index=False, encoding='utf-8-sig') 
    output.seek(0)
    
    nombre_seguro = reporte.nombre_reporte.replace(" ", "_") if reporte.nombre_reporte else f"Reporte_{reporte_id}"
    filename = f"{nombre_seguro}_Detalle.csv"

    return StreamingResponse(
        iter([output.getvalue()]), 
        media_type="text/csv", 
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# =========================================================
# 3. GESTIÓN DE DISPOSITIVOS HARDWARE Y WEBSOCKETS
# =========================================================
class DispositivoCreate(BaseModel):
    device_id: str
    nombre: str

@router.post("/hardware/registrar")
def registrar_dispositivo(disp: DispositivoCreate, db: Session = Depends(get_db)):
    db_disp = db.query(models.DispositivoHardware).filter(models.DispositivoHardware.device_id == disp.device_id).first()
    if db_disp:
        return {"status": "ok", "mensaje": "Ya registrado"}
    nuevo = models.DispositivoHardware(device_id=disp.device_id, nombre=disp.nombre, estado="OFFLINE")
    db.add(nuevo)
    db.commit()
    return {"status": "ok"}

@router.get("/hardware/lista")
def obtener_dispositivos(db: Session = Depends(get_db)):
    return db.query(models.DispositivoHardware).all()


# --- GESTOR ÚNICO DE WEBSOCKETS ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try: await connection.send_text(message)
            except: pass

tracker_manager = ConnectionManager()

last_device_update = {}

@router.websocket("/ws/tracker/{device_id}")
async def websocket_tracker(websocket: WebSocket, device_id: str, db: Session = Depends(get_db)):
    await tracker_manager.connect(websocket)
    try:
        if device_id not in ["WEB_CLIENT", "WEB_INTERFACE", "WEB_INTERFACE_MAP"]:
            db.query(models.DispositivoHardware).filter(models.DispositivoHardware.device_id == device_id).update({"estado": "ONLINE"})
            db.commit()
        
        while True:
            data_raw = await websocket.receive_text()
            
            if device_id in ["WEB_CLIENT", "WEB_INTERFACE", "WEB_INTERFACE_MAP"]:
                continue
                
            try:
                data = json.loads(data_raw)
                
                current_time = time.time()
                last_time = last_device_update.get(device_id, 0)
                
                if current_time - last_time > 60:
                    db.query(models.DispositivoHardware).filter(models.DispositivoHardware.device_id == device_id).update({
                        "ultima_lat": data.get("lat"), 
                        "ultima_lng": data.get("lng"),
                        "ultima_conexion": datetime.utcnow(), 
                        "bateria": data.get("bateria", 100),
                        "estado": "ONLINE"
                    })
                    db.commit()
                    last_device_update[device_id] = current_time 

                # --- AGRUPACIÓN DE CARGA (REAL DB JOIN) ---
                # Usamos set() para eliminar cualquier lectura duplicada de la misma caja en el mismo segundo
                epcs_crudos = list(set(data.get("epcs_abordo", [])))
                
                resumen_carga = {
                    "lotes": {},
                    "total_leidos": len(epcs_crudos)
                }

                if epcs_crudos:
                    # 1. Hacemos la consulta uniendo EtiquetaRFID -> Lote -> Producto
                    etiquetas_data = db.query(
                        models.EtiquetaRFID.epc,
                        models.Producto.nombre.label("producto_nombre"),
                        models.Lote.codigo_lote
                    ).join(
                        models.Lote, models.EtiquetaRFID.lote_id == models.Lote.id
                    ).join(
                        models.Producto, models.Lote.producto_id == models.Producto.id
                    ).filter(
                        models.EtiquetaRFID.epc.in_(epcs_crudos)
                    ).all()

                    # 2. Creamos un diccionario de traducción rápida
                    traductor_epc = {}
                    for row in etiquetas_data:
                        traductor_epc[row.epc] = f"{row.producto_nombre} (Lote: {row.codigo_lote})"

                    # 3. Agrupamos contando usando los nombres reales de la BD
                    for epc in epcs_crudos:
                        nombre_real = traductor_epc.get(epc, "⚠️ ETIQUETA DESCONOCIDA")
                        
                        if nombre_real not in resumen_carga["lotes"]:
                            resumen_carga["lotes"][nombre_real] = 0
                        resumen_carga["lotes"][nombre_real] += 1
                
                data["resumen_carga"] = resumen_carga
                if "epcs_abordo" in data:
                    del data["epcs_abordo"]

                payload_optimizado = json.dumps(data)
                await tracker_manager.broadcast(payload_optimizado)

            except Exception as e:
                print(f"Error procesando datos del ESP32: {e}")
                pass 

    except Exception:
        tracker_manager.disconnect(websocket)
        if device_id not in ["WEB_CLIENT", "WEB_INTERFACE", "WEB_INTERFACE_MAP"]:
            db.query(models.DispositivoHardware).filter(models.DispositivoHardware.device_id == device_id).update({"estado": "OFFLINE"})
            db.commit()
            await tracker_manager.broadcast(json.dumps({"device_id": device_id, "estado": "OFFLINE"}))