from app.database import engine
from app.models import Usuario, Rol, Base

print("1. Borrando tabla vieja de usuarios (si existe)...")
Usuario.__table__.drop(engine, checkfirst=True)
Rol.__table__.drop(engine, checkfirst=True)

print("2. Creando tablas con la nueva estructura de Seguridad...")
Base.metadata.create_all(bind=engine)

print("✅ ¡Listo! Base de datos actualizada con éxito.")