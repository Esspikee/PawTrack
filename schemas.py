from pydantic import AfterValidator, BaseModel, Field, EmailStr, field_validator
from typing import Annotated, List, Literal, Optional
from datetime import datetime
from models import EspeciePermitida
import uuid

# ==========================================
# CONTRASEÑAS
# ==========================================
def _password_dentro_del_limite_bcrypt(v: str) -> str:
    # bcrypt (5.x) lanza ValueError por encima de 72 BYTES (no caracteres).
    if len(v.encode("utf-8")) > 72:
        raise ValueError("La contraseña no puede exceder 72 bytes.")
    if not v.strip():
        raise ValueError("La contraseña no puede estar vacía.")
    return v

NuevaPassword = Annotated[str, Field(min_length=8), AfterValidator(_password_dentro_del_limite_bcrypt)]

# ==========================================
# ESQUEMAS DE USUARIO
# ==========================================
class UsuarioBase(BaseModel):
    username: str
    email: str

class UsuarioPublico(BaseModel):
    """Esquema seguro para listar usuarios públicamente (sin email)."""
    id_usuario: uuid.UUID
    username: str
    puntos_totales: int
    puntos_logros: int
    nivel_actual: int
    fecha_creacion: datetime
    animales_descubiertos: int
    avistamientos_realizados: int
    confirmaciones_realizadas: int

    class Config:
        from_attributes = True

class UsuarioCreate(UsuarioBase):
    username: str = Field(..., min_length=1, max_length=50, pattern=r"\S")
    # Validación de formato de email SOLO en la entrada (creación). Los modelos
    # de respuesta mantienen 'email: str' para no romper la serialización de
    # filas antiguas que pudieran tener un email no conforme (evita 500).
    email: EmailStr = Field(..., max_length=100)
    password: NuevaPassword

    @field_validator("username")
    @classmethod
    def username_sin_espacios_extremos(cls, v: str) -> str:
        return v.strip()

class UsuarioResponse(UsuarioBase):
    is_admin: bool = False
    patitas: int
    avatar: Optional[str] = None
    marco: Optional[str] = None
    id_usuario: uuid.UUID
    puntos_totales: int
    puntos_logros: int
    nivel_actual: int
    fecha_creacion: datetime
    animales_descubiertos: int
    avistamientos_realizados: int
    confirmaciones_realizadas: int

    class Config:
        from_attributes = True

class UsuarioRegistrado(UsuarioResponse):
    # Shown once, right after signing up.
    codigo_recuperacion: str

class CodigoRecuperacionResponse(BaseModel):
    codigo_recuperacion: str

class PasswordActual(BaseModel):
    password: str

class RecuperarCuenta(BaseModel):
    email: str = Field(..., max_length=100)
    codigo: str = Field(..., max_length=40)
    password_nueva: NuevaPassword


class LogroResponse(BaseModel):
    clave: str
    titulo: str
    descripcion: str
    icono: str
    puntos: int
    patitas: int
    objetivo: int
    progreso: int
    completado: bool
    categoria: str
    categoria_titulo: str
    rareza: str
    rareza_titulo: str
    oculto: bool
    fecha_desbloqueo: Optional[datetime] = None


class CategoriaLogroResponse(BaseModel):
    id: str
    label: str
    icon: str


class RarezaLogroResponse(BaseModel):
    id: str
    label: str


class LogrosUsuarioResponse(BaseModel):
    puntos_logros: int
    patitas: int
    categorias: List[CategoriaLogroResponse]
    rarezas: List[RarezaLogroResponse]
    logros: List[LogroResponse]

# ==========================================
# ESQUEMAS DE LA TIENDA
# ==========================================
class ArticuloTienda(BaseModel):
    id: str
    tipo: Literal["avatar", "marco"]
    precio: int
    comprado: bool

class TiendaResponse(BaseModel):
    patitas: int
    avatar: Optional[str] = None
    marco: Optional[str] = None
    articulos: List[ArticuloTienda]

class EquiparArticulo(BaseModel):
    tipo: Literal["avatar", "marco"]
    # None goes back to the avatar of the level, or to no frame.
    articulo: Optional[str] = Field(None, max_length=40)

# ==========================================
# ESQUEMAS DE MODERACIÓN
# ==========================================
TipoReporte = Literal["animal", "avistamiento"]

class ReporteCreate(BaseModel):
    tipo: TipoReporte
    id_objeto: uuid.UUID
    motivo: Literal["foto_inapropiada", "no_es_animal", "privacidad", "maltrato", "otro"]
    detalle: str = Field("", max_length=255)

class MensajeResponse(BaseModel):
    mensaje: str

class DetalleReporte(BaseModel):
    motivo: str
    detalle: str
    fecha_creacion: datetime

class CasoModeracion(BaseModel):
    """Everything reported about one animal or one sighting."""
    tipo: TipoReporte
    id_objeto: uuid.UUID
    id_animal: uuid.UUID
    animal: str
    foto_url: Optional[str] = None
    descripcion: str
    autor: str
    autor_es_admin: bool
    total_avistamientos: int
    reportes: List[DetalleReporte]

class DecisionModeracion(BaseModel):
    accion: Literal["descartar", "eliminar", "bloquear"]

class UsuarioBloqueado(BaseModel):
    id_usuario: uuid.UUID
    username: str

    class Config:
        from_attributes = True

# ==========================================
# ESQUEMAS DE CONFIRMACIÓN
# ==========================================
class ConfirmacionCreate(BaseModel):
    """Where the player is standing: confirming means being near the sighting."""
    latitud: float = Field(..., ge=-90, le=90, allow_inf_nan=False)
    longitud: float = Field(..., ge=-180, le=180, allow_inf_nan=False)
    precision_m: float = Field(..., ge=0, allow_inf_nan=False)

class ConfirmacionResponse(BaseModel):
    id_confirmacion: uuid.UUID
    id_usuario: uuid.UUID
    id_avistamiento: uuid.UUID
    fecha_confirmacion: datetime
    
    class Config:
        from_attributes = True

class ListaConfirmacionesResponse(BaseModel):
    cantidad_total: int
    confirmado_por_mi: bool

# ==========================================
# ESQUEMAS DE AVISTAMIENTO (EVENTO)
# ==========================================
class AvistamientoResponse(BaseModel):
    """A sighting as one player may see it.

    Other players' sightings carry an approximate location and never say who made them.
    """
    id_avistamiento: uuid.UUID
    id_animal: uuid.UUID
    latitud: float
    longitud: float
    ubicacion_aproximada: bool
    descripcion: str
    foto_url: Optional[str] = None
    fecha_creacion: datetime
    cantidad_confirmaciones: int
    es_mio: bool
    confirmado_por_mi: bool

# ==========================================
# ESQUEMAS DE ANIMAL (INDIVIDUO)
# ==========================================
class AnimalUpdate(BaseModel):
    nombre: Optional[str] = Field(None, max_length=80)
    especie: EspeciePermitida
    color_principal: str = Field(..., min_length=1, max_length=50, pattern=r"\S")
    raza: Optional[str] = Field(None, max_length=40)
    foto_principal: Optional[str] = Field(None, max_length=255)

class AnimalResponse(BaseModel):
    id_animal: uuid.UUID
    nombre: Optional[str] = None
    especie: EspeciePermitida
    raza: Optional[str] = None
    color_principal: str
    foto_principal: Optional[str] = None
    total_avistamientos: int
    # Always approximate: the exact place stays on the server.
    ultima_latitud: float
    ultima_longitud: float
    fecha_ultimo_avistamiento: datetime
    cantidad_confirmaciones: int
    es_descubridor: bool

class AnimalActividad(BaseModel):
    id_animal: uuid.UUID
    nombre: Optional[str] = None
    especie: EspeciePermitida
    color_principal: str
    foto_principal: Optional[str] = None

class ActividadItem(BaseModel):
    """Something that happened to the player. It never says which other player was involved."""
    # confirmacion, avistamiento or logro
    tipo: str
    fecha: datetime
    animal: Optional[AnimalActividad] = None
    xp: int = 0
    clave: Optional[str] = None
    titulo: Optional[str] = None
    rareza: Optional[str] = None
    patitas: int = 0

class AnimalDetalleResponse(AnimalResponse):
    fecha_primer_avistamiento: datetime
    avistamientos: List[AvistamientoResponse] = []

# ==========================================
# ESQUEMAS DE CAPTURA
# ==========================================
class CapturaCreate(BaseModel):
    """A catch: a fresh photo plus where the player is standing.

    With id_animal it is a known animal; otherwise especie and color_principal
    describe a new one.
    """
    foto_url: str = Field(..., max_length=255)
    latitud: float = Field(..., ge=-90, le=90, allow_inf_nan=False)
    longitud: float = Field(..., ge=-180, le=180, allow_inf_nan=False)
    precision_m: float = Field(..., ge=0, allow_inf_nan=False)
    # IANA name such as "America/Bogota", so days follow the player's own midnight.
    zona_horaria: Optional[str] = Field(None, max_length=60)
    descripcion: Optional[str] = Field(None, max_length=255)
    id_animal: Optional[uuid.UUID] = None
    nombre: Optional[str] = Field(None, max_length=80)
    especie: Optional[EspeciePermitida] = None
    color_principal: Optional[str] = Field(None, max_length=50)
    raza: Optional[str] = Field(None, max_length=40)

class CapturaResponse(BaseModel):
    animal: AnimalResponse
    avistamiento: AvistamientoResponse
    es_animal_nuevo: bool
    raza_nueva: bool
    raza_rara: bool
    xp_ganado: int
    puntos_totales: int
    nivel_actual: int
    subio_nivel: bool
    logros_nuevos: List[LogroResponse]

class ReglasCaptura(BaseModel):
    radio_m: int
    precision_maxima_m: int
    espera_segundos: int
    horas_mismo_animal: int
    permite_archivos: bool

# ==========================================
# ESQUEMAS DE CARGA DE IMÁGENES (UPLOAD)
# ==========================================
class UploadResponse(BaseModel):
    """Respuesta del endpoint POST /upload. El frontend toma 'url' y la envía
    como foto_principal / foto_url al crear animales o avistamientos."""
    filename: str
    url: str

# ==========================================
# ESQUEMAS DE AUTENTICACIÓN
# ==========================================
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
