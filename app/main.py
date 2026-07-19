from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# --- IMPORTACIONES LOCALES ---
from .database import engine
from . import models

# --- IMPORTAMOS TODOS LOS ROUTERS ---
from .routers import (
    usuarios, 
    inventario, 
    hardware, 
    logistica, 
    activos, 
    dashboard, 
    bajas, 
    operaciones
)

# Inicialización de la base de datos
models.Base.metadata.create_all(bind=engine)

# Configuración de la aplicación
app = FastAPI(
    title="Sistema RFID Farmacéutico - Trazabilidad Total",
    description="API Core Modularizada para Gestión ERP y Trazabilidad RFID",
    version="2.0.0"
)

# Configuración de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# CONEXIÓN DE MÓDULOS (ROUTERS)
# ==========================================
app.include_router(usuarios.router)
app.include_router(inventario.router) 
app.include_router(hardware.router) 
app.include_router(logistica.router)
app.include_router(activos.router) 
app.include_router(dashboard.router)
app.include_router(bajas.router)
app.include_router(operaciones.router)

# Ruta raíz de comprobación de salud (Health Check)
@app.get("/", tags=["Sistema"])
def read_root():
    return {
        "status": "online", 
        "mensaje": "Backend RFID Farmacéutico operativo y modularizado correctamente. 🚀"
    }