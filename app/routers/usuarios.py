from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import List

# Importaciones relativas
from ..database import get_db
from .. import models, schemas, security

router = APIRouter(
    tags=["Seguridad y Usuarios"]
)

# ==========================================
# 1. LOGIN / TOKEN
# ==========================================
@router.post("/token")
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.Usuario).filter(models.Usuario.username == form_data.username).first()
    
    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Usuario inactivo")

    rol_nombre = user.rol.nombre if user.rol else "SIN_ROL"
    permisos = user.rol.permisos if user.rol else []

    access_token = security.create_access_token(
        data={"sub": user.username, "rol": rol_nombre, "permisos": permisos}
    )
    
    return {
        "access_token": access_token, 
        "token_type": "bearer",
        "usuario": {
            "id": user.id,
            "username": user.username,
            "nombre_completo": user.nombre_completo,
            "rol": rol_nombre,
            "permisos": permisos
        }
    }

# ==========================================
# 2. GESTIÓN DE ROLES (CRUD COMPLETO)
# ==========================================
@router.get("/roles/", response_model=List[schemas.Rol])
def listar_roles(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.Rol).all()

@router.post("/roles/", response_model=schemas.Rol)
def crear_rol(rol: schemas.RolCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_rol = db.query(models.Rol).filter(models.Rol.nombre == rol.nombre).first()
    if db_rol:
        raise HTTPException(status_code=400, detail="El rol ya existe")
    nuevo_rol = models.Rol(nombre=rol.nombre, permisos=rol.permisos)
    db.add(nuevo_rol)
    db.commit()
    db.refresh(nuevo_rol)
    return nuevo_rol

@router.put("/roles/{rol_id}", response_model=schemas.Rol)
def actualizar_rol(rol_id: int, rol_upd: schemas.RolCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_rol = db.query(models.Rol).filter(models.Rol.id == rol_id).first()
    if not db_rol:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    
    if db_rol.nombre != rol_upd.nombre:
        existente = db.query(models.Rol).filter(models.Rol.nombre == rol_upd.nombre).first()
        if existente:
            raise HTTPException(status_code=400, detail="Ya existe otro rol con este nombre")
            
    db_rol.nombre = rol_upd.nombre
    db_rol.permisos = rol_upd.permisos
    db.commit()
    db.refresh(db_rol)
    return db_rol

@router.delete("/roles/{rol_id}")
def eliminar_rol(rol_id: int, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_rol = db.query(models.Rol).filter(models.Rol.id == rol_id).first()
    if not db_rol:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    
    usuarios_usando_rol = db.query(models.Usuario).filter(models.Usuario.rol_id == rol_id).first()
    if usuarios_usando_rol:
        raise HTTPException(status_code=400, detail="No puedes eliminar este rol porque hay usuarios usándolo.")
        
    db.delete(db_rol)
    db.commit()
    return {"status": "Rol eliminado correctamente"}


# ==========================================
# 3. GESTIÓN DE USUARIOS (CRUD COMPLETO)
# ==========================================
@router.get("/usuarios/", response_model=List[schemas.Usuario])
def listar_usuarios(db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    return db.query(models.Usuario).all()

@router.post("/usuarios/", response_model=schemas.Usuario)
def crear_usuario(usuario: schemas.UsuarioCreate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_user = db.query(models.Usuario).filter(models.Usuario.username == usuario.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="El nombre de usuario ya está en uso")
    
    hashed_pw = security.get_password_hash(usuario.password)
    nuevo_usuario = models.Usuario(
        username=usuario.username,
        nombre_completo=usuario.nombre_completo,
        hashed_password=hashed_pw,
        rol_id=usuario.rol_id,
        is_active=usuario.is_active
    )
    db.add(nuevo_usuario)
    db.commit()
    db.refresh(nuevo_usuario)
    return nuevo_usuario

@router.put("/usuarios/{usuario_id}", response_model=schemas.Usuario)
def actualizar_usuario(usuario_id: int, user_upd: schemas.UsuarioUpdate, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    db_user = db.query(models.Usuario).filter(models.Usuario.id == usuario_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    if user_upd.username is not None:
        existente = db.query(models.Usuario).filter(models.Usuario.username == user_upd.username, models.Usuario.id != usuario_id).first()
        if existente:
            raise HTTPException(status_code=400, detail="El nombre de usuario ya está en uso")
        db_user.username = user_upd.username
    
    if user_upd.nombre_completo is not None:
        db_user.nombre_completo = user_upd.nombre_completo
        
    if user_upd.password:
        db_user.hashed_password = security.get_password_hash(user_upd.password)
        
    if user_upd.rol_id is not None:
        db_user.rol_id = user_upd.rol_id
        
    if user_upd.is_active is not None:
        db_user.is_active = user_upd.is_active

    db.commit()
    db.refresh(db_user)
    return db_user


# ==========================================
# 4. PERFIL DEL USUARIO ACTIVO (MI PERFIL)
# ==========================================
@router.get("/usuarios/me", response_model=schemas.Usuario)
def obtener_mi_perfil(current_user: models.Usuario = Depends(security.get_current_user)):
    return current_user

@router.put("/usuarios/me/password")
def cambiar_mi_password(data: dict, db: Session = Depends(get_db), current_user: models.Usuario = Depends(security.get_current_user)):
    password_actual = data.get("current_password")
    nueva_clave = data.get("new_password")
    confirmar_clave = data.get("confirm_password")

    if not security.verify_password(password_actual, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="La contraseña actual es incorrecta")

    if nueva_clave != confirmar_clave:
        raise HTTPException(status_code=400, detail="La nueva contraseña y la confirmación no coinciden")

    if len(nueva_clave) < 6:
        raise HTTPException(status_code=400, detail="La nueva contraseña debe tener al menos 6 caracteres")
    
    current_user.hashed_password = security.get_password_hash(nueva_clave)
    db.commit()
    return {"status": "Contraseña actualizada correctamente"}