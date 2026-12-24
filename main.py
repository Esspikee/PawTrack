from fastapi import FastAPI, Depends, HTTPException, Query, Request, status, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import func, update
from sqlalchemy.orm import Session, object_session, selectinload
from sqlalchemy.exc import IntegrityError
from jose import JWTError, jwt
from typing import List
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from contextlib import asynccontextmanager
import hmac
import math
import re

# Importaciones locales
from achievements import (
    ACHIEVEMENT_CATEGORIES,
    ACHIEVEMENT_RARITIES,
    RARE_BREED_IDS,
    evaluate_user_achievements,
    ACHIEVEMENT_DEFINITIONS,
    is_valid_breed,
    lock_users,
)
from catch_rules import approximate_location, as_utc, distance_m, is_near, local_date, minimum_travel_time
from levels import LEVELS, level_for
from migrate import upgrade_database
from photos import InvalidPhoto, clean_photo
from shop import SHOP_ITEMS, SHOP_ITEMS_BY_ID
from database import engine, SessionLocal
import models, schemas, security, config, logging_config

logger = logging_config.get_logger(__name__)

# ==========================================
# BOOTSTRAP: datos semilla de niveles (gamificación)
# ==========================================
# Fuente de verdad de la curva de niveles. Sin esto, una base de datos NUEVA
# deja la tabla 'niveles' vacía y el PRIMER registro de usuario falla por la
# llave foránea nivel_actual -> niveles.nivel. Por eso se siembra al arrancar.
NIVELES_SEED = LEVELS

def seed_niveles() -> None:
    """Keeps the levels table equal to levels.py and moves players when the curve changes."""
    db = SessionLocal()
    try:
        existentes = {n.nivel: n for n in db.query(models.Nivel).all()}
        cambios = False
        for nivel, titulo, puntos in NIVELES_SEED:
            fila = existentes.get(nivel)
            if not fila:
                db.add(models.Nivel(nivel=nivel, titulo=titulo, puntos_requeridos=puntos))
                cambios = True
            elif (fila.titulo, fila.puntos_requeridos) != (titulo, puntos):
                fila.titulo, fila.puntos_requeridos = titulo, puntos
                cambios = True
        if cambios:
            db.flush()
            for usuario in db.query(models.Usuario):
                usuario.nivel_actual = level_for(usuario.puntos_totales or 0)
            db.commit()
            logger.info("Levels updated | count=%d", len(NIVELES_SEED))
    except Exception:
        db.rollback()
        logger.exception("Failed to seed niveles", exc_info=True)
        raise
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup ---
    # Creates or updates the tables without losing data (see migrate.py).
    upgrade_database(engine)
    seed_niveles()
    logger.info(
        "PawTrack backend started successfully | environment=%s | db_configured=%s | version=%s",
        config.ENVIRONMENT,
        bool(config.DATABASE_URL),
        config.APP_VERSION,
    )
    yield
    # --- shutdown --- (nada que limpiar por ahora)


# Inicializamos la aplicación con el ciclo de vida (lifespan) moderno.
app = FastAPI(
    title="PawTrack API",
    description="API para el rastreo comunitario de mascotas",
    lifespan=lifespan,
)

# Rate limiting (slowapi). Se puede desactivar con RATE_LIMIT_ENABLED=false
# (útil en desarrollo local y en pruebas automatizadas).
limiter = Limiter(key_func=get_remote_address, enabled=config.RATE_LIMIT_ENABLED)
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
# The app's code travels in about a third of its size, which matters on a phone.
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_exception_handler(RateLimitExceeded, lambda request, exc: JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"}))

# 3. CORS para que el frontend web pueda conectarse al API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ALLOWED_ORIGINS,
    allow_origin_regex=config.CORS_ALLOW_ORIGIN_REGEX,
    # La autenticacion es por header Authorization (Bearer JWT), no por cookies.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Configuramos el sistema de seguridad
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# ==========================================
# CONFIGURACIÓN DE CARGA DE IMÁGENES (LOCAL, MVP)
# ==========================================
# Directorio anclado a la ubicación de este archivo (NO al CWD), salvo que
# despliegue configure UPLOADS_DIR para apuntar a un disco persistente.
UPLOADS_DIR = (
    Path(config.UPLOADS_DIR).expanduser()
    if config.UPLOADS_DIR
    else Path(__file__).resolve().parent / "uploads"
)
# Se crea automáticamente al iniciar la app (y antes de montar StaticFiles).
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Límite de tamaño: 10 MB. No confiamos en Content-Length; leemos bytes reales.
# El cliente comprime las fotos antes de subirlas, así que este límite actúa
# como red de seguridad frente a archivos sin comprimir o manipulados.
MAX_FILE_SIZE = 10 * 1024 * 1024
# 5. Servir archivos estáticos: las imágenes subidas quedan disponibles en /uploads/<archivo>
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

# Build de producción del frontend (Vite). Cuando existe, el backend sirve la
# app web en el MISMO origen que la API (ver catch-all al final del archivo).
# Esto elimina la necesidad de CORS y de un host de frontend separado: un solo
# proceso y un solo túnel HTTPS exponen app + API.
FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"

# ==========================================
# MANEJO DE ERRORES GLOBALES
# ==========================================
@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    logger.exception(
        "IntegrityError intercepted while processing request %s",
        request.url.path,
        exc_info=True,
    )
    return JSONResponse(
        status_code=400,
        content={
            "detail": "Error de integridad de datos. Verifica que el payload enviado cumpla con las reglas de la BD."
        },
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.exception(
        "Unhandled exception during request %s",
        request.url.path,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Please contact support if the problem persists."},
    )

# ==========================================
# DEPENDENCIAS
# ==========================================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def commit_db(db: Session):
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Database transaction failed, rollback executed", exc_info=True)
        raise


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db), request: Request = None):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudieron validar las credenciales o el token ha expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, security.SECRET_KEY, algorithms=[security.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            logger.warning("JWT token decoded without subject", extra={"client_ip": request.client.host if request and request.client else "unknown"})
            raise credentials_exception
        token_data = schemas.TokenData(email=email)
        token_version = payload.get("ver", 0)
    except JWTError as exc:
        logger.warning(
            "JWT validation failed while authenticating request %s | client_ip=%s",
            request.url.path if request else "unknown",
            request.client.host if request and request.client else "unknown",
        )
        raise credentials_exception from exc
        
    usuario = db.query(models.Usuario).filter(models.Usuario.email == token_data.email).first()
    if usuario is None:
        logger.warning(
            "JWT validated email not found in DB | email=%s | client_ip=%s",
            token_data.email,
            request.client.host if request and request.client else "unknown",
        )
        raise credentials_exception
    if token_version != (usuario.version_token or 0):
        # The password was reset, or the account blocked, after this session started.
        raise credentials_exception
    if payload.get("uid", str(usuario.id_usuario)) != str(usuario.id_usuario):
        # That account was deleted and someone registered again with its email.
        raise credentials_exception
    if usuario.is_admin and not config.ALLOW_ADMINS:
        raise credentials_exception

    return usuario

# ==========================================
# FUNCIONES AUXILIARES (LÓGICA DE NEGOCIO)
# ==========================================
def actualizar_nivel_usuario(usuario: models.Usuario):
    usuario.nivel_actual = level_for(usuario.puntos_totales or 0)


def crear_sesion(usuario: models.Usuario) -> dict:
    token = security.crear_token_acceso(data={
        "sub": usuario.email, "uid": str(usuario.id_usuario), "ver": usuario.version_token or 0,
    })
    return {"access_token": token, "token_type": "bearer"}


def buscar_usuario_por_email(db: Session, email: str):
    """Capital letters do not matter. Exact matches win for old accounts that differ only by case."""
    exacto = db.query(models.Usuario).filter(models.Usuario.email == email).first()
    return exacto or db.query(models.Usuario).filter(func.lower(models.Usuario.email) == email.strip().lower()).first()


def ver_avistamiento(avistamiento: models.Avistamiento, usuario: models.Usuario) -> dict:
    """A sighting as this player may see it: exact only when it is their own."""
    es_mio = avistamiento.id_usuario == usuario.id_usuario
    latitud, longitud = avistamiento.latitud, avistamiento.longitud
    if not es_mio:
        latitud, longitud = approximate_location(latitud, longitud)
    return {
        "id_avistamiento": avistamiento.id_avistamiento,
        "id_animal": avistamiento.id_animal,
        "latitud": latitud,
        "longitud": longitud,
        "ubicacion_aproximada": not es_mio,
        "radio_zona_m": 0 if es_mio else config.ZONE_DIAMETER_M / 2,
        "descripcion": avistamiento.descripcion,
        "foto_url": avistamiento.foto_url,
        "fecha_creacion": avistamiento.fecha_creacion,
        "cantidad_confirmaciones": avistamiento.cantidad_confirmaciones,
        "es_mio": es_mio,
        "confirmado_por_mi": any(c.id_usuario == usuario.id_usuario for c in avistamiento.confirmaciones),
    }


def ver_animal(animal: models.Animal, usuario: models.Usuario, detalle: bool = False, confirmaciones: int | None = None, exacta: bool | None = None) -> dict:
    """An animal as this player may see it: a zone, or the exact place when they were the last to see it."""
    latitud, longitud = animal.ultima_latitud, animal.ultima_longitud
    if exacta is None:
        exacta = animal.id_animal in vistos_al_final(object_session(animal), [animal.id_animal], usuario)
    if not exacta:
        latitud, longitud = approximate_location(latitud, longitud)
    datos = {
        "id_animal": animal.id_animal,
        "nombre": animal.nombre,
        "especie": animal.especie,
        "raza": animal.raza,
        "color_principal": animal.color_principal,
        "foto_principal": animal.foto_principal,
        "total_avistamientos": animal.total_avistamientos,
        "ultima_latitud": latitud,
        "ultima_longitud": longitud,
        "ubicacion_aproximada": not exacta,
        "radio_zona_m": 0 if exacta else config.ZONE_DIAMETER_M / 2,
        "fecha_ultimo_avistamiento": animal.fecha_ultimo_avistamiento,
        "cantidad_confirmaciones": animal.cantidad_confirmaciones if confirmaciones is None else confirmaciones,
        "es_descubridor": animal.id_descubridor == usuario.id_usuario,
    }
    if detalle:
        datos["fecha_primer_avistamiento"] = animal.fecha_primer_avistamiento
        datos["avistamientos"] = [ver_avistamiento(item, usuario) for item in animal.avistamientos]
    return datos


def vistos_al_final(db: Session, ids: List[UUID], usuario: models.Usuario) -> set[UUID]:
    """Which of these animals were last seen by this player, so their last place is the player's own."""
    filas = db.query(models.Animal.id_animal).join(models.Avistamiento, models.Avistamiento.id_animal == models.Animal.id_animal).filter(
        models.Animal.id_animal.in_(ids),
        models.Avistamiento.id_usuario == usuario.id_usuario,
        models.Avistamiento.fecha_creacion == models.Animal.fecha_ultimo_avistamiento,
        models.Avistamiento.latitud == models.Animal.ultima_latitud,
        models.Avistamiento.longitud == models.Animal.ultima_longitud,
    )
    return {fila[0] for fila in filas}


def ver_animales(animales: List[models.Animal], db: Session, usuario: models.Usuario) -> List[dict]:
    """A list of animals, counting their confirmations in one question to the database."""
    ids = [animal.id_animal for animal in animales]
    confirmaciones = dict(
        db.query(models.Avistamiento.id_animal, func.count(models.Confirmacion.id_confirmacion))
        .join(models.Confirmacion, models.Confirmacion.id_avistamiento == models.Avistamiento.id_avistamiento)
        .filter(models.Avistamiento.id_animal.in_(ids))
        .group_by(models.Avistamiento.id_animal)
        .all()
    )
    propios = vistos_al_final(db, ids, usuario)
    return [
        ver_animal(animal, usuario, confirmaciones=confirmaciones.get(animal.id_animal, 0), exacta=animal.id_animal in propios)
        for animal in animales
    ]


def animales_cercanos(db: Session, latitud: float, longitud: float, limite: int) -> List[UUID]:
    """Ids of the closest animals. Looks around the player first and further out only if few are found.

    Distances use the approximate places, so asking from many spots never reveals a real one.
    """
    cerca = []
    for grados in (0.25, 2.5, None):  # About 28 km, 280 km and everywhere.
        consulta = db.query(models.Animal.id_animal, models.Animal.ultima_latitud, models.Animal.ultima_longitud)
        if grados:
            ancho = grados / max(0.01, math.cos(math.radians(latitud)))
            consulta = consulta.filter(models.Animal.ultima_latitud.between(latitud - grados, latitud + grados))
            if abs(longitud) + ancho < 180:
                consulta = consulta.filter(models.Animal.ultima_longitud.between(longitud - ancho, longitud + ancho))
        cerca = consulta.all()
        if len(cerca) >= min(limite, 20):
            break
    cerca.sort(key=lambda fila: (distance_m(latitud, longitud, *approximate_location(*fila[1:])), str(fila[0])))
    return [fila[0] for fila in cerca[:limite]]


def bloquear_animal(db: Session, id_animal: UUID) -> models.Animal | None:
    """Changes to one animal's sightings and confirmations wait for each other.

    Always lock the animal before any player (see lock_users) to avoid deadlocks.
    """
    db.flush()
    db.execute(
        update(models.Animal)
        .where(models.Animal.id_animal == id_animal)
        .values(total_avistamientos=models.Animal.total_avistamientos)
        .execution_options(synchronize_session=False)
    )
    return db.query(models.Animal).populate_existing().filter(models.Animal.id_animal == id_animal).first()


def cambiar_xp(usuario: models.Usuario, cantidad: int) -> None:
    """Only for players returned by lock_users."""
    usuario.puntos_totales = max(0, usuario.puntos_totales + cantidad)
    actualizar_nivel_usuario(usuario)


def quitar_confirmacion(id_usuario: UUID, id_avistamiento: UUID, db: Session) -> bool:
    """Removes a confirmation and the XP it gave to both players, without committing."""
    avistamiento = db.query(models.Avistamiento).filter(models.Avistamiento.id_avistamiento == id_avistamiento).first()
    if not avistamiento or not bloquear_animal(db, avistamiento.id_animal):
        return False
    confirmacion = db.query(models.Confirmacion).filter(
        models.Confirmacion.id_usuario == id_usuario, models.Confirmacion.id_avistamiento == id_avistamiento
    ).first()
    if not confirmacion:
        return False
    usuarios = lock_users(db, [id_usuario, avistamiento.id_usuario])
    cambiar_xp(usuarios[id_usuario], -XP_POR_CONFIRMAR)
    cambiar_xp(usuarios[avistamiento.id_usuario], -confirmacion.xp_autor)
    db.delete(confirmacion)
    db.flush()
    return True


def quitar_avistamiento(avistamiento: models.Avistamiento, db: Session, revisar_autor: bool = True) -> set[str] | None:
    """Removes a sighting and everything that came from it, without committing.

    Takes back its XP, the confirmers' XP and the achievements the author no longer
    meets, and corrects the animal, or removes it when nobody else has seen it.
    Returns the photo urls to pass to borrar_fotos after the commit, or None if
    another request removed the sighting first.
    """
    id_avistamiento, id_animal = avistamiento.id_avistamiento, avistamiento.id_animal
    animal = bloquear_animal(db, id_animal)
    avistamiento = db.query(models.Avistamiento).populate_existing().filter(models.Avistamiento.id_avistamiento == id_avistamiento).first()
    if not animal or not avistamiento:
        return None

    confirmaciones = db.query(models.Confirmacion).filter(models.Confirmacion.id_avistamiento == id_avistamiento).all()
    usuarios = lock_users(db, [avistamiento.id_usuario, *(item.id_usuario for item in confirmaciones)])
    for confirmacion in confirmaciones:
        cambiar_xp(usuarios[confirmacion.id_usuario], -XP_POR_CONFIRMAR)
    autor = usuarios[avistamiento.id_usuario]
    cambiar_xp(autor, -XP_POR_CAPTURA - sum(item.xp_autor for item in confirmaciones))

    fotos = {avistamiento.foto_url}
    db.delete(avistamiento)
    db.flush()

    restantes = db.query(models.Avistamiento).filter(
        models.Avistamiento.id_animal == id_animal
    ).order_by(models.Avistamiento.fecha_creacion.desc()).all()
    if restantes:
        ultimo = restantes[0]
        animal.total_avistamientos = len(restantes)
        animal.fecha_ultimo_avistamiento = ultimo.fecha_creacion
        animal.ultima_latitud = ultimo.latitud
        animal.ultima_longitud = ultimo.longitud
        animal.fecha_primer_avistamiento = restantes[-1].fecha_creacion
        if animal.foto_principal in fotos:
            animal.foto_principal = next((item.foto_url for item in restantes if item.foto_url), None)
    else:
        fotos.add(animal.foto_principal)
        db.expire(animal, ["avistamientos"])
        db.delete(animal)
    db.flush()
    if revisar_autor:
        evaluate_user_achievements(autor, db, revoke=True)
    return {foto for foto in fotos if foto}


def borrar_fotos(urls: set[str], db: Session) -> None:
    """Deletes photo files nothing points to any more. Call it after the commit."""
    for url in urls:
        nombre = re.fullmatch(r"/uploads/([\w-]+\.\w+)", url)
        en_uso = db.query(models.Avistamiento).filter(models.Avistamiento.foto_url == url).first() or db.query(
            models.Animal
        ).filter(models.Animal.foto_principal == url).first()
        if not nombre or en_uso:
            continue
        try:
            (UPLOADS_DIR / nombre[1]).unlink(missing_ok=True)
        except OSError:
            # The record is already gone; a file left behind must not turn this into an error.
            logger.exception("Could not delete photo file %s", nombre[1])


def cerrar_reportes(db: Session, tipo: str, id_objeto: UUID, estado: str) -> int:
    return db.query(models.Reporte).filter(
        models.Reporte.tipo == tipo, models.Reporte.id_objeto == id_objeto, models.Reporte.estado == "pendiente"
    ).update({"estado": estado, "fecha_revision": datetime.now(timezone.utc)}, synchronize_session=False)


# ==========================================
# ENDPOINT DE INICIO
# ==========================================
@app.get("/")
def inicio():
    # Si hay build del frontend, la raíz sirve la app web; si no, responde el
    # "heartbeat" JSON histórico (útil para backend-only / pruebas).
    if FRONTEND_DIST.is_dir():
        return FileResponse(FRONTEND_DIST / "index.html")
    return {"mensaje": "¡El servidor de PawTrack está vivo! 🐾"}

# ==========================================
# ENDPOINTS DE USUARIOS Y LOGIN
# ==========================================
@app.get("/health")
def health():
    return {
        "status": "ok",
        "environment": config.ENVIRONMENT,
        "version": config.APP_VERSION,
    }


@app.get("/usuarios/me", response_model=schemas.UsuarioResponse, description="Obtiene el perfil completo del usuario autenticado.")
def obtener_perfil_usuario(current_user: models.Usuario = Depends(get_current_user)):
    """
    Devuelve la información del usuario actual basándose únicamente en su Token JWT.
    Incluye estadísticas calculadas automáticamente por los modelos de SQLAlchemy.
    """
    return current_user


@app.get("/usuarios/me/logros", response_model=schemas.LogrosUsuarioResponse)
def obtener_logros_usuario(
    current_user: models.Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logros = evaluate_user_achievements(current_user, db)
    commit_db(db)
    db.refresh(current_user)
    return {
        "puntos_logros": current_user.puntos_logros or 0,
        "patitas": current_user.patitas,
        "categorias": ACHIEVEMENT_CATEGORIES,
        "rarezas": [
            {"id": rarity_id, "label": rarity["label"]}
            for rarity_id, rarity in ACHIEVEMENT_RARITIES.items()
        ],
        "logros": logros,
    }

@app.post("/usuarios/", response_model=schemas.UsuarioRegistrado)
@limiter.limit("3/minute")
def crear_usuario(usuario: schemas.UsuarioCreate, db: Session = Depends(get_db), request: Request = None):
    """Crear nuevo usuario. Retorna datos completos incluyendo email al usuario que se registró."""
    # Pre-chequeo de duplicados para devolver un mensaje claro al frontend.
    # (La UniqueConstraint de la BD sigue siendo la garantía final ante una carrera.)
    if buscar_usuario_por_email(db, usuario.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El correo ya está registrado.")
    if db.query(models.Usuario).filter(func.lower(models.Usuario.username) == usuario.username.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El nombre de usuario ya está en uso.")

    codigo = security.crear_codigo_recuperacion()
    hashed_pwd = security.obtener_password_hasheado(usuario.password)
    nuevo_usuario = models.Usuario(
        username=usuario.username, 
        email=usuario.email.lower(),
        password=hashed_pwd,
        codigo_recuperacion=security.hash_codigo_recuperacion(codigo),
    )
    db.add(nuevo_usuario)
    commit_db(db)
    db.refresh(nuevo_usuario)

    logger.info(
        "User registered | username=%s | user_id=%s",
        usuario.username,
        nuevo_usuario.id_usuario,
    )
    return {
        **schemas.UsuarioResponse.model_validate(nuevo_usuario).model_dump(),
        "codigo_recuperacion": codigo,
    }

@app.post("/usuarios/me/codigo-recuperacion", response_model=schemas.CodigoRecuperacionResponse)
@limiter.limit("5/minute")
def renovar_codigo_recuperacion(
    datos: schemas.PasswordActual,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """Replaces the recovery code. The old one stops working."""
    if not security.verificar_password(datos.password, current_user.password):
        # 403, not 401: the session is fine, only the typed password is wrong.
        raise HTTPException(status_code=403, detail="La contraseña no es correcta.")
    codigo = security.crear_codigo_recuperacion()
    current_user.codigo_recuperacion = security.hash_codigo_recuperacion(codigo)
    commit_db(db)
    return {"codigo_recuperacion": codigo}

@app.post("/cuenta/recuperar", response_model=schemas.CodigoRecuperacionResponse)
@limiter.limit("5/minute")
def recuperar_cuenta(datos: schemas.RecuperarCuenta, request: Request, db: Session = Depends(get_db)):
    """Sets a new password with the recovery code, then issues the next code."""
    usuario = buscar_usuario_por_email(db, datos.email)
    esperado = (usuario.codigo_recuperacion if usuario else None) or ""
    if not hmac.compare_digest(esperado, security.hash_codigo_recuperacion(datos.codigo)):
        # Same answer for an unknown email, so this cannot be used to look up accounts.
        raise HTTPException(status_code=400, detail="El correo o el código de recuperación no es correcto.")
    codigo = security.crear_codigo_recuperacion()
    # The WHERE clause makes each code work once, even with simultaneous requests.
    cambio = db.execute(
        update(models.Usuario)
        .where(models.Usuario.id_usuario == usuario.id_usuario, models.Usuario.codigo_recuperacion == esperado)
        .values(
            password=security.obtener_password_hasheado(datos.password_nueva),
            codigo_recuperacion=security.hash_codigo_recuperacion(codigo),
            version_token=models.Usuario.version_token + 1,
        )
        .execution_options(synchronize_session=False)
    )
    if cambio.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="El correo o el código de recuperación no es correcto.")
    commit_db(db)
    logger.info("Password reset with recovery code | user_id=%s", usuario.id_usuario)
    return {"codigo_recuperacion": codigo}

@app.delete("/usuarios/me", response_model=schemas.MensajeResponse)
@limiter.limit("5/minute")
def eliminar_cuenta(
    datos: schemas.PasswordActual,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """Deletes the account with its sightings and photos.

    Animals that other players also saw stay on the map, without this player's data.
    """
    if not security.verificar_password(datos.password, current_user.password):
        raise HTTPException(status_code=403, detail="La contraseña no es correcta.")
    yo = current_user.id_usuario

    # 1. Confirmations given to other players, then this player's sightings.
    for (id_avistamiento,) in db.query(models.Confirmacion.id_avistamiento).filter(models.Confirmacion.id_usuario == yo).all():
        quitar_confirmacion(yo, id_avistamiento, db)
    fotos = {url for (url,) in db.query(models.Foto.url).filter(models.Foto.id_usuario == yo)}
    for avistamiento in db.query(models.Avistamiento).filter(models.Avistamiento.id_usuario == yo).all():
        id_avistamiento, id_animal = avistamiento.id_avistamiento, avistamiento.id_animal
        fotos |= quitar_avistamiento(avistamiento, db, revisar_autor=False) or set()
        cerrar_reportes(db, "avistamiento", id_avistamiento, "eliminado")
        if not db.query(models.Animal).filter(models.Animal.id_animal == id_animal).first():
            cerrar_reportes(db, "animal", id_animal, "eliminado")

    # 2. Animals still seen by others go to whoever saw them first.
    for animal in db.query(models.Animal).filter(
        (models.Animal.id_descubridor == yo) | models.Animal.foto_principal.in_(fotos)
    ).all():
        restantes = db.query(models.Avistamiento).filter(
            models.Avistamiento.id_animal == animal.id_animal
        ).order_by(models.Avistamiento.fecha_creacion.asc()).all()
        if not restantes:
            db.delete(animal)
            continue
        if animal.id_descubridor == yo:
            animal.id_descubridor = restantes[0].id_usuario
        if animal.foto_principal in fotos:
            animal.foto_principal = next((item.foto_url for item in reversed(restantes) if item.foto_url), None)
    db.flush()

    # 3. Everything else that belongs to the account. Reports stay, without a name.
    db.query(models.Reporte).filter(models.Reporte.id_usuario == yo).update({"id_usuario": None}, synchronize_session=False)
    for modelo in (models.Foto, models.Compra, models.LogroUsuario):
        db.query(modelo).filter(modelo.id_usuario == yo).delete(synchronize_session=False)
    db.query(models.Usuario).filter(models.Usuario.id_usuario == yo).delete(synchronize_session=False)
    commit_db(db)
    borrar_fotos(fotos, db)
    logger.info("Account deleted | user_id=%s", yo)
    return {"mensaje": "Tu cuenta se eliminó."}

@app.post("/login", response_model=schemas.Token)
@limiter.limit("5/minute")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db), request: Request = None):
    usuario_db = buscar_usuario_por_email(db, form_data.username)
    client_ip = request.client.host if request and request.client else "unknown"
    if not usuario_db or not security.verificar_password(form_data.password, usuario_db.password):
        logger.warning(
            "Login failed | attempted_email=%s | client_ip=%s",
            form_data.username,
            client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if usuario_db.bloqueado:
        raise HTTPException(status_code=403, detail="Esta cuenta está bloqueada por incumplir las normas.")
    if usuario_db.is_admin and not config.ALLOW_ADMINS:
        # The same answer as a wrong password, so it does not reveal a correct one.
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos", headers={"WWW-Authenticate": "Bearer"})
    logger.info(
        "Login successful | user_id=%s | email=%s",
        usuario_db.id_usuario,
        usuario_db.email,
    )
    return crear_sesion(usuario_db)


@app.post("/sesion/renovar", response_model=schemas.Token)
def renovar_sesion(current_user: models.Usuario = Depends(get_current_user)):
    """A new token for a session that is still valid, so active players never have to log in again."""
    return crear_sesion(current_user)

# ==========================================
# ENDPOINT DE CARGA DE IMÁGENES (LOCAL, MVP)
# ==========================================
@app.post("/upload", response_model=schemas.UploadResponse)
@limiter.limit("20/minute")
def subir_imagen(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """
    Receives one photo, cleans it (see photos.py) and stores it under a random name.
    The returned url can be used once, by this player, in POST /capturas.
    """
    contenido = file.file.read(MAX_FILE_SIZE + 1)
    if len(contenido) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="La foto debe pesar 10 MB o menos.")
    try:
        limpia, huella = clean_photo(contenido)
    except InvalidPhoto as exc:
        logger.warning("Image upload rejected | user_id=%s | reason=%s", current_user.id_usuario, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    nombre = f"{uuid4().hex}.jpg"
    destino = UPLOADS_DIR / nombre
    try:
        destino.write_bytes(limpia)
        db.add(models.Foto(id_usuario=current_user.id_usuario, url=f"/uploads/{nombre}", huella=huella))
        commit_db(db)
    except Exception:
        destino.unlink(missing_ok=True)
        raise

    logger.info("Image uploaded | user_id=%s | stored_filename=%s | bytes=%s", current_user.id_usuario, nombre, len(limpia))
    return {"filename": nombre, "url": f"/uploads/{nombre}"}

# ==========================================
# ENDPOINTS DE ANIMALES (INDIVIDUO Y CICLO DE VIDA)
# ==========================================
@app.get("/animales/", response_model=List[schemas.AnimalResponse])
def obtener_animales(
    latitud: float | None = Query(None, ge=-90, le=90),
    longitud: float | None = Query(None, ge=-180, le=180),
    limite: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """The animals closest to a place, or the ones seen last when no place is given."""
    if latitud is None or longitud is None:
        recientes = db.query(models.Animal).order_by(models.Animal.fecha_ultimo_avistamiento.desc(), models.Animal.id_animal).limit(limite)
        return ver_animales(recientes.all(), db, current_user)
    ids = animales_cercanos(db, latitud, longitud, limite)
    por_id = {animal.id_animal: animal for animal in db.query(models.Animal).filter(models.Animal.id_animal.in_(ids))}
    return ver_animales([por_id[item] for item in ids if item in por_id], db, current_user)


@app.get("/usuarios/me/animales", response_model=List[schemas.AnimalResponse])
def obtener_mis_animales(db: Session = Depends(get_db), current_user: models.Usuario = Depends(get_current_user)):
    """Every animal this player has caught, wherever it lives."""
    vistos = db.query(models.Avistamiento.id_animal).filter(models.Avistamiento.id_usuario == current_user.id_usuario)
    animales = db.query(models.Animal).filter(models.Animal.id_animal.in_(vistos)).order_by(models.Animal.fecha_ultimo_avistamiento.desc())
    return ver_animales(animales.all(), db, current_user)

@app.get("/animales/{id_animal}", response_model=schemas.AnimalDetalleResponse)
def obtener_animal_detalle(
    id_animal: UUID,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    animal_db = db.query(models.Animal).filter(models.Animal.id_animal == id_animal).first()
    if not animal_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El animal no existe.")
    return ver_animal(animal_db, current_user, detalle=True)

@app.put("/animales/{id_animal}", response_model=schemas.AnimalResponse)
def actualizar_animal(
    id_animal: UUID,
    animal_actualizado: schemas.AnimalUpdate, 
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    animal_db = bloquear_animal(db, id_animal)
    if not animal_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El animal no existe.")
    if str(animal_db.id_descubridor) != str(current_user.id_usuario):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para modificar el perfil de este animal.")

    if animal_actualizado.raza and not is_valid_breed(animal_actualizado.raza, animal_actualizado.especie):
        raise HTTPException(status_code=422, detail="Esa raza no corresponde a este animal.")
    foto = animal_actualizado.foto_principal
    if foto and foto != animal_db.foto_principal and not db.query(models.Foto).filter(
        models.Foto.url == foto, models.Foto.id_usuario == current_user.id_usuario
    ).first():
        raise HTTPException(status_code=422, detail="Usa una foto que hayas tomado en PawTrack.")

    animal_db.nombre = (animal_actualizado.nombre or "").strip() or None
    animal_db.especie = animal_actualizado.especie
    animal_db.color_principal = animal_actualizado.color_principal.strip()
    animal_db.raza = animal_actualizado.raza or None
    if "foto_principal" in animal_actualizado.model_fields_set:
        animal_db.foto_principal = animal_actualizado.foto_principal
    db.flush()
    autores = {item.usuario for item in animal_db.avistamientos}
    for autor in sorted(autores, key=lambda item: str(item.id_usuario)):
        evaluate_user_achievements(autor, db, revoke=True)

    commit_db(db)
    db.refresh(animal_db)
    return ver_animal(animal_db, current_user)

# ==========================================
# ENDPOINTS DE SEGUIMIENTO (FASE 4.5)
# ==========================================
XP_POR_CAPTURA = 5
XP_POR_CONFIRMAR = 1
MAX_ACTIVIDAD = 50

@app.get("/capturas/reglas", response_model=schemas.ReglasCaptura)
def obtener_reglas_captura(current_user: models.Usuario = Depends(get_current_user)):
    return {
        "radio_m": config.CATCH_RADIUS_M,
        "precision_maxima_m": config.CATCH_MAX_ACCURACY_M,
        "espera_segundos": config.CATCH_COOLDOWN_SECONDS,
        "horas_mismo_animal": config.SAME_ANIMAL_HOURS,
        "permite_archivos": config.ALLOW_PHOTO_FILES,
    }


def comprobar_ritmo(usuario: models.Usuario, latitud: float, longitud: float, ahora: datetime) -> None:
    """Waiting time between catches, and a travel speed a person could manage."""
    if usuario.ultima_captura_en and ahora - as_utc(usuario.ultima_captura_en) < timedelta(seconds=config.CATCH_COOLDOWN_SECONDS):
        raise HTTPException(status_code=429, detail="Espera unos segundos antes de otra captura.")
    comprobar_viaje(usuario, latitud, longitud, ahora)


def comprobar_viaje(usuario: models.Usuario, latitud: float, longitud: float, ahora: datetime) -> None:
    for momento, *lugar in (
        (usuario.ultima_captura_en, usuario.ultima_captura_latitud, usuario.ultima_captura_longitud),
        (usuario.ultima_confirmacion_en, usuario.ultima_confirmacion_latitud, usuario.ultima_confirmacion_longitud),
    ):
        if momento and ahora - as_utc(momento) < minimum_travel_time(distance_m(*lugar, latitud, longitud)):
            raise HTTPException(status_code=409, detail="Estás demasiado lejos de tu último registro para haber llegado tan rápido.")


def comprobar_precision(precision_m: float) -> None:
    if precision_m > config.CATCH_MAX_ACCURACY_M:
        raise HTTPException(status_code=422, detail="Tu ubicación no es lo bastante precisa. Sal a un lugar abierto e intenta otra vez.")


@app.post("/capturas", response_model=schemas.CapturaResponse)
@limiter.limit("10/minute")
def capturar(
    datos: schemas.CapturaCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """The only way to add an animal or a sighting: a fresh photo taken near the animal."""
    ahora = datetime.now(timezone.utc)
    comprobar_precision(datos.precision_m)

    # 1. Who is it?
    animal = None
    if datos.id_animal:
        animal = bloquear_animal(db, datos.id_animal)
        if not animal:
            raise HTTPException(status_code=404, detail="El animal no existe.")
        if not is_near((animal.ultima_latitud, animal.ultima_longitud), datos.latitud, datos.longitud, datos.precision_m):
            # No distance in the answer: it would help locate the animal.
            raise HTTPException(status_code=409, detail="Este animal no se ha visto cerca de aquí. Acércate o regístralo como nuevo.")
        reciente = db.query(models.Avistamiento).filter(
            models.Avistamiento.id_animal == animal.id_animal,
            models.Avistamiento.id_usuario == current_user.id_usuario,
            models.Avistamiento.fecha_creacion > ahora - timedelta(hours=config.SAME_ANIMAL_HOURS),
        ).first()
        if reciente:
            raise HTTPException(status_code=409, detail="Ya capturaste a este animal hace poco. Vuelve más tarde.")
    else:
        if not datos.especie or not (datos.color_principal or "").strip():
            raise HTTPException(status_code=422, detail="Elige la especie y el color del animal.")
        if datos.raza and not is_valid_breed(datos.raza, datos.especie):
            raise HTTPException(status_code=422, detail="Esa raza no corresponde a este animal.")

    # 2. Could the player really be here now?
    comprobar_ritmo(current_user, datos.latitud, datos.longitud, ahora)

    # 3. Is the photo theirs, fresh and never used?
    foto = db.query(models.Foto).filter(
        models.Foto.url == datos.foto_url, models.Foto.id_usuario == current_user.id_usuario
    ).first()
    if not foto:
        raise HTTPException(status_code=422, detail="Toma una foto del animal para capturarlo.")
    if ahora - as_utc(foto.fecha_creacion) > timedelta(minutes=config.PHOTO_MAX_AGE_MINUTES):
        raise HTTPException(status_code=409, detail="La foto ya no es reciente. Toma otra.")
    if foto.usada or db.query(models.Foto).filter(models.Foto.huella == foto.huella, models.Foto.usada.is_(True)).first():
        raise HTTPException(status_code=409, detail="Esa foto ya se usó en otra captura. Toma otra.")

    # 4. Claim the turn and the photo. If another request got here first, the
    #    values no longer match and nothing is saved, so parallel requests cannot cheat.
    anterior = current_user.ultima_captura_en
    turno = db.execute(
        update(models.Usuario)
        .where(
            models.Usuario.id_usuario == current_user.id_usuario,
            models.Usuario.ultima_captura_en.is_(None) if anterior is None else models.Usuario.ultima_captura_en == anterior,
        )
        .values(
            ultima_captura_en=ahora,
            ultima_captura_latitud=datos.latitud,
            ultima_captura_longitud=datos.longitud,
            puntos_totales=models.Usuario.puntos_totales + XP_POR_CAPTURA,
        )
        .execution_options(synchronize_session=False)
    )
    foto_libre = turno.rowcount == 1 and db.execute(
        update(models.Foto)
        .where(models.Foto.id_foto == foto.id_foto, models.Foto.usada.is_(False))
        .values(usada=True)
        .execution_options(synchronize_session=False)
    ).rowcount == 1
    if not foto_libre:
        db.rollback()
        raise HTTPException(status_code=429, detail="Espera unos segundos antes de otra captura.")

    # 5. Save it.
    es_nuevo = animal is None
    if es_nuevo:
        animal = models.Animal(
            id_descubridor=current_user.id_usuario,
            nombre=(datos.nombre or "").strip() or None,
            especie=datos.especie,
            color_principal=datos.color_principal.strip(),
            raza=datos.raza or None,
            foto_principal=foto.url,
            fecha_primer_avistamiento=ahora,
            total_avistamientos=0,
            fecha_ultimo_avistamiento=ahora,
            ultima_latitud=datos.latitud,
            ultima_longitud=datos.longitud,
        )
        db.add(animal)
        db.flush()
    raza_nueva = bool(animal.raza) and not db.query(models.Avistamiento).join(models.Animal).filter(
        models.Avistamiento.id_usuario == current_user.id_usuario, models.Animal.raza == animal.raza
    ).first()
    avistamiento = models.Avistamiento(
        id_animal=animal.id_animal,
        id_usuario=current_user.id_usuario,
        latitud=datos.latitud,
        longitud=datos.longitud,
        descripcion=(datos.descripcion or "").strip(),
        foto_url=foto.url,
        fecha_creacion=ahora,
        fecha_local=local_date(ahora, datos.zona_horaria),
    )
    db.add(avistamiento)
    animal.fecha_ultimo_avistamiento = ahora
    animal.ultima_latitud = datos.latitud
    animal.ultima_longitud = datos.longitud
    animal.total_avistamientos = models.Animal.total_avistamientos + 1
    db.flush()

    # 6. Rewards.
    db.refresh(current_user)
    nivel_anterior = current_user.nivel_actual
    actualizar_nivel_usuario(current_user)
    previos = {clave for (clave,) in db.query(models.LogroUsuario.clave_logro).filter(
        models.LogroUsuario.id_usuario == current_user.id_usuario
    )}
    logros = evaluate_user_achievements(current_user, db)
    commit_db(db)
    db.refresh(animal)
    db.refresh(avistamiento)
    db.refresh(current_user)

    logger.info(
        "Catch | user_id=%s | animal_id=%s | new=%s", current_user.id_usuario, animal.id_animal, es_nuevo
    )
    return {
        "animal": ver_animal(animal, current_user),
        "avistamiento": ver_avistamiento(avistamiento, current_user),
        "es_animal_nuevo": es_nuevo,
        "raza_nueva": raza_nueva,
        "raza_rara": animal.raza in RARE_BREED_IDS,
        "xp_ganado": XP_POR_CAPTURA,
        "puntos_totales": current_user.puntos_totales,
        "nivel_actual": current_user.nivel_actual,
        "subio_nivel": current_user.nivel_actual > nivel_anterior,
        "logros_nuevos": [logro for logro in logros if logro["completado"] and logro["clave"] not in previos],
    }

@app.get("/usuarios/me/avistamientos", response_model=List[schemas.AvistamientoResponse])
def obtener_mis_avistamientos(
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """The authenticated author's sightings; the owner is never supplied by the client."""
    propios = db.query(models.Avistamiento).options(selectinload(models.Avistamiento.confirmaciones)).filter(
        models.Avistamiento.id_usuario == current_user.id_usuario
    ).order_by(models.Avistamiento.fecha_creacion.desc())
    return [ver_avistamiento(item, current_user) for item in propios]


@app.get("/usuarios/me/actividad", response_model=List[schemas.ActividadItem])
def obtener_mi_actividad(
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """What happened to this player, newest first: confirmations of their sightings,
    other players seeing animals they had already found, and achievements."""
    yo = current_user.id_usuario
    confirmaciones = (
        db.query(models.Confirmacion, models.Animal)
        .join(models.Avistamiento, models.Avistamiento.id_avistamiento == models.Confirmacion.id_avistamiento)
        .join(models.Animal, models.Animal.id_animal == models.Avistamiento.id_animal)
        .filter(models.Avistamiento.id_usuario == yo)
        .order_by(models.Confirmacion.fecha_confirmacion.desc()).limit(MAX_ACTIVIDAD)
    )
    mios = (
        db.query(models.Avistamiento.id_animal, func.min(models.Avistamiento.fecha_creacion).label("primera"))
        .filter(models.Avistamiento.id_usuario == yo).group_by(models.Avistamiento.id_animal).subquery()
    )
    de_otros = (
        db.query(models.Avistamiento, models.Animal)
        .join(mios, mios.c.id_animal == models.Avistamiento.id_animal)
        .join(models.Animal, models.Animal.id_animal == models.Avistamiento.id_animal)
        .filter(models.Avistamiento.id_usuario != yo, models.Avistamiento.fecha_creacion > mios.c.primera)
        .order_by(models.Avistamiento.fecha_creacion.desc()).limit(MAX_ACTIVIDAD)
    )
    items = [{"tipo": "confirmacion", "fecha": fila.fecha_confirmacion, "animal": animal, "xp": fila.xp_autor} for fila, animal in confirmaciones]
    items += [{"tipo": "avistamiento", "fecha": fila.fecha_creacion, "animal": animal} for fila, animal in de_otros]
    definiciones = {item["id"]: item for item in ACHIEVEMENT_DEFINITIONS}
    for logro in db.query(models.LogroUsuario).filter(models.LogroUsuario.id_usuario == yo):
        if logro.clave_logro in definiciones:
            definicion = definiciones[logro.clave_logro]
            items.append({"tipo": "logro", "fecha": logro.fecha_desbloqueo, "clave": logro.clave_logro,
                          "titulo": definicion["title"], "rareza": definicion["rarity"], "patitas": logro.puntos_otorgados})
    for item in items:
        item["fecha"] = as_utc(item["fecha"])
        if item.get("animal"):
            animal = item["animal"]
            item["animal"] = {campo: getattr(animal, campo) for campo in schemas.AnimalActividad.model_fields}
    return sorted(items, key=lambda item: item["fecha"], reverse=True)[:MAX_ACTIVIDAD]


@app.get("/animales/{id_animal}/historial", response_model=List[schemas.AvistamientoResponse])
def obtener_historial_animal(
    id_animal: UUID,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """Obtiene toda la ruta y el historial cronológico de un animal."""
    animal_db = db.query(models.Animal).filter(models.Animal.id_animal == id_animal).first()
    if not animal_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El animal no existe.")

    historial = db.query(models.Avistamiento)\
        .options(selectinload(models.Avistamiento.confirmaciones))\
        .filter(models.Avistamiento.id_animal == id_animal)\
        .order_by(models.Avistamiento.fecha_creacion.desc())\
        .all()

    return [ver_avistamiento(item, current_user) for item in historial]

@app.delete("/avistamientos/{id_avistamiento}")
def eliminar_avistamiento(
    id_avistamiento: UUID,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    """
    Elimina un avistamiento que el propio usuario registró (corregir un error).

    Transacción atómica que mantiene la integridad de TODO el grafo:
      - Solo el autor o un administrador puede borrarlo.
      - Si no quedan avistamientos, elimina el pin vacío del animal.
      - Revierte el XP otorgado en su día: -5 al autor y -1 a cada usuario cuya
        confirmación se borra en cascada (consistente con DELETE /confirmar).
      - Retira los logros, y sus Patitas, que el autor ya no cumple.
      - Recalcula los campos desnormalizados del animal (total y última
        ubicación/fecha) a partir de los avistamientos restantes.
    """
    avistamiento = db.query(models.Avistamiento)\
        .filter(models.Avistamiento.id_avistamiento == id_avistamiento).first()
    if not avistamiento:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Avistamiento no encontrado.")

    # Permissions come from the database, never from request data or an email match.
    if not current_user.is_admin and str(avistamiento.id_usuario) != str(current_user.id_usuario):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para eliminar este avistamiento."
        )

    id_animal = avistamiento.id_animal
    fotos = quitar_avistamiento(avistamiento, db)
    if fotos is None:
        raise HTTPException(status_code=404, detail="Avistamiento no encontrado.")
    animal_eliminado = db.query(models.Animal).filter(models.Animal.id_animal == id_animal).first() is None
    cerrar_reportes(db, "avistamiento", id_avistamiento, "eliminado")
    if animal_eliminado:
        cerrar_reportes(db, "animal", id_animal, "eliminado")
    commit_db(db)
    borrar_fotos(fotos, db)

    logger.info(
        "Sighting deleted | user_id=%s | sighting_id=%s | animal_id=%s",
        current_user.id_usuario,
        id_avistamiento,
        id_animal,
    )
    return {"mensaje": "Avistamiento eliminado exitosamente.", "animal_eliminado": animal_eliminado}

# ==========================================
# ENDPOINTS DE CONFIRMACIONES
# ==========================================
@app.post("/avistamientos/{id_avistamiento}/confirmar", response_model=schemas.ConfirmacionResponse)
def confirmar_avistamiento(
    id_avistamiento: UUID,
    datos: schemas.ConfirmacionCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    """Vouches for another player's sighting from nearby. Both players get XP."""
    ahora = datetime.now(timezone.utc)
    comprobar_precision(datos.precision_m)
    no_existe = HTTPException(status_code=404, detail="Avistamiento no encontrado.")
    avistamiento = db.query(models.Avistamiento).filter(models.Avistamiento.id_avistamiento == id_avistamiento).first()
    if not avistamiento or not bloquear_animal(db, avistamiento.id_animal):
        raise no_existe
    # Read again now that nothing else can delete or confirm it.
    avistamiento = db.query(models.Avistamiento).populate_existing().filter(models.Avistamiento.id_avistamiento == id_avistamiento).first()
    if not avistamiento:
        raise no_existe
    if avistamiento.id_usuario == current_user.id_usuario:
        raise HTTPException(status_code=400, detail="No puedes confirmar tu propio avistamiento.")
    if db.query(models.Confirmacion).filter(
        models.Confirmacion.id_usuario == current_user.id_usuario, models.Confirmacion.id_avistamiento == id_avistamiento
    ).first():
        raise HTTPException(status_code=400, detail="Ya has confirmado este avistamiento.")
    if not is_near((avistamiento.latitud, avistamiento.longitud), datos.latitud, datos.longitud, datos.precision_m):
        # No distance in the answer: it would help locate the animal.
        raise HTTPException(status_code=409, detail="Acércate al lugar del avistamiento para confirmarlo.")

    usuarios = lock_users(db, [current_user.id_usuario, avistamiento.id_usuario])
    yo = usuarios[current_user.id_usuario]
    comprobar_viaje(yo, datos.latitud, datos.longitud, ahora)
    yo.ultima_confirmacion_en = ahora
    yo.ultima_confirmacion_latitud = datos.latitud
    yo.ultima_confirmacion_longitud = datos.longitud
    cambiar_xp(yo, XP_POR_CONFIRMAR)
    cambiar_xp(usuarios[avistamiento.id_usuario], XP_POR_CONFIRMAR)
    nueva_confirmacion = models.Confirmacion(
        id_usuario=yo.id_usuario, id_avistamiento=id_avistamiento, xp_autor=XP_POR_CONFIRMAR
    )
    db.add(nueva_confirmacion)
    commit_db(db)
    db.refresh(nueva_confirmacion)
    logger.info(
        "Sighting confirmed | user_id=%s | sighting_id=%s",
        current_user.id_usuario,
        nueva_confirmacion.id_avistamiento,
    )
    return nueva_confirmacion

@app.delete("/avistamientos/{id_avistamiento}/confirmar")
def eliminar_confirmacion(
    id_avistamiento: UUID,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    if not quitar_confirmacion(current_user.id_usuario, id_avistamiento, db):
        raise HTTPException(status_code=404, detail="No tienes una confirmación registrada para este avistamiento.")
    commit_db(db)
    return {"mensaje": "Confirmación retirada exitosamente."}

@app.get("/avistamientos/{id_avistamiento}/confirmaciones", response_model=schemas.ListaConfirmacionesResponse)
def obtener_confirmaciones(
    id_avistamiento: UUID,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    avistamiento = db.query(models.Avistamiento).filter(models.Avistamiento.id_avistamiento == id_avistamiento).first()
    if not avistamiento:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Avistamiento no encontrado.")

    confirmaciones = db.query(models.Confirmacion).filter(models.Confirmacion.id_avistamiento == id_avistamiento).all()
    
    return {
        "cantidad_total": len(confirmaciones),
        "confirmado_por_mi": any(c.id_usuario == current_user.id_usuario for c in confirmaciones),
    }


# ==========================================
# TIENDA DE PATITAS
# ==========================================
def ver_tienda(usuario: models.Usuario, db: Session) -> dict:
    compras = {articulo for (articulo,) in db.query(models.Compra.articulo).filter(models.Compra.id_usuario == usuario.id_usuario)}
    return {
        "patitas": usuario.patitas,
        "avatar": usuario.avatar,
        "marco": usuario.marco,
        "articulos": [{**articulo, "comprado": articulo["id"] in compras} for articulo in SHOP_ITEMS],
    }


@app.get("/tienda", response_model=schemas.TiendaResponse)
def obtener_tienda(db: Session = Depends(get_db), current_user: models.Usuario = Depends(get_current_user)):
    return ver_tienda(current_user, db)


@app.post("/tienda/{articulo}/comprar", response_model=schemas.TiendaResponse)
def comprar_articulo(articulo: str, db: Session = Depends(get_db), current_user: models.Usuario = Depends(get_current_user)):
    """Buys an item and puts it on."""
    datos = SHOP_ITEMS_BY_ID.get(articulo)
    if not datos:
        raise HTTPException(status_code=404, detail="Ese artículo no existe.")
    ya_comprado = HTTPException(status_code=409, detail="Ya tienes este artículo.")
    if db.query(models.Compra).filter(models.Compra.id_usuario == current_user.id_usuario, models.Compra.articulo == articulo).first():
        raise ya_comprado
    # The balance is checked inside the UPDATE, so parallel purchases cannot overspend.
    pago = db.execute(
        update(models.Usuario)
        .where(
            models.Usuario.id_usuario == current_user.id_usuario,
            models.Usuario.puntos_logros - models.Usuario.patitas_gastadas >= datos["precio"],
        )
        .values(patitas_gastadas=models.Usuario.patitas_gastadas + datos["precio"], **{datos["tipo"]: articulo})
        .execution_options(synchronize_session=False)
    )
    if pago.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="No tienes suficientes Patitas.")
    db.add(models.Compra(id_usuario=current_user.id_usuario, articulo=articulo, precio=datos["precio"]))
    try:
        db.commit()
    except IntegrityError as exc:
        # The same item was bought by a parallel request; this payment is undone.
        db.rollback()
        raise ya_comprado from exc
    db.refresh(current_user)
    return ver_tienda(current_user, db)


@app.put("/usuarios/me/apariencia", response_model=schemas.TiendaResponse)
def equipar_articulo(
    datos: schemas.EquiparArticulo, db: Session = Depends(get_db), current_user: models.Usuario = Depends(get_current_user)
):
    if datos.articulo:
        comprado = db.query(models.Compra).filter(
            models.Compra.id_usuario == current_user.id_usuario, models.Compra.articulo == datos.articulo
        ).first()
        if not comprado or SHOP_ITEMS_BY_ID.get(datos.articulo, {}).get("tipo") != datos.tipo:
            raise HTTPException(status_code=409, detail="Primero compra este artículo.")
    setattr(current_user, datos.tipo, datos.articulo or None)
    commit_db(db)
    db.refresh(current_user)
    return ver_tienda(current_user, db)


# ==========================================
# REPORTES Y MODERACIÓN
# ==========================================
MODELO_REPORTADO = {
    "animal": (models.Animal, models.Animal.id_animal),
    "avistamiento": (models.Avistamiento, models.Avistamiento.id_avistamiento),
}


def buscar_reportado(db: Session, tipo: str, id_objeto: UUID):
    modelo, clave = MODELO_REPORTADO[tipo]
    return db.query(modelo).filter(clave == id_objeto).first()


def get_admin(current_user: models.Usuario = Depends(get_current_user)) -> models.Usuario:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Solo para administradores.")
    return current_user


@app.post("/reportes", response_model=schemas.MensajeResponse)
@limiter.limit("10/minute")
def crear_reporte(
    datos: schemas.ReporteCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    """Players never learn who made a sighting, so reporting it is also how they report its author."""
    objeto = buscar_reportado(db, datos.tipo, datos.id_objeto)
    if not objeto:
        raise HTTPException(status_code=404, detail="Eso ya no existe.")
    if datos.tipo == "avistamiento" and objeto.id_usuario == current_user.id_usuario:
        raise HTTPException(status_code=400, detail="Este avistamiento es tuyo. Puedes eliminarlo.")
    db.add(models.Reporte(
        id_usuario=current_user.id_usuario, tipo=datos.tipo, id_objeto=datos.id_objeto,
        motivo=datos.motivo, detalle=datos.detalle.strip(),
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya enviaste un reporte sobre esto.") from exc
    logger.info("Report created | kind=%s | object_id=%s", datos.tipo, datos.id_objeto)
    return {"mensaje": "Gracias. Un moderador lo revisará."}


@app.get("/moderacion/reportes", response_model=List[schemas.CasoModeracion])
def obtener_reportes(db: Session = Depends(get_db), admin: models.Usuario = Depends(get_admin)):
    """Pending reports, one entry per animal or sighting, the most reported first."""
    casos: dict = {}
    for reporte in db.query(models.Reporte).filter(models.Reporte.estado == "pendiente").order_by(models.Reporte.fecha_creacion):
        casos.setdefault((reporte.tipo, reporte.id_objeto), []).append(reporte)
    respuesta = []
    for (tipo, id_objeto), reportes in casos.items():
        objeto = buscar_reportado(db, tipo, id_objeto)
        if not objeto:
            continue
        animal = objeto if tipo == "animal" else objeto.animal
        autor = animal.descubridor if tipo == "animal" else objeto.usuario
        respuesta.append({
            "tipo": tipo,
            "id_objeto": id_objeto,
            "id_animal": animal.id_animal,
            "animal": animal.nombre or f"{animal.especie.value} · {animal.color_principal}",
            "foto_url": animal.foto_principal if tipo == "animal" else objeto.foto_url,
            "descripcion": "" if tipo == "animal" else objeto.descripcion,
            "autor": autor.username,
            "autor_es_admin": autor.is_admin,
            "total_avistamientos": animal.total_avistamientos,
            "reportes": reportes,
        })
    return sorted(respuesta, key=lambda caso: -len(caso["reportes"]))


@app.post("/moderacion/{tipo}/{id_objeto}", response_model=schemas.MensajeResponse)
def decidir_reporte(
    tipo: schemas.TipoReporte,
    id_objeto: UUID,
    datos: schemas.DecisionModeracion,
    db: Session = Depends(get_db),
    admin: models.Usuario = Depends(get_admin),
):
    """Settles every pending report about one animal or sighting.

    "eliminar" removes it; "bloquear" also blocks its author.
    """
    objeto = buscar_reportado(db, tipo, id_objeto)
    if not objeto:
        raise HTTPException(status_code=404, detail="Eso ya no existe.")
    pendiente = db.query(models.Reporte).filter(
        models.Reporte.tipo == tipo, models.Reporte.id_objeto == id_objeto, models.Reporte.estado == "pendiente"
    ).first()
    if not pendiente:
        raise HTTPException(status_code=409, detail="Ese reporte ya se resolvió.")
    if datos.accion == "descartar":
        cerrar_reportes(db, tipo, id_objeto, "descartado")
        commit_db(db)
        return {"mensaje": "Reporte descartado."}

    autor = objeto.descubridor if tipo == "animal" else objeto.usuario
    if datos.accion == "bloquear":
        if autor.is_admin:
            raise HTTPException(status_code=409, detail="No se puede bloquear a un administrador.")
        autor.bloqueado = True
        # Ends every open session.
        autor.version_token = (autor.version_token or 0) + 1

    cerrar_reportes(db, tipo, id_objeto, "bloqueado" if datos.accion == "bloquear" else "eliminado")
    id_animal = objeto.id_animal
    fotos = set()
    for avistamiento in list(objeto.avistamientos) if tipo == "animal" else [objeto]:
        cerrar_reportes(db, "avistamiento", avistamiento.id_avistamiento, "eliminado")
        fotos |= quitar_avistamiento(avistamiento, db) or set()
    if not buscar_reportado(db, "animal", id_animal):
        cerrar_reportes(db, "animal", id_animal, "eliminado")
    commit_db(db)
    borrar_fotos(fotos, db)
    logger.info("Moderation | admin_id=%s | kind=%s | object_id=%s | action=%s", admin.id_usuario, tipo, id_objeto, datos.accion)
    return {"mensaje": "Contenido eliminado y jugador bloqueado." if datos.accion == "bloquear" else "Contenido eliminado."}


@app.get("/moderacion/bloqueados", response_model=List[schemas.UsuarioBloqueado])
def obtener_bloqueados(db: Session = Depends(get_db), admin: models.Usuario = Depends(get_admin)):
    return db.query(models.Usuario).filter(models.Usuario.bloqueado.is_(True)).order_by(models.Usuario.username).all()


@app.delete("/moderacion/bloqueados/{id_usuario}", response_model=schemas.MensajeResponse)
def desbloquear_usuario(id_usuario: UUID, db: Session = Depends(get_db), admin: models.Usuario = Depends(get_admin)):
    usuario = db.query(models.Usuario).filter(models.Usuario.id_usuario == id_usuario).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="El usuario no existe.")
    usuario.bloqueado = False
    commit_db(db)
    return {"mensaje": "Jugador desbloqueado."}


# ==========================================
# FRONTEND ESTÁTICO (SPA) — catch-all al MISMO origen que la API.
# Debe declararse AL FINAL: las rutas de la API ya están registradas y tienen
# prioridad. Solo las rutas GET no reconocidas (páginas del router del cliente,
# assets del build) caen aquí. Las rutas de API usan vocabulario distinto
# (/usuarios, /animales, /avistamientos) al del frontend (/animals, /dashboard),
# así que no hay colisión.
# ==========================================
if FRONTEND_DIST.is_dir():
    _DIST_ROOT = FRONTEND_DIST.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def servir_spa(full_path: str):
        # Sirve un archivo real del build si existe (assets, manifest, favicon…);
        # de lo contrario devuelve index.html para que el router del cliente
        # resuelva la navegación. Se valida que la ruta quede dentro de dist
        # (defensa contra path traversal).
        candidate = (_DIST_ROOT / full_path).resolve()
        if candidate.is_file() and (candidate == _DIST_ROOT or _DIST_ROOT in candidate.parents):
            return FileResponse(candidate)
        return FileResponse(_DIST_ROOT / "index.html")
