"""Confirmations, the player's own midnight, simultaneous requests and long sessions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import unittest
from uuid import UUID

from sqlalchemy import func

import config
import models
import security
from achievements import calculate_metrics
from catch_rules import local_date
from levels import level_for
from test_catch import DOG, GameTestCase, HERE

FAR = {**HERE, "latitud": 6.2442, "longitud": -75.5812}


class FairnessTestCase(GameTestCase):
    def player(self, name):
        self.db.expire_all()
        return self.db.query(models.Usuario).filter_by(username=name).one()

    def confirm(self, who, sighting, place=HERE):
        return self.client.post(f"/avistamientos/{sighting}/confirmar", headers=who, json=place)

    def caught_by_ana(self, **fields):
        return self.catch(self.ana, **{**DOG, **fields}).json()["avistamiento"]["id_avistamiento"]

    def xp(self):
        return self.points(self.ana), self.points(self.beto)


class ConfirmationTest(FairnessTestCase):
    def test_only_from_nearby_and_both_players_are_rewarded(self):
        sighting = self.caught_by_ana()
        self.assertEqual(self.client.post(f"/avistamientos/{sighting}/confirmar", headers=self.beto).status_code, 422)
        self.assertEqual(self.confirm(self.beto, sighting, FAR).status_code, 409)
        vague = {**HERE, "precision_m": config.CATCH_MAX_ACCURACY_M + 1}
        self.assertEqual(self.confirm(self.beto, sighting, vague).status_code, 422)
        self.assertEqual(self.confirm(self.ana, sighting).status_code, 400)
        self.assertEqual(self.xp(), (5, 0))
        self.assertEqual(self.confirm(self.beto, sighting).status_code, 200)
        self.assertEqual(self.confirm(self.beto, sighting).status_code, 400)
        self.assertEqual(self.xp(), (6, 1))

    def test_everything_is_returned_when_undone(self):
        sighting = self.caught_by_ana()
        self.confirm(self.beto, sighting)
        self.assertEqual(self.client.delete(f"/avistamientos/{sighting}/confirmar", headers=self.beto).status_code, 200)
        self.assertEqual(self.client.delete(f"/avistamientos/{sighting}/confirmar", headers=self.beto).status_code, 404)
        self.assertEqual(self.xp(), (5, 0))
        self.confirm(self.beto, sighting)
        self.client.delete(f"/avistamientos/{sighting}", headers=self.ana)
        self.assertEqual(self.xp(), (0, 0))

    def test_old_confirmations_never_cost_the_author(self):
        sighting = self.caught_by_ana()
        self.confirm(self.beto, sighting)
        self.db.query(models.Confirmacion).update({"xp_autor": 0})
        self.player("ana").puntos_totales = 5
        self.db.commit()
        self.client.delete(f"/avistamientos/{sighting}/confirmar", headers=self.beto)
        self.assertEqual(self.xp(), (5, 0))

    def test_cannot_confirm_across_the_country_in_seconds(self):
        here = self.caught_by_ana()
        self.rewind(hours=30)
        there = self.catch(self.ana, **{**DOG, **FAR}).json()["avistamiento"]["id_avistamiento"]
        self.assertEqual(self.confirm(self.beto, here).status_code, 200)
        self.assertEqual(self.confirm(self.beto, there, FAR).status_code, 409)
        self.assertEqual(self.catch(self.beto, **{**DOG, **FAR}).status_code, 409)


class DayTest(FairnessTestCase):
    def test_the_day_ends_at_the_players_midnight(self):
        moment = datetime(2026, 7, 2, 1, 30, tzinfo=timezone.utc)
        self.assertEqual(local_date(moment, "America/Bogota"), date(2026, 7, 1))
        self.assertEqual(local_date(moment, "Europe/Madrid"), date(2026, 7, 2))
        for unknown in (None, "", "Nowhere/City", "../etc/passwd", "x\0y"):
            self.assertEqual(local_date(moment.replace(tzinfo=None), unknown), date(2026, 7, 1), unknown)

    def test_catch_keeps_the_players_day(self):
        self.assertEqual(self.catch(self.ana, **DOG, zona_horaria="Pacific/Kiritimati").status_code, 200)
        saved = self.db.query(models.Avistamiento).one()
        self.assertEqual(saved.fecha_local, local_date(saved.fecha_creacion, "Pacific/Kiritimati"))
        self.assertEqual(self.catch(self.beto, **DOG, zona_horaria="Nowhere/City").status_code, 200)

    def test_evening_and_morning_walks_make_a_streak(self):
        sighting = self.db.get(models.Avistamiento, UUID(self.caught_by_ana()))
        for hours in (0, 24, 48):  # 8 p.m. in Bogota on three days, plus 6 a.m. on the first.
            self.db.add(models.Avistamiento(id_animal=sighting.id_animal, id_usuario=sighting.id_usuario, latitud=1, longitud=1,
                descripcion="", fecha_creacion=datetime(2026, 7, 2, 1, tzinfo=timezone.utc) + timedelta(hours=hours)))
        self.db.add(models.Avistamiento(id_animal=sighting.id_animal, id_usuario=sighting.id_usuario, latitud=1, longitud=1,
            descripcion="", fecha_creacion=datetime(2026, 7, 1, 11, tzinfo=timezone.utc)))
        self.db.flush()
        self.assertEqual(calculate_metrics(self.player("ana"), self.db)["max_daily_streak"], 3)


class SimultaneousTest(FairnessTestCase):
    def setUp(self):
        super().setUp()
        self.crowd = [self.user(f"p{n}") for n in range(12)]

    def together(self, action, items):
        with ThreadPoolExecutor(len(items)) as pool:
            return list(pool.map(action, items))

    def check(self):
        """Every stored number must match what is really in the tables."""
        self.db.expire_all()
        for user in self.db.query(models.Usuario):
            sightings = self.db.query(models.Avistamiento).filter_by(id_usuario=user.id_usuario).count()
            given = self.db.query(models.Confirmacion).filter_by(id_usuario=user.id_usuario).count()
            received = self.db.query(func.coalesce(func.sum(models.Confirmacion.xp_autor), 0)).join(models.Avistamiento).filter(
                models.Avistamiento.id_usuario == user.id_usuario).scalar()
            self.assertEqual(user.puntos_totales, 5 * sightings + given + received, user.username)
            self.assertEqual(user.nivel_actual, level_for(user.puntos_totales))
            self.assertEqual(user.puntos_logros, sum(row.puntos_otorgados for row in user.logros_rel), user.username)
        for animal in self.db.query(models.Animal):
            self.assertEqual(animal.total_avistamientos, len(animal.avistamientos))

    def test_confirmations(self):
        sighting = self.caught_by_ana()
        self.assertEqual(set(r.status_code for r in self.together(lambda who: self.confirm(who, sighting), self.crowd)), {200})
        self.assertEqual(self.points(self.ana), 5 + len(self.crowd))
        self.check()
        path = f"/avistamientos/{sighting}/confirmar"
        codes = [r.status_code for r in self.together(lambda who: self.client.delete(path, headers=who), self.crowd[:4] * 2)]
        self.assertEqual((codes.count(200), codes.count(404)), (4, 4))
        self.check()

    def test_the_same_confirmation_counts_once(self):
        sighting = self.caught_by_ana()
        codes = [r.status_code for r in self.together(lambda who: self.confirm(who, sighting), [self.beto] * 6)]
        self.assertEqual((codes.count(200), codes.count(400)), (1, 5))
        self.check()

    def test_catches_of_one_animal_while_others_delete_and_confirm(self):
        first = self.catch(self.ana, **DOG).json()
        animal, sighting = first["animal"]["id_animal"], first["avistamiento"]["id_avistamiento"]
        photos = {id(who): self.upload(who) for who in self.crowd[:8]}

        def act(step):
            kind, who = step
            if kind == "catch":
                return self.catch(who, photo=photos[id(who)], id_animal=animal).status_code
            if kind == "confirm":
                return self.confirm(who, sighting).status_code
            return self.client.delete(f"/avistamientos/{sighting}", headers=self.ana).status_code

        steps = [("catch", who) for who in self.crowd[:4]] + [("confirm", who) for who in self.crowd[8:]] + [("delete", None)] + [
            ("catch", who) for who in self.crowd[4:8]]
        self.assertLessEqual(set(self.together(act, steps)), {200, 404})
        self.check()

    def test_achievements_are_awarded_once(self):
        photo = self.upload(self.ana)
        jobs = [lambda: self.catch(self.ana, photo=photo, **DOG)] + [lambda: self.client.get("/usuarios/me/logros", headers=self.ana)] * 9
        self.assertEqual({r.status_code for r in self.together(lambda job: job(), jobs)}, {200})
        self.check()


class SessionTest(FairnessTestCase):
    def test_sessions_last_and_can_be_renewed(self):
        self.assertGreaterEqual(config.ACCESS_TOKEN_EXPIRE_MINUTES, 60)
        renewed = self.client.post("/sesion/renovar", headers=self.ana)
        self.assertEqual(renewed.status_code, 200)
        headers = {"Authorization": "Bearer " + renewed.json()["access_token"]}
        self.assertEqual(self.client.get("/usuarios/me", headers=headers).json()["username"], "ana")
        self.player("ana").version_token = 1
        self.db.commit()
        self.assertEqual(self.client.post("/sesion/renovar", headers=headers).status_code, 401)
        expired = security.crear_token_acceso({"sub": "beto@example.com"}, timedelta(minutes=-1))
        self.assertEqual(self.client.post("/sesion/renovar", headers={"Authorization": "Bearer " + expired}).status_code, 401)


del GameTestCase, FairnessTestCase

if __name__ == "__main__":
    unittest.main()
