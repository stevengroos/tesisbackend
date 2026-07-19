from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Date, func, JSON, Boolean, Text, Float
from sqlalchemy.orm import relationship
from .database import Base
from datetime import datetime

# --- NUEVAS TABLAS DE SEGURIDAD (RBAC) ---

class Rol(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, unique=True, index=True)
    # Aquí guardaremos una lista de permisos ej: ["VER_LOTES", "CREAR_USUARIOS"]
    permisos = Column(JSON, default=[]) 
    
    usuarios = relationship("Usuario", back_populates="rol")

class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    nombre_completo = Column(String, nullable=True) 
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True) 
    
    rol_id = Column(Integer, ForeignKey("roles.id"), nullable=True)
    rol = relationship("Rol", back_populates="usuarios")

# --- TABLAS DE NEGOCIO ---

class Producto(Base):
    __tablename__ = "productos"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, index=True)
    sku = Column(String, unique=True, index=True)
    principio_activo = Column(String, nullable=True)
    descripcion = Column(String, nullable=True)
    
    lotes = relationship("Lote", back_populates="producto")

class Lote(Base):
    __tablename__ = "lotes"
    id = Column(Integer, primary_key=True, index=True)
    codigo_lote = Column(String, index=True)
    fecha_vencimiento = Column(Date)
    producto_id = Column(Integer, ForeignKey("productos.id"))
    
    producto = relationship("Producto", back_populates="lotes")
    etiquetas = relationship("EtiquetaRFID", back_populates="lote")

class EtiquetaRFID(Base):
    __tablename__ = "etiquetas_rfid"
    id = Column(Integer, primary_key=True, index=True)
    epc = Column(String, unique=True, index=True)
    estado = Column(String, default="EN_LABORATORIO")
    lote_id = Column(Integer, ForeignKey("lotes.id"))
    envio_id = Column(Integer, ForeignKey("envios.id"), nullable=True)
    
    lote = relationship("Lote", back_populates="etiquetas")

class Hospital(Base):
    __tablename__ = "hospitales"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, unique=True)
    direccion = Column(String, nullable=True)

class Envio(Base):
    __tablename__ = "envios"
    id = Column(Integer, primary_key=True, index=True)
    fecha_salida = Column(DateTime, default=func.now())
    estado_envio = Column(String)
    hospital_id = Column(Integer, ForeignKey("hospitales.id"))

# --- TABLA DE AUDITORÍA CENTRALIZADA ---

class AuditoriaProducto(Base):
    __tablename__ = "auditoria_productos"
    id = Column(Integer, primary_key=True, index=True)
    # Llaves foráneas opcionales para identificar el origen del cambio
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    lote_id = Column(Integer, ForeignKey("lotes.id"), nullable=True)
    hospital_id = Column(Integer, ForeignKey("hospitales.id"), nullable=True) # <-- AGREGADO
    activo_id = Column(Integer, ForeignKey("activos_fijos.id"), nullable=True)
    
    campo_modificado = Column(String)
    valor_anterior = Column(String)
    valor_nuevo = Column(String)
    fecha_cambio = Column(DateTime, default=func.now())
    usuario = Column(String, default="admin")
    
# ==========================================
# MÓDULO DE ACTIVOS FIJOS
# ==========================================
class ActivoFijo(Base):
    __tablename__ = "activos_fijos"

    id = Column(Integer, primary_key=True, index=True)
    epc_rfid = Column(String, unique=True, index=True)  # El código de la etiqueta
    nombre = Column(String, index=True)                 # Ej. "Notebook Lenovo"
    tipo = Column(String)                               # Ej. "Electrónica", "Mobiliario"
    ubicacion_asignada = Column(String)                 # Ej. "Almacén Central"
    estado = Column(String, default="ACTIVO")           # ACTIVO, EN_REPARACION, DE_BAJA
    
# ==========================================
# MÓDULO DE HISTORIAL DE ESCANEOS (CONTEO CÍCLICO)
# ==========================================
class RegistroEscaneo(Base):
    __tablename__ = "registro_escaneos"

    id = Column(Integer, primary_key=True, index=True)
    nombre_reporte = Column(String, default="Auditoría General")
    fecha_escaneo = Column(DateTime, default=datetime.utcnow)
    usuario = Column(String)                                # Quién hizo el escaneo
    total_medicamentos = Column(Integer, default=0)         # Cuántas ampollas leyó
    total_activos = Column(Integer, default=0)              # Cuántos activos fijos leyó
    total_desconocidos = Column(Integer, default=0)         # Cuántas etiquetas intrusas leyó
    estado = Column(String, default="FINALIZADO")           # Para futuro (FINALIZADO, CANCELADO)
    datos_escaneo = Column(Text, nullable=True) # Aquí guardaremos todo el JSON detallado
    ruta_coordenadas = Column(JSON, default=[]) # Para futuras implementaciones de mapeo de ruta dentro del hospital
    
# ==========================================
# MÓDULO DE GESTIÓN DE DISPOSITIVOS (HARDWARE)
# ==========================================
class DispositivoHardware(Base):
    __tablename__ = "dispositivos_hardware"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, unique=True, index=True) # ID único del ESP32
    nombre = Column(String)                             # Ej: "Lector Móvil Pasillo A"
    ultima_lat = Column(Float, nullable=True)
    ultima_lng = Column(Float, nullable=True)
    ultima_conexion = Column(DateTime, default=datetime.utcnow)
    estado = Column(String, default="DESCONECTADO")    # ONLINE, OFFLINE
    bateria = Column(Integer, default=100)             # Opcional: nivel de carga