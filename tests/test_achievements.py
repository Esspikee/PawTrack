from datetime import datetime, timezone
import os
import sys
import types
import unittest
import re
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")
sys.modules.setdefault("dotenv", types.SimpleNamespace(load_dotenv=lambda *args, **kwargs: None))

from achievements import BREEDS, breed_from_old_description, evaluate_user_achievements
from levels import LEVELS
import models
from shop import SHOP_ITEMS


class AchievementEngineTest(unittest.TestCase):
    def test_frontend_and_backend_share_the_same_breeds(self):
        source = (Path(__file__).resolve().parents[1] / "frontend/src/data/breeds.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'id: "([^"]+)"', source), [breed["id"] for breed in BREEDS])

    def test_frontend_and_backend_share_levels_and_shop(self):
        data = Path(__file__).resolve().parents[1] / "frontend/src/data"
        levels = re.findall(r'title: "([^"]+)", xp: (\d+)', (data / "levels.js").read_text(encoding="utf-8"))
        self.assertEqual([(title, int(xp)) for title, xp in levels], [(title, xp) for _, title, xp in LEVELS])
        shop = re.findall(r'id: "([^"]+)"', (data / "shop.js").read_text(encoding="utf-8"))
        self.assertEqual(shop, [item["id"] for item in SHOP_ITEMS])

    def test_five_quick_finds_no_longer_pay_like_a_long_game(self):
        for species, breed in (("Perro", "husky"), ("Perro", "golden"), ("Perro", "pug"), ("Gato", "persa"), ("Gato", "siames")):
            self.add_animal_with_sightings(models.EspeciePermitida(species), "gris", breed=breed)
        evaluate_user_achievements(self.user, self.db)
        self.assertLessEqual(self.user.puntos_logros, 40)

    def test_only_an_exact_breed_name_is_kept_from_old_descriptions(self):
        dog, cat = models.EspeciePermitida.PERRO, models.EspeciePermitida.GATO
        self.assertEqual(breed_from_old_description("Husky. Muy amigable", dog), "husky")
        self.assertEqual(breed_from_old_description("jusky", dog), "husky")
        for text, species in (("No es un persa", cat), ("Junto a los pugilistas", dog), ("Husky", cat), ("", dog)):
            self.assertIsNone(breed_from_old_description(text, species), text)

    def test_words_in_name_color_or_description_never_unlock_a_breed(self):
        self.add_animal_with_sightings(models.EspeciePermitida.GATO, "negro persa bengali")
        achievements = evaluate_user_achievements(self.user, self.db)
        self.assertFalse(self.achievement_by_id(achievements, "new_discovery")["completado"])

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        models.Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.db.add(models.Nivel(nivel=1, titulo="Novato", puntos_requeridos=0))
        self.user = models.Usuario(
            username="laura",
            email="laura@example.com",
            password="hashed",
            nivel_actual=1,
        )
        self.db.add(self.user)
        self.db.flush()

    def tearDown(self):
        self.db.close()
        models.Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def add_animal_with_sightings(self, species, text, count=1, created_at=None, breed=None):
        created_at = created_at or datetime(2026, 7, 1, tzinfo=timezone.utc)
        animal = models.Animal(
            id_descubridor=self.user.id_usuario,
            especie=species,
            color_principal=text,
            raza=breed,
            fecha_primer_avistamiento=created_at,
            fecha_ultimo_avistamiento=created_at,
            total_avistamientos=count,
            ultima_latitud=4.711,
            ultima_longitud=-74.072,
        )
        self.db.add(animal)
        self.db.flush()
        for _ in range(count):
            self.db.add(models.Avistamiento(
                id_animal=animal.id_animal,
                id_usuario=self.user.id_usuario,
                latitud=4.711,
                longitud=-74.072,
                descripcion=text,
                fecha_creacion=created_at,
            ))
        self.db.flush()
        return animal

    def achievement_by_id(self, achievements, achievement_id):
        return next(item for item in achievements if item["clave"] == achievement_id)

    def test_unlocks_husky_achievement_once(self):
        self.add_animal_with_sightings(models.EspeciePermitida.PERRO, "gris", count=3, breed="husky")

        first_pass = evaluate_user_achievements(self.user, self.db)
        pack_caller = self.achievement_by_id(first_pass, "three_huskies")

        self.assertTrue(pack_caller["completado"])
        self.assertEqual(pack_caller["progreso"], 3)
        points_after_first_pass = self.user.puntos_logros
        self.assertGreaterEqual(points_after_first_pass, 5)

        second_pass = evaluate_user_achievements(self.user, self.db)

        self.assertTrue(self.achievement_by_id(second_pass, "three_huskies")["completado"])
        self.assertEqual(self.user.puntos_logros, points_after_first_pass)

    def test_locked_hidden_achievements_do_not_reveal_title_or_description(self):
        achievements = evaluate_user_achievements(self.user, self.db)
        hidden = self.achievement_by_id(achievements, "lucky_encounter")

        self.assertFalse(hidden["completado"])
        self.assertTrue(hidden["oculto"])
        self.assertEqual(hidden["titulo"], "???")
        self.assertEqual(hidden["descripcion"], "Logro oculto")

    def test_completed_hidden_achievement_reveals_content_and_awards_patitas(self):
        self.add_animal_with_sightings(models.EspeciePermitida.GATO, "dorado", breed="bengali")

        achievements = evaluate_user_achievements(self.user, self.db)
        hidden = self.achievement_by_id(achievements, "lucky_encounter")

        self.assertTrue(hidden["completado"])
        self.assertEqual(hidden["titulo"], "Encuentro afortunado")
        self.assertEqual(hidden["patitas"], 25)
        self.assertGreaterEqual(self.user.puntos_logros, 25)


if __name__ == "__main__":
    unittest.main()
