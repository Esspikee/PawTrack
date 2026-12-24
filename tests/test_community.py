"""Account deletion, reports, returned Patitas, levels and the shop."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import unittest
from unittest import mock

import config
import main
import models
import security
from levels import level_for
from test_catch import DOG, GameTestCase, HERE


class CommunityTestCase(GameTestCase):
    def setUp(self):
        super().setUp()
        for user in self.db.query(models.Usuario):
            user.password = security.obtener_password_hasheado("clave-de-prueba")
        self.db.commit()

    def player(self, name):
        self.db.expire_all()
        return self.db.query(models.Usuario).filter_by(username=name).one()

    def files(self):
        return {path.name for path in Path(self.folder.name).glob("*.jpg")}

    def delete_account(self, who, password="clave-de-prueba"):
        return self.client.request("DELETE", "/usuarios/me", headers=who, json={"password": password})

    def both_catch_luna(self):
        first = self.catch(self.ana, **DOG).json()
        second = self.catch(self.beto, id_animal=first["animal"]["id_animal"]).json()
        return first, second

    def make_admin(self, name):
        self.player(name).is_admin = True
        self.db.commit()


class AccountDeletionTest(CommunityTestCase):
    def test_needs_the_password(self):
        self.assertEqual(self.client.request("DELETE", "/usuarios/me", json={"password": "x"}).status_code, 401)
        self.assertEqual(self.delete_account(self.ana, "otra").status_code, 403)
        self.assertTrue(self.player("ana"))

    def test_removes_everything_personal_and_keeps_what_others_saw(self):
        first, second = self.both_catch_luna()
        self.rewind(hours=1)
        self.catch(self.ana, **{**DOG, "raza": "pug"})
        self.upload(self.ana)
        url = f"/avistamientos/{first['avistamiento']['id_avistamiento']}/confirmar"
        self.assertEqual(self.client.post(url, headers=self.beto, json=HERE).status_code, 200)
        other = f"/avistamientos/{second['avistamiento']['id_avistamiento']}/confirmar"
        self.assertEqual(self.client.post(other, headers=self.ana, json=HERE).status_code, 200)
        self.client.post("/reportes", headers=self.ana, json={
            "tipo": "avistamiento", "id_objeto": second["avistamiento"]["id_avistamiento"], "motivo": "otro"})
        ana_id = self.player("ana").id_usuario

        response = self.delete_account(self.ana)
        self.assertEqual(response.status_code, 200, response.text)
        self.db.expire_all()
        beto = self.player("beto")
        animal = self.db.query(models.Animal).one()
        self.assertEqual(animal.id_descubridor, beto.id_usuario)
        self.assertEqual(animal.total_avistamientos, 1)
        self.assertEqual(animal.foto_principal, second["avistamiento"]["foto_url"])
        self.assertEqual(beto.puntos_totales, 5)
        self.assertEqual(self.files(), {Path(second["avistamiento"]["foto_url"]).name})
        for model in (models.Avistamiento, models.Foto, models.LogroUsuario, models.Compra, models.Confirmacion):
            self.assertEqual(self.db.query(model).filter_by(id_usuario=ana_id).count(), 0, model)
        self.assertEqual(self.db.query(models.Confirmacion).count(), 0)
        self.assertIsNone(self.db.query(models.Reporte).one().id_usuario)
        self.assertEqual(self.client.get("/usuarios/me", headers=self.ana).status_code, 401)

    def test_old_session_cannot_open_a_new_account_with_the_same_email(self):
        login = {"username": "ana@example.com", "password": "clave-de-prueba"}
        old = {"Authorization": "Bearer " + self.client.post("/login", data=login).json()["access_token"]}
        self.assertEqual(self.client.get("/usuarios/me", headers=old).status_code, 200)
        self.delete_account(old)
        created = self.client.post("/usuarios/", json={"username": "ana", "email": "ana@example.com", "password": "clave-de-prueba"})
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(self.client.get("/usuarios/me", headers=old).status_code, 401)


class ReportTest(CommunityTestCase):
    def report(self, who, kind, target, reason="foto_inapropiada", **extra):
        return self.client.post("/reportes", headers=who, json={"tipo": kind, "id_objeto": target, "motivo": reason, **extra})

    def decide(self, kind, target, action, who=None):
        return self.client.post(f"/moderacion/{kind}/{target}", headers=who or self.beto, json={"accion": action})

    def test_reporting_rules(self):
        first, _ = self.both_catch_luna()
        sighting = first["avistamiento"]["id_avistamiento"]
        self.assertEqual(self.report({}, "avistamiento", sighting).status_code, 401)
        self.assertEqual(self.report(self.ana, "avistamiento", sighting).status_code, 400)
        self.assertEqual(self.report(self.beto, "avistamiento", sighting, "inventado").status_code, 422)
        self.assertEqual(self.report(self.beto, "animal", sighting).status_code, 404)
        self.assertEqual(self.report(self.beto, "avistamiento", sighting).status_code, 200)
        self.assertEqual(self.report(self.beto, "avistamiento", sighting).status_code, 409)

    def test_only_administrators_see_and_settle_reports(self):
        first, _ = self.both_catch_luna()
        sighting = first["avistamiento"]["id_avistamiento"]
        self.report(self.beto, "avistamiento", sighting, detalle="Se ve una cara")
        for method, path in (("GET", "/moderacion/reportes"), ("GET", "/moderacion/bloqueados"),
                             ("POST", f"/moderacion/avistamiento/{sighting}"),
                             ("DELETE", f"/moderacion/bloqueados/{self.player('ana').id_usuario}")):
            self.assertEqual(self.client.request(method, path, headers=self.beto, json={"accion": "eliminar"}).status_code, 403, path)
        self.make_admin("beto")
        case, = self.client.get("/moderacion/reportes", headers=self.beto).json()
        self.assertEqual((case["animal"], case["autor"], case["reportes"][0]["detalle"]), ("Luna", "ana", "Se ve una cara"))
        self.assertEqual(self.decide("avistamiento", sighting, "descartar").status_code, 200)
        self.assertEqual(self.client.get("/moderacion/reportes", headers=self.beto).json(), [])
        self.assertEqual(self.decide("avistamiento", sighting, "eliminar").status_code, 409)
        self.assertEqual(self.db.query(models.Avistamiento).count(), 2)

    def test_removing_and_blocking(self):
        first, _ = self.both_catch_luna()
        animal, sighting = first["animal"]["id_animal"], first["avistamiento"]["id_avistamiento"]
        self.report(self.beto, "avistamiento", sighting)
        self.report(self.beto, "animal", animal)
        self.make_admin("beto")
        self.assertEqual(self.decide("avistamiento", sighting, "bloquear").status_code, 200)
        self.assertEqual(self.db.query(models.Avistamiento).count(), 1)
        self.assertEqual(self.client.get("/usuarios/me", headers=self.ana).status_code, 401)
        login = {"username": "ana@example.com", "password": "clave-de-prueba"}
        self.assertEqual(self.client.post("/login", data=login).status_code, 403)
        blocked, = self.client.get("/moderacion/bloqueados", headers=self.beto).json()
        self.assertEqual(self.client.delete(f"/moderacion/bloqueados/{blocked['id_usuario']}", headers=self.beto).status_code, 200)
        self.assertEqual(self.client.post("/login", data=login).status_code, 200)
        self.assertEqual(self.decide("animal", animal, "eliminar").status_code, 200)
        self.db.expire_all()
        self.assertEqual((self.db.query(models.Animal).count(), self.db.query(models.Avistamiento).count()), (0, 0))
        self.assertEqual(self.files(), set())
        self.assertEqual(self.db.query(models.Reporte).filter_by(estado="pendiente").count(), 0)

    def test_an_administrator_cannot_be_blocked(self):
        first, _ = self.both_catch_luna()
        sighting = first["avistamiento"]["id_avistamiento"]
        self.report(self.beto, "avistamiento", sighting)
        self.make_admin("ana")
        self.make_admin("beto")
        self.assertEqual(self.decide("avistamiento", sighting, "bloquear").status_code, 409)
        self.assertEqual(self.db.query(models.Avistamiento).count(), 2)


class PointsAndShopTest(CommunityTestCase):
    def test_patitas_go_down_with_the_deleted_sighting(self):
        caught = self.catch(self.ana, **DOG).json()
        self.assertGreater(self.player("ana").puntos_logros, 0)
        path = f"/avistamientos/{caught['avistamiento']['id_avistamiento']}"
        self.assertEqual(self.client.delete(path, headers=self.ana).status_code, 200)
        ana = self.player("ana")
        self.assertEqual((ana.puntos_logros, ana.puntos_totales, len(ana.logros_rel)), (0, 0, 0))
        self.assertEqual(self.files(), set())

    def test_changing_the_breed_does_not_collect_achievements(self):
        animal = self.catch(self.ana, **{**DOG, "raza": "husky"}).json()["animal"]["id_animal"]
        for breed in ("pug", "golden", "labrador", None):
            body = {"especie": "Perro", "color_principal": "Gris", "raza": breed}
            self.assertEqual(self.client.put(f"/animales/{animal}", headers=self.ana, json=body).status_code, 200)
            self.client.get("/usuarios/me/logros", headers=self.ana)
        self.assertEqual({row.clave_logro for row in self.player("ana").logros_rel}, {"first_steps"})

    def give(self, points):
        self.player("ana").puntos_logros = points
        self.db.commit()

    def buy(self, item):
        return self.client.post(f"/tienda/{item}/comprar", headers=self.ana)

    def test_buying_and_equipping(self):
        self.give(40)
        self.assertEqual(self.buy("frame-gold").status_code, 409)
        self.assertEqual(self.buy("nada").status_code, 404)
        shop = self.buy("shop-ginger").json()
        self.assertEqual((shop["patitas"], shop["avatar"]), (20, "shop-ginger"))
        self.assertEqual(self.buy("shop-ginger").status_code, 409)
        self.assertEqual(self.buy("frame-leaf").json()["patitas"], 5)
        me = self.client.get("/usuarios/me", headers=self.ana).json()
        self.assertEqual((me["patitas"], me["avatar"], me["marco"]), (5, "shop-ginger", "frame-leaf"))

        def equip(kind, item):
            return self.client.put("/usuarios/me/apariencia", headers=self.ana, json={"tipo": kind, "articulo": item})

        self.assertEqual(equip("avatar", "shop-ghost").status_code, 409)
        self.assertEqual(equip("avatar", "frame-leaf").status_code, 409)
        self.assertIsNone(equip("avatar", None).json()["avatar"])
        self.assertEqual(equip("avatar", "shop-ginger").json()["avatar"], "shop-ginger")

    def test_parallel_purchases_cannot_overspend(self):
        self.give(55)
        with ThreadPoolExecutor(8) as pool:
            codes = list(pool.map(lambda item: self.buy(item).status_code, ["shop-ginger", "shop-midnight", "frame-leaf", "frame-neon"] * 2))
        ana = self.player("ana")
        bought = self.db.query(models.Compra).filter_by(id_usuario=ana.id_usuario).all()
        self.assertEqual(codes.count(200), len(bought))
        self.assertEqual(sum(row.precio for row in bought), ana.patitas_gastadas)
        self.assertLessEqual(ana.patitas_gastadas, 55)

    def test_balance_never_shows_below_zero(self):
        self.give(20)
        self.buy("shop-ginger")
        self.give(5)
        self.assertEqual(self.client.get("/tienda", headers=self.ana).json()["patitas"], 0)
        self.assertEqual(self.buy("frame-leaf").status_code, 409)

    def test_levels(self):
        self.assertEqual([level_for(points) for points in (0, 9, 10, 50, 349, 350, 6999, 7000, 99999)], [1, 1, 2, 3, 4, 5, 9, 10, 10])

    def test_startup_moves_players_to_the_new_curve(self):
        for level in self.db.query(models.Nivel).filter(models.Nivel.nivel > 5):
            self.db.delete(level)
        self.db.get(models.Nivel, 5).puntos_requeridos = 500
        ana = self.player("ana")
        ana.puntos_totales, ana.nivel_actual = 800, 5
        self.db.commit()
        with mock.patch.object(main, "SessionLocal", self.Session):
            main.seed_niveles()
        self.assertEqual(self.player("ana").nivel_actual, 6)
        self.assertEqual(self.db.query(models.Nivel).count(), 10)


class PublicCopyTest(CommunityTestCase):
    def test_administrators_are_kept_out_of_a_copy_strangers_can_reach(self):
        user = self.db.query(models.Usuario).filter_by(username="ana").one()
        user.is_admin, user.password = True, security.obtener_password_hasheado("una-clave-larga")
        self.db.commit()
        login = lambda password="una-clave-larga": self.client.post("/login", data={"username": "ana@example.com", "password": password})
        self.assertEqual(login().status_code, 200)
        with mock.patch.object(config, "ALLOW_ADMINS", False):
            self.assertEqual((login().status_code, login().json()), (401, login("otra").json()))
            self.assertEqual(self.client.get("/usuarios/me", headers=self.ana).status_code, 401)
            self.assertEqual(self.client.get("/usuarios/me", headers=self.beto).status_code, 200)


del GameTestCase, CommunityTestCase


if __name__ == "__main__":
    unittest.main()
