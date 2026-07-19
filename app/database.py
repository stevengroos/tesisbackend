from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Tu URL de conexión actual
SQLALCHEMY_DATABASE_URL = "postgresql://postgres:Gimnasio2026@localhost:5432/tesis_rfid"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# NUEVO: Esta función gestiona la apertura y cierre automático de la BD
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()