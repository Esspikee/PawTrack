"""Database updates: a new database, one from before Alembic, and drift from models.py."""
import unittest

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from database_for_tests import test_engine
from migrate import upgrade_database
import models

# What the app created by itself in its first version, before names, breeds, XP for authors...
FIRST_VERSION = (
    "CREATE TABLE niveles (nivel INTEGER NOT NULL PRIMARY KEY, titulo VARCHAR(50) NOT NULL, puntos_requeridos INTEGER NOT NULL)",
    "CREATE TABLE usuarios (id_usuario {id} NOT NULL PRIMARY KEY, username VARCHAR(50) NOT NULL, email VARCHAR(100) NOT NULL,"
    " password VARCHAR(255) NOT NULL, puntos_totales INTEGER, nivel_actual INTEGER REFERENCES niveles (nivel), fecha_creacion {moment}, UNIQUE (username), UNIQUE (email))",
    "CREATE TABLE animales (id_animal {id} NOT NULL PRIMARY KEY, id_descubridor {id} NOT NULL REFERENCES usuarios (id_usuario),"
    " especie {species} NOT NULL, color_principal VARCHAR(50) NOT NULL, foto_principal VARCHAR(255), fecha_primer_avistamiento {moment} NOT NULL,"
    " fecha_ultimo_avistamiento {moment} NOT NULL, total_avistamientos INTEGER, ultima_latitud FLOAT NOT NULL, ultima_longitud FLOAT NOT NULL)",
    "CREATE TABLE avistamientos (id_avistamiento {id} NOT NULL PRIMARY KEY, id_animal {id} NOT NULL REFERENCES animales (id_animal),"
    " id_usuario {id} NOT NULL REFERENCES usuarios (id_usuario), latitud FLOAT NOT NULL, longitud FLOAT NOT NULL,"
    " descripcion VARCHAR(255) NOT NULL, foto_url VARCHAR(255), fecha_creacion {moment})",
    "CREATE TABLE confirmaciones (id_confirmacion {id} NOT NULL PRIMARY KEY, id_usuario {id} NOT NULL REFERENCES usuarios (id_usuario),"
    " id_avistamiento {id} NOT NULL REFERENCES avistamientos (id_avistamiento), fecha_confirmacion {moment},"
    " CONSTRAINT _usuario_avistamiento_uc UNIQUE (id_usuario, id_avistamiento))",
)
ANA, LUNA = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
DAY = "'2026-05-01 12:00:00'"


class DatabaseUpdateTest(unittest.TestCase):
    def setUp(self):
        self.engine = test_engine()
        self.addCleanup(self.engine.dispose)

    def differences(self):
        with self.engine.connect() as connection:
            return compare_metadata(MigrationContext.configure(connection), models.Base.metadata)

    def test_a_new_database_matches_the_models_and_updating_again_is_harmless(self):
        upgrade_database(self.engine)
        upgrade_database(self.engine)
        self.assertEqual(self.differences(), [], "models.py changed: run python migrate.py new \"what changed\"")

    def test_the_first_version_is_updated_without_losing_anything(self):
        postgres = self.engine.dialect.name == "postgresql"
        types = {"id": "UUID", "moment": "TIMESTAMP WITH TIME ZONE", "species": "especiepermitida"} if postgres else {
            "id": "CHAR(36)", "moment": "DATETIME", "species": "VARCHAR(5)"}
        with self.engine.begin() as connection:
            if postgres:
                connection.execute(text("CREATE TYPE especiepermitida AS ENUM ('GATO', 'PERRO')"))
            for statement in FIRST_VERSION:
                connection.execute(text(statement.format(**types)))
            connection.execute(text("INSERT INTO niveles VALUES (1, 'Novato', 0)"))
            connection.execute(text(f"INSERT INTO usuarios VALUES ('{ANA}', 'ana', 'ana@example.com', 'x', 5, 1, {DAY})"))
            connection.execute(text(f"INSERT INTO animales VALUES ('{LUNA}', '{ANA}', 'PERRO', 'Gris', NULL, {DAY}, {DAY}, 1, 4.7, -74)"))
            connection.execute(text(f"INSERT INTO avistamientos VALUES ('{LUNA}', '{LUNA}', '{ANA}', 4.7, -74, 'Husky. Muy amigable', NULL, {DAY})"))
        upgrade_database(self.engine)
        with self.engine.connect() as connection:
            self.assertEqual(connection.execute(text("SELECT raza, color_principal FROM animales")).one(), ("husky", "Gris"))
            user = connection.execute(text("SELECT username, puntos_totales, puntos_logros, is_admin, bloqueado FROM usuarios")).one()
        self.assertEqual((user[0], user[1], user[2], bool(user[3]), bool(user[4])), ("ana", 5, 0, False, False))
        self.assertIn("reportes", inspect(self.engine).get_table_names())
        self.assertEqual(self.differences(), [])


if __name__ == "__main__":
    unittest.main()
