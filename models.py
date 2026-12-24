from sqlalchemy import Boolean, CHAR, Column, Date, String, Integer, Float, ForeignKey, DateTime, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator
from database import Base
from datetime import datetime, timezone
import uuid
import enum


class GUID(TypeDecorator):
    """Platform-independent UUID type.

    Uses PostgreSQL's native UUID type in production and stores UUID strings on
    lightweight local/test databases such as SQLite.
    """

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if not isinstance(value, uuid.UUID):
            value = uuid.UUID(str(value))
        return value if dialect.name == "postgresql" else str(value)

    def process_result_value(self, value, dialect):
        if value is None or isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))

# ==========================================
# ==========================================
# ENUMS
# ==========================================
class EspeciePermitida(str, enum.Enum):
    GATO = "Gato"
    PERRO = "Perro"

# ==========================================
# MODELOS DE BASE DE DATOS
# ==========================================
class Nivel(Base):
    __tablename__ = "niveles"
    
    nivel = Column(Integer, primary_key=True)
    titulo = Column(String(50), nullable=False)
    puntos_requeridos = Column(Integer, nullable=False)

class Usuario(Base):
    __tablename__ = "usuarios"
    
    id_usuario = Column(GUID(), primary_key=True, default=uuid.uuid4)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    is_admin = Column(Boolean, default=False, server_default="false", nullable=False)
    puntos_totales = Column(Integer, default=0)
    puntos_logros = Column(Integer, default=0, nullable=False)
    nivel_actual = Column(Integer, ForeignKey("niveles.nivel"), default=1)
    fecha_creacion = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # Last catch, used to enforce waiting time and plausible travel speed.
    ultima_captura_en = Column(DateTime(timezone=True), nullable=True)
    ultima_captura_latitud = Column(Float, nullable=True)
    ultima_captura_longitud = Column(Float, nullable=True)
    # Last confirmation, which must also be a place the player could have reached.
    ultima_confirmacion_en = Column(DateTime(timezone=True), nullable=True)
    ultima_confirmacion_latitud = Column(Float, nullable=True)
    ultima_confirmacion_longitud = Column(Float, nullable=True)
    # SHA-256 of the one-time recovery code; the code itself is never stored.
    codigo_recuperacion = Column(String(64), nullable=True)
    # Raised on password reset, which signs out every older session.
    version_token = Column(Integer, default=0, server_default="0", nullable=False)
    # Set by a moderator. A blocked player cannot log in.
    bloqueado = Column(Boolean, default=False, server_default="false", nullable=False)
    # puntos_logros is everything earned; this is how much of it was spent in the shop.
    patitas_gastadas = Column(Integer, default=0, server_default="0", nullable=False)
    # Equipped shop items. NULL means the avatar of the current level and no frame.
    avatar = Column(String(40), nullable=True)
    marco = Column(String(40), nullable=True)

    # Relaciones para acceder rápidamente a los registros creados por el usuario
    animales_descubiertos_rel = relationship("Animal", back_populates="descubridor")
    avistamientos_realizados_rel = relationship("Avistamiento", back_populates="usuario")
    confirmaciones_realizadas_rel = relationship("Confirmacion", back_populates="usuario")
    logros_rel = relationship("LogroUsuario", back_populates="usuario", cascade="all, delete-orphan")

    @property
    def patitas(self):
        """Patitas left to spend. Losing an achievement after spending can put the sum below zero."""
        return max(0, (self.puntos_logros or 0) - (self.patitas_gastadas or 0))

    # Propiedades dinámicas para el perfil de usuario
    @property
    def animales_descubiertos(self):
        return len(self.animales_descubiertos_rel)

    @property
    def avistamientos_realizados(self):
        return len(self.avistamientos_realizados_rel)

    @property
    def confirmaciones_realizadas(self):
        return len(self.confirmaciones_realizadas_rel)

class Animal(Base):
    __tablename__ = "animales"
    
    id_animal = Column(GUID(), primary_key=True, default=uuid.uuid4)
    id_descubridor = Column(GUID(), ForeignKey("usuarios.id_usuario"), index=True, nullable=False)
    nombre = Column(String(80), nullable=True)
    especie = Column(SQLEnum(EspeciePermitida), nullable=False)
    color_principal = Column(String(50), nullable=False)
    # Breed id chosen by the player (see achievements.BREEDS); NULL means "not sure".
    raza = Column(String(40), nullable=True)
    foto_principal = Column(String(255), nullable=True)
    
    fecha_primer_avistamiento = Column(DateTime(timezone=True), nullable=False)
    fecha_ultimo_avistamiento = Column(DateTime(timezone=True), index=True, nullable=False)
    total_avistamientos = Column(Integer, default=1)
    ultima_latitud = Column(Float, index=True, nullable=False)
    ultima_longitud = Column(Float, nullable=False)
    
    # Relaciones
    descubridor = relationship("Usuario", back_populates="animales_descubiertos_rel")
    avistamientos = relationship("Avistamiento", back_populates="animal", cascade="all, delete-orphan")

    @property
    def cantidad_confirmaciones(self):
        """Suma las confirmaciones de todos los avistamientos de este animal"""
        return sum(len(a.confirmaciones) for a in self.avistamientos)


class LogroUsuario(Base):
    __tablename__ = "logros_usuarios"

    id_logro_usuario = Column(GUID(), primary_key=True, default=uuid.uuid4)
    id_usuario = Column(GUID(), ForeignKey("usuarios.id_usuario"), nullable=False)
    clave_logro = Column(String(80), nullable=False)
    puntos_otorgados = Column(Integer, nullable=False, default=0)
    fecha_desbloqueo = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    usuario = relationship("Usuario", back_populates="logros_rel")

    __table_args__ = (
        UniqueConstraint("id_usuario", "clave_logro", name="_usuario_logro_uc"),
    )

class Compra(Base):
    __tablename__ = "compras"

    id_compra = Column(GUID(), primary_key=True, default=uuid.uuid4)
    id_usuario = Column(GUID(), ForeignKey("usuarios.id_usuario"), nullable=False)
    articulo = Column(String(40), nullable=False)
    precio = Column(Integer, nullable=False)
    fecha_creacion = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (UniqueConstraint("id_usuario", "articulo", name="_usuario_articulo_uc"),)


class Reporte(Base):
    """A player's complaint about an animal's profile or about one sighting of it."""
    __tablename__ = "reportes"

    id_reporte = Column(GUID(), primary_key=True, default=uuid.uuid4)
    # NULL once the player who reported deletes their account.
    id_usuario = Column(GUID(), ForeignKey("usuarios.id_usuario"), nullable=True)
    tipo = Column(String(20), nullable=False)
    # No foreign key: the report outlives the content a moderator removes.
    id_objeto = Column(GUID(), index=True, nullable=False)
    motivo = Column(String(30), nullable=False)
    detalle = Column(String(255), nullable=False, default="")
    # pendiente, descartado, eliminado or bloqueado
    estado = Column(String(20), index=True, nullable=False, default="pendiente")
    fecha_creacion = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    fecha_revision = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (UniqueConstraint("id_usuario", "tipo", "id_objeto", name="_reporte_unico_uc"),)


class Avistamiento(Base):
    __tablename__ = "avistamientos"
    
    id_avistamiento = Column(GUID(), primary_key=True, default=uuid.uuid4)
    id_animal = Column(GUID(), ForeignKey("animales.id_animal"), index=True, nullable=False)
    id_usuario = Column(GUID(), ForeignKey("usuarios.id_usuario"), index=True, nullable=False)
    
    latitud = Column(Float, nullable=False)
    longitud = Column(Float, nullable=False)
    descripcion = Column(String(255), nullable=False)
    foto_url = Column(String(255), nullable=True)
    fecha_creacion = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # The day it was for the player, used by streaks. NULL on older sightings.
    fecha_local = Column(Date, nullable=True)

    # Relaciones
    animal = relationship("Animal", back_populates="avistamientos")
    usuario = relationship("Usuario", back_populates="avistamientos_realizados_rel")
    confirmaciones = relationship("Confirmacion", back_populates="avistamiento", cascade="all, delete-orphan")

    @property
    def cantidad_confirmaciones(self):
        """Retorna el número de personas que han confirmado este avistamiento particular"""
        return len(self.confirmaciones)

class Foto(Base):
    """An uploaded photo. Each one can be used for a single catch."""
    __tablename__ = "fotos"

    id_foto = Column(GUID(), primary_key=True, default=uuid.uuid4)
    id_usuario = Column(GUID(), ForeignKey("usuarios.id_usuario"), index=True, nullable=False)
    url = Column(String(255), unique=True, nullable=False)
    huella = Column(String(64), index=True, nullable=False)
    usada = Column(Boolean, default=False, server_default="false", nullable=False)
    fecha_creacion = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

class Confirmacion(Base):
    __tablename__ = "confirmaciones"

    id_confirmacion = Column(GUID(), primary_key=True, default=uuid.uuid4)
    id_usuario = Column(GUID(), ForeignKey("usuarios.id_usuario"), nullable=False)
    id_avistamiento = Column(GUID(), ForeignKey("avistamientos.id_avistamiento"), index=True, nullable=False)
    fecha_confirmacion = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # XP the author of the sighting got for it. 0 on confirmations from before authors were rewarded.
    xp_autor = Column(Integer, default=0, server_default="0", nullable=False)

    # Relaciones
    usuario = relationship("Usuario", back_populates="confirmaciones_realizadas_rel")
    avistamiento = relationship("Avistamiento", back_populates="confirmaciones")

    # RESTRICCIÓN FÍSICA DE BASE DE DATOS: Previene que un usuario confirme dos veces el mismo avistamiento
    __table_args__ = (
        UniqueConstraint('id_usuario', 'id_avistamiento', name='_usuario_avistamiento_uc'),
    )
