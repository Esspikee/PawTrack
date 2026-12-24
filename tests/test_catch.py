from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from database_for_tests import test_engine

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import sessionmaker

from catch_rules import approximate_location, distance_m, minimum_travel_time
import config
import main
import models
import security

HERE = {"latitud": 4.7110, "longitud": -74.0721, "precision_m": 20}
DOG = {"especie": "Perro", "color_principal": "Gris", "raza": "husky", "nombre": "Luna"}


def picture(shade=0, gps=False, fmt="JPEG"):
    output = io.BytesIO()
    image = Image.new("RGB", (64, 48), (shade % 256, 80, 200 - shade % 200))
    options = {}
    if gps:
        exif = Image.Exif()
        exif.get_ifd(0x8825)[1] = "N"
        exif[0x010F] = "SecretPhone"
        options["exif"] = exif
    image.save(output, fmt, **options)
    return output.getvalue()


class GameTestCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.engine = test_engine(f"{Path(self.folder.name).as_posix()}/test.db")
        models.Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False)
        self.db = self.Session()
        self.db.add_all(models.Nivel(nivel=n, titulo=t, puntos_requeridos=p) for n, t, p in main.NIVELES_SEED)
        self.db.commit()
        self.ana = self.user("ana")
        self.beto = self.user("beto")

        def get_db():
            with self.Session() as db:
                yield db

        main.app.dependency_overrides[main.get_db] = get_db
        self.patches = [
            mock.patch.object(main, "UPLOADS_DIR", Path(self.folder.name)),
            mock.patch.object(main.limiter, "enabled", False),
        ]
        for patch in self.patches:
            patch.start()
        self.client = TestClient(main.app)
        self.shade = 0

    def tearDown(self):
        self.client.close()
        main.app.dependency_overrides.clear()
        for patch in self.patches:
            patch.stop()
        self.db.close()
        self.engine.dispose()
        self.folder.cleanup()

    def user(self, name):
        user = models.Usuario(username=name, email=f"{name}@example.com", password="unused")
        self.db.add(user)
        self.db.commit()
        return {"Authorization": "Bearer " + security.crear_token_acceso({"sub": user.email})}

    def upload(self, who, data=None):
        self.shade += 7
        response = self.client.post("/upload", headers=who, files={"file": ("a.jpg", data or picture(self.shade), "image/jpeg")})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["url"]

    def catch(self, who, photo=None, **fields):
        body = {**HERE, **fields, "foto_url": photo or self.upload(who)}
        return self.client.post("/capturas", headers=who, json=body)

    def rewind(self, **delta):
        """Pretend everything so far happened earlier."""
        delta = timedelta(**delta)
        for user in self.db.query(models.Usuario).filter(models.Usuario.ultima_captura_en.isnot(None)):
            user.ultima_captura_en -= delta
        for sighting in self.db.query(models.Avistamiento):
            sighting.fecha_creacion -= delta
        for photo in self.db.query(models.Foto):
            photo.fecha_creacion -= delta
        self.db.commit()
        self.db.expire_all()

    def points(self, who):
        return self.client.get("/usuarios/me", headers=who).json()["puntos_totales"]


class CatchTest(GameTestCase):
    def test_new_animal_gives_a_full_result(self):
        response = self.catch(self.ana, **DOG)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertTrue(result["es_animal_nuevo"] and result["raza_nueva"])
        self.assertFalse(result["raza_rara"])
        self.assertEqual((result["xp_ganado"], result["puntos_totales"]), (5, 5))
        self.assertEqual(result["animal"]["raza"], "husky")
        self.assertEqual(result["animal"]["total_avistamientos"], 1)
        self.assertEqual({item["clave"] for item in result["logros_nuevos"]}, {"first_steps", "new_discovery"})

    def test_photo_must_be_own_fresh_unused_and_local(self):
        self.assertEqual(self.catch(self.ana, photo="https://example.com/x.jpg", **DOG).status_code, 422)
        self.assertEqual(self.catch(self.ana, photo=self.upload(self.beto), **DOG).status_code, 422)
        old = self.upload(self.ana)
        self.rewind(minutes=config.PHOTO_MAX_AGE_MINUTES + 1)
        self.assertEqual(self.catch(self.ana, photo=old, **DOG).status_code, 409)
        same = picture(3)
        first = self.upload(self.ana, same)
        self.assertEqual(self.catch(self.ana, photo=first, **DOG).status_code, 200)
        self.rewind(minutes=2)
        self.assertEqual(self.catch(self.ana, photo=first, **DOG).status_code, 409)
        self.assertEqual(self.catch(self.ana, photo=self.upload(self.ana, same), **DOG).status_code, 409)
        self.assertEqual(self.points(self.ana), 5)

    def test_vague_location_is_refused(self):
        self.assertEqual(self.catch(self.ana, **DOG, precision_m=config.CATCH_MAX_ACCURACY_M + 1).status_code, 422)

    def test_known_animal_needs_to_be_near_and_not_recent(self):
        animal = self.catch(self.ana, **DOG).json()["animal"]["id_animal"]
        far = self.catch(self.beto, id_animal=animal, latitud=4.7200)
        self.assertEqual(far.status_code, 409)
        self.assertNotRegex(far.json()["detail"], r"\d")
        near = self.catch(self.beto, id_animal=animal, latitud=4.7125)
        self.assertEqual(near.status_code, 200, near.text)
        self.assertFalse(near.json()["es_animal_nuevo"])
        self.assertTrue(near.json()["raza_nueva"])
        self.assertEqual(near.json()["animal"]["total_avistamientos"], 2)
        self.rewind(hours=1)
        self.assertEqual(self.catch(self.beto, id_animal=animal, latitud=4.7125).status_code, 409)
        self.rewind(hours=config.SAME_ANIMAL_HOURS)
        self.assertEqual(self.catch(self.beto, id_animal=animal, latitud=4.7125).status_code, 200)

    def test_waiting_time_and_travel_speed(self):
        self.assertEqual(self.catch(self.ana, **DOG).status_code, 200)
        self.assertEqual(self.catch(self.ana, **DOG).status_code, 429)
        self.rewind(minutes=1)
        self.assertEqual(self.catch(self.ana, **DOG, latitud=40.4, longitud=-3.7).status_code, 409)
        self.assertEqual(self.catch(self.ana, **DOG, latitud=4.7150).status_code, 200)
        self.rewind(hours=12)
        self.assertEqual(self.catch(self.ana, **DOG, latitud=40.4, longitud=-3.7).status_code, 200)
        self.assertEqual(self.points(self.ana), 15)

    def test_simultaneous_requests_give_one_catch(self):
        photos = [self.upload(self.ana) for _ in range(6)]
        with ThreadPoolExecutor(6) as pool:
            codes = list(pool.map(lambda photo: self.catch(self.ana, photo=photo, **DOG).status_code, photos))
        self.assertEqual(codes.count(200), 1, codes)
        self.assertEqual(self.points(self.ana), 5)
        self.assertEqual(self.db.query(models.Avistamiento).count(), 1)

    def test_old_unchecked_endpoints_are_gone(self):
        animal = self.catch(self.ana, **DOG).json()["animal"]["id_animal"]
        self.assertIn(self.client.post("/animales/", headers=self.ana, json=DOG).status_code, (404, 405))
        self.assertIn(self.client.post(f"/animales/{animal}/avistamientos", headers=self.ana, json=HERE).status_code, (404, 405))

    def test_breed_must_match_species(self):
        self.assertEqual(self.catch(self.ana, especie="Gato", color_principal="Gris", raza="husky").status_code, 422)
        self.assertEqual(self.catch(self.ana, especie="Gato", color_principal="Gris", raza="dragon").status_code, 422)
        self.assertIsNone(self.catch(self.ana, especie="Gato", color_principal="Negro").json()["animal"]["raza"])

    def test_nothing_about_animals_or_players_is_public(self):
        result = self.catch(self.ana, **DOG).json()
        animal, sighting = result["animal"]["id_animal"], result["avistamiento"]["id_avistamiento"]
        for path in ("/animales/", f"/animales/{animal}", f"/animales/{animal}/historial", "/usuarios/me/animales", f"/avistamientos/{sighting}/confirmaciones"):
            self.assertEqual(self.client.get(path).status_code, 401, path)

    def test_other_players_get_a_zone_and_no_author(self):
        animal = self.catch(self.ana, **DOG).json()["animal"]["id_animal"]
        real = (HERE["latitud"], HERE["longitud"])

        def places(who):
            listed = self.client.get("/animales/", headers=who).json()[0]
            near = self.client.get("/animales/", headers=who, params={"latitud": 4.71, "longitud": -74.07}).json()[0]
            detail = self.client.get(f"/animales/{animal}", headers=who).json()
            sightings = [*detail["avistamientos"], *self.client.get(f"/animales/{animal}/historial", headers=who).json()]
            for item in (listed, near, detail):
                yield item["ultima_latitud"], item["ultima_longitud"], item["ubicacion_aproximada"], item["radio_zona_m"]
            for item in sightings:
                yield item["latitud"], item["longitud"], item["ubicacion_aproximada"], item["radio_zona_m"]

        self.assertEqual(set(places(self.beto)), {(*approximate_location(*real), True, 50)})
        self.assertNotEqual(approximate_location(*real), real)
        self.assertEqual(set(places(self.ana)), {(*real, False, 0)})
        for path in ("/animales/", f"/animales/{animal}", f"/animales/{animal}/historial"):
            body = self.client.get(path, headers=self.beto).text
            self.assertNotIn("id_usuario", body, path)
            self.assertNotIn("id_descubridor", body, path)

    def test_the_discoverer_only_gets_a_zone_once_someone_else_saw_it_last(self):
        animal = self.catch(self.ana, **DOG).json()["animal"]["id_animal"]
        there = {"latitud": 4.7115, "longitud": -74.0725}
        self.assertEqual(self.catch(self.beto, **there, id_animal=animal).status_code, 200)
        for path in (f"/animales/{animal}", "/animales/", "/usuarios/me/animales"):
            for who, exact in ((self.ana, False), (self.beto, True)):
                body = self.client.get(path, headers=who).json()
                item = body if isinstance(body, dict) else body[0]
                expected = tuple(there.values()) if exact else approximate_location(*there.values())
                self.assertEqual((item["ultima_latitud"], item["ultima_longitud"]), expected, path)

    def test_the_real_place_is_anywhere_inside_the_zone(self):
        for size in (10, 100):
            with mock.patch.object(config, "ZONE_DIAMETER_M", size):
                for lat, lon in ((4.711, -74.0721), (60.17, 24.94), (-33.45, -70.66), (0, 0)):
                    distances = []
                    for step in range(400):  # A walk across several zones.
                        place = (lat + step * size * 3e-7, lon + step * size * 5e-7)
                        zone = approximate_location(*place)
                        self.assertEqual(zone, approximate_location(*zone))
                        distances.append(distance_m(*place, *zone))
                    self.assertLess(max(distances), size / 2 + 0.2)
                    self.assertGreater(max(distances), size / 4)
                    self.assertLess(min(distances), size / 8)

    def test_travel_time(self):
        self.assertEqual(minimum_travel_time(900), timedelta(0))
        self.assertAlmostEqual(minimum_travel_time(61_000).total_seconds(), 1800, delta=1)
        self.assertGreater(minimum_travel_time(8_000_000), timedelta(hours=8))

    def test_uploads_are_cleaned_and_fakes_refused(self):
        fake = self.client.post("/upload", headers=self.ana, files={"file": ("x.jpg", b"\xff\xd8\xffnot a photo", "image/jpeg")})
        self.assertEqual(fake.status_code, 400)
        url = self.upload(self.ana, picture(gps=True))
        stored = (Path(self.folder.name) / url.rsplit("/", 1)[1]).read_bytes()
        self.assertNotIn(b"SecretPhone", stored)
        self.assertEqual(dict(Image.open(io.BytesIO(stored)).getexif()), {})
        self.assertTrue(self.upload(self.ana, picture(gps=False, fmt="PNG")).endswith(".jpg"))


class AccountTest(GameTestCase):
    def register(self, **changes):
        body = {"username": "Carla", "email": "Carla@example.com", "password": "una-clave-larga", **changes}
        return self.client.post("/usuarios/", json=body)

    def login(self, email, password):
        return self.client.post("/login", data={"username": email, "password": password})

    def test_short_passwords_are_refused(self):
        for password in ("1", "1234567", "        "):
            self.assertEqual(self.register(password=password).status_code, 422, password)
        self.assertEqual(self.register(password="12345678").status_code, 200)

    def test_capital_letters_do_not_make_another_account(self):
        self.assertEqual(self.register().status_code, 200)
        self.assertEqual(self.register(username="other", email="carla@EXAMPLE.com").status_code, 409)
        self.assertEqual(self.register(username="CARLA", email="new@example.com").status_code, 409)
        self.assertEqual(self.login("CARLA@example.com", "una-clave-larga").status_code, 200)

    def test_recovery_code_works_once_and_ends_old_sessions(self):
        code = self.register().json()["codigo_recuperacion"]
        self.assertNotIn(code, str(self.db.query(models.Usuario.codigo_recuperacion).all()))
        token = {"Authorization": "Bearer " + self.login("carla@example.com", "una-clave-larga").json()["access_token"]}
        self.assertEqual(self.client.get("/usuarios/me", headers=token).status_code, 200)
        body = {"email": "Carla@example.com", "codigo": code.lower().replace("-", " "), "password_nueva": "otra-clave-larga"}
        self.assertEqual(self.client.post("/cuenta/recuperar", json={**body, "codigo": "AAAA-AAAA"}).status_code, 400)
        self.assertEqual(self.client.post("/cuenta/recuperar", json={**body, "email": "nobody@example.com"}).status_code, 400)
        self.assertEqual(self.client.post("/cuenta/recuperar", json={**body, "password_nueva": "corta"}).status_code, 422)
        reset = self.client.post("/cuenta/recuperar", json=body)
        self.assertEqual(reset.status_code, 200, reset.text)
        self.assertNotEqual(reset.json()["codigo_recuperacion"], code)
        self.assertEqual(self.client.post("/cuenta/recuperar", json=body).status_code, 400)
        self.assertEqual(self.client.get("/usuarios/me", headers=token).status_code, 401)
        self.assertEqual(self.login("carla@example.com", "una-clave-larga").status_code, 401)
        self.assertEqual(self.login("carla@example.com", "otra-clave-larga").status_code, 200)

    def test_account_without_a_code_cannot_be_recovered_but_can_create_one(self):
        blank = {"email": "ana@example.com", "codigo": "", "password_nueva": "otra-clave-larga"}
        self.assertEqual(self.client.post("/cuenta/recuperar", json=blank).status_code, 400)
        self.register()
        token = {"Authorization": "Bearer " + self.login("carla@example.com", "una-clave-larga").json()["access_token"]}
        self.assertEqual(self.client.post("/usuarios/me/codigo-recuperacion", headers=token, json={"password": "mal"}).status_code, 403)
        renewed = self.client.post("/usuarios/me/codigo-recuperacion", headers=token, json={"password": "una-clave-larga"})
        self.assertEqual(renewed.status_code, 200)
        self.assertEqual(self.client.post("/cuenta/recuperar", json={**blank, "email": "carla@example.com", "codigo": renewed.json()["codigo_recuperacion"]}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
