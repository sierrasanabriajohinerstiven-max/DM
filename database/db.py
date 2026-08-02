from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config import DATABASE_URL

engine = create_engine(DATABASE_URL)


@event.listens_for(engine, "connect")
def _activar_foreign_keys(dbapi_connection, connection_record):
    # SQLite ignora las FK por defecto; sin esto, las relaciones no se validan.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine)


def init_db():
    from models.base import Base
    import models.producto  # noqa: F401 (registra los modelos en Base.metadata)
    import models.zona  # noqa: F401
    import models.ubicacion  # noqa: F401
    import models.cliente  # noqa: F401
    import models.empleado  # noqa: F401
    import models.asignacion  # noqa: F401
    import models.asignacion_detalle  # noqa: F401
    import models.deuda  # noqa: F401
    import models.venta  # noqa: F401
    import models.cierre  # noqa: F401
    import models.usuario  # noqa: F401

    Base.metadata.create_all(engine)
