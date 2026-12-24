"""Every table of the game, for new databases and for those made before Alembic.

Older databases were created by the app itself and can miss whole tables or some
columns. This only adds what is missing, so running it on them loses nothing.

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

from achievements import breed_from_old_description
from models import GUID

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

MOMENT = sa.DateTime(timezone=True)
ZERO = {"server_default": "0", "nullable": False}
NO = {"server_default": sa.false(), "nullable": False}


def tables() -> dict[str, list]:
    """Written out here on purpose: this must not change when models.py does."""
    species = sa.Enum("GATO", "PERRO", name="especiepermitida")
    user = lambda nullable=False: sa.Column("id_usuario", GUID(), sa.ForeignKey("usuarios.id_usuario"), nullable=nullable)
    return {
        "niveles": [
            sa.Column("nivel", sa.Integer, primary_key=True),
            sa.Column("titulo", sa.String(50), nullable=False),
            sa.Column("puntos_requeridos", sa.Integer, nullable=False),
        ],
        "usuarios": [
            sa.Column("id_usuario", GUID(), primary_key=True),
            sa.Column("username", sa.String(50), unique=True, nullable=False),
            sa.Column("email", sa.String(100), unique=True, nullable=False),
            sa.Column("password", sa.String(255), nullable=False),
            sa.Column("is_admin", sa.Boolean, **NO),
            sa.Column("puntos_totales", sa.Integer),
            sa.Column("puntos_logros", sa.Integer, **ZERO),
            sa.Column("nivel_actual", sa.Integer, sa.ForeignKey("niveles.nivel")),
            sa.Column("fecha_creacion", MOMENT),
            sa.Column("ultima_captura_en", MOMENT),
            sa.Column("ultima_captura_latitud", sa.Float),
            sa.Column("ultima_captura_longitud", sa.Float),
            sa.Column("ultima_confirmacion_en", MOMENT),
            sa.Column("ultima_confirmacion_latitud", sa.Float),
            sa.Column("ultima_confirmacion_longitud", sa.Float),
            sa.Column("codigo_recuperacion", sa.String(64)),
            sa.Column("version_token", sa.Integer, **ZERO),
            sa.Column("bloqueado", sa.Boolean, **NO),
            sa.Column("patitas_gastadas", sa.Integer, **ZERO),
            sa.Column("avatar", sa.String(40)),
            sa.Column("marco", sa.String(40)),
        ],
        "animales": [
            sa.Column("id_animal", GUID(), primary_key=True),
            sa.Column("id_descubridor", GUID(), sa.ForeignKey("usuarios.id_usuario"), nullable=False),
            sa.Column("nombre", sa.String(80)),
            sa.Column("especie", species, nullable=False),
            sa.Column("color_principal", sa.String(50), nullable=False),
            sa.Column("raza", sa.String(40)),
            sa.Column("foto_principal", sa.String(255)),
            sa.Column("fecha_primer_avistamiento", MOMENT, nullable=False),
            sa.Column("fecha_ultimo_avistamiento", MOMENT, nullable=False),
            sa.Column("total_avistamientos", sa.Integer),
            sa.Column("ultima_latitud", sa.Float, nullable=False),
            sa.Column("ultima_longitud", sa.Float, nullable=False),
        ],
        "logros_usuarios": [
            sa.Column("id_logro_usuario", GUID(), primary_key=True),
            user(),
            sa.Column("clave_logro", sa.String(80), nullable=False),
            sa.Column("puntos_otorgados", sa.Integer, nullable=False),
            sa.Column("fecha_desbloqueo", MOMENT),
            sa.UniqueConstraint("id_usuario", "clave_logro", name="_usuario_logro_uc"),
        ],
        "compras": [
            sa.Column("id_compra", GUID(), primary_key=True),
            user(),
            sa.Column("articulo", sa.String(40), nullable=False),
            sa.Column("precio", sa.Integer, nullable=False),
            sa.Column("fecha_creacion", MOMENT, nullable=False),
            sa.UniqueConstraint("id_usuario", "articulo", name="_usuario_articulo_uc"),
        ],
        "reportes": [
            sa.Column("id_reporte", GUID(), primary_key=True),
            user(nullable=True),
            sa.Column("tipo", sa.String(20), nullable=False),
            sa.Column("id_objeto", GUID(), index=True, nullable=False),
            sa.Column("motivo", sa.String(30), nullable=False),
            sa.Column("detalle", sa.String(255), nullable=False),
            sa.Column("estado", sa.String(20), index=True, nullable=False),
            sa.Column("fecha_creacion", MOMENT, nullable=False),
            sa.Column("fecha_revision", MOMENT),
            sa.UniqueConstraint("id_usuario", "tipo", "id_objeto", name="_reporte_unico_uc"),
        ],
        "avistamientos": [
            sa.Column("id_avistamiento", GUID(), primary_key=True),
            sa.Column("id_animal", GUID(), sa.ForeignKey("animales.id_animal"), nullable=False),
            user(),
            sa.Column("latitud", sa.Float, nullable=False),
            sa.Column("longitud", sa.Float, nullable=False),
            sa.Column("descripcion", sa.String(255), nullable=False),
            sa.Column("foto_url", sa.String(255)),
            sa.Column("fecha_creacion", MOMENT),
            sa.Column("fecha_local", sa.Date),
        ],
        "fotos": [
            sa.Column("id_foto", GUID(), primary_key=True),
            user(),
            sa.Column("url", sa.String(255), unique=True, nullable=False),
            sa.Column("huella", sa.String(64), index=True, nullable=False),
            sa.Column("usada", sa.Boolean, **NO),
            sa.Column("fecha_creacion", MOMENT, nullable=False),
        ],
        "confirmaciones": [
            sa.Column("id_confirmacion", GUID(), primary_key=True),
            user(),
            sa.Column("id_avistamiento", GUID(), sa.ForeignKey("avistamientos.id_avistamiento"), nullable=False),
            sa.Column("fecha_confirmacion", MOMENT),
            sa.Column("xp_autor", sa.Integer, **ZERO),
            sa.UniqueConstraint("id_usuario", "id_avistamiento", name="_usuario_avistamiento_uc"),
        ],
    }


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    existing = set(inspector.get_table_names())
    old_form_breeds = False
    for name, parts in tables().items():
        if name not in existing:
            op.create_table(name, *parts)
            continue
        present = {column["name"] for column in inspector.get_columns(name)}
        for column in (part for part in parts if isinstance(part, sa.Column) and part.name not in present):
            op.add_column(name, column)
            old_form_breeds = old_form_breeds or (name, column.name) == ("animales", "raza")
    if old_form_breeds:
        keep_breeds_from_old_form(connection)


def keep_breeds_from_old_form(connection) -> None:
    """Keeps breeds that players typed exactly in the first sighting of the old form."""
    animals = sa.table("animales", sa.column("id_animal"), sa.column("especie"), sa.column("raza"))
    sightings = sa.table("avistamientos", sa.column("id_animal"), sa.column("descripcion"), sa.column("fecha_creacion"))
    species = {str(row.id_animal): str(row.especie).capitalize() for row in connection.execute(sa.select(animals.c.id_animal, sa.cast(animals.c.especie, sa.String).label("especie")))}
    seen = set()
    for row in connection.execute(sa.select(sightings).order_by(sightings.c.fecha_creacion)).all():
        if row.id_animal in seen:
            continue
        seen.add(row.id_animal)
        breed = breed_from_old_description(row.descripcion, species.get(str(row.id_animal)))
        if breed:
            connection.execute(animals.update().where(animals.c.id_animal == row.id_animal).values(raza=breed))


def downgrade() -> None:
    raise NotImplementedError("This would delete the players' data. Restore a backup instead.")
