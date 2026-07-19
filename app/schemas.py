from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional, List

# --- SCHEMAS DE SEGURIDAD (ROLES Y USUARIOS) ---
class RolBase(BaseModel):
    nombre: str
    permisos: List[str] = []

class RolCreate(RolBase):
    pass

class Rol(RolBase):
    id: int

    class Config:
        from_attributes = True

class UsuarioBase(BaseModel):
    username: str
    nombre_completo: Optional[str] = None
    rol_id: Optional[int] = None
    is_active: bool = True

class UsuarioCreate(UsuarioBase):
    password: str

class UsuarioUpdate(BaseModel):
    username: Optional[str] = None
    nombre_completo: Optional[str] = None
    password: Optional[str] = None
    rol_id: Optional[int] = None
    is_active: Optional[bool] = None

class Usuario(UsuarioBase):
    id: int
    rol: Optional[Rol] = None # Al pedir un usuario, nos traerá su rol y permisos de paso

    class Config:
        from_attributes = True


# --- SCHEMAS DE PRODUCTO ---
class ProductoBase(BaseModel):
    nombre: str
    sku: str
    principio_activo: Optional[str] = None
    descripcion: Optional[str] = None

class ProductoCreate(ProductoBase):
    pass

class Producto(ProductoBase):
    id: int

    class Config:
        from_attributes = True

# --- SCHEMAS DE AUDITORÍA ---
class AuditoriaProducto(BaseModel):
    id: int
    producto_id: int
    campo_modificado: str
    valor_anterior: str
    valor_nuevo: str
    fecha_cambio: datetime
    usuario: str

    class Config:
        from_attributes = True

# --- SCHEMAS DE LOTE ---
class LoteBase(BaseModel):
    codigo_lote: str
    fecha_vencimiento: date
    producto_id: int

class LoteCreate(LoteBase):
    pass

class Lote(LoteBase):
    id: int

    class Config:
        from_attributes = True

# --- SCHEMAS DE ETIQUETA RFID (AMPOLLAS) ---
class EtiquetaRFIDBase(BaseModel):
    epc: str
    lote_id: int
    estado: str = "EN_LABORATORIO"

class EtiquetaRFID(EtiquetaRFIDBase):
    id: int
    envio_id: Optional[int] = None

    class Config:
        from_attributes = True

# --- SCHEMAS DE HOSPITAL ---
class HospitalBase(BaseModel):
    nombre: str
    direccion: Optional[str] = None

class HospitalCreate(HospitalBase):
    pass

class Hospital(HospitalBase):
    id: int

    class Config:
        from_attributes = True

# --- SCHEMAS DE ENVÍOS ---
class EnvioBase(BaseModel):
    hospital_id: int
    estado_envio: str = "EN_TRANSITO"

class EnvioCreate(EnvioBase):
    pass

class Envio(EnvioBase):
    id: int
    fecha_salida: datetime

    class Config:
        from_attributes = True

class EnvioLoteCreate(BaseModel):
    hospital_id: int
    lote_id: int
    
# ==========================================
# ESQUEMAS DE ACTIVOS FIJOS
# ==========================================
class ActivoFijoBase(BaseModel):
    epc_rfid: str
    nombre: str
    tipo: str
    ubicacion_asignada: str

class ActivoFijoCreate(ActivoFijoBase):
    pass

class ActivoFijoOut(ActivoFijoBase):
    id: int
    estado: str

    class Config:
        from_attributes = True