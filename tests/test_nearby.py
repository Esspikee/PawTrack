"""The animal list stays small however many animals the game has."""
from datetime import datetime, timedelta, timezone
import unittest

from sqlalchemy import event

import models
from test_catch import DOG, GameTestCase, HERE


class NearbyAnimalsTest(GameTestCase):
    def add(self, count, latitude, longitude, name):
        discoverer = self.db.query(models.Usuario).filter_by(username="beto").one().id_usuario
        now = datetime.now(timezone.utc)
        for index in range(count):
            seen = now - timedelta(minutes=index)
            animal = models.Animal(id_descubridor=discoverer, nombre=name, especie="Perro", color_principal="Gris", fecha_primer_avistamiento=seen,
                fecha_ultimo_avistamiento=seen, ultima_latitud=latitude + index * 0.01, ultima_longitud=longitude)
            animal.avistamientos.append(models.Avistamiento(id_usuario=discoverer, latitud=latitude, longitud=longitude, descripcion="", fecha_creacion=seen))
            self.db.add(animal)
        self.db.commit()

    def names(self, **params):
        response = self.client.get("/animales/", headers=self.ana, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return [item["nombre"] for item in response.json()]

    def test_closest_first_and_limited(self):
        self.add(3, 40.4, -3.7, "Madrid")
        self.add(25, 4.72, -74.07, "Bogota")
        here = {"latitud": 4.71, "longitud": -74.07}
        self.assertEqual(self.names(**here, limite=5), ["Bogota"] * 5)
        self.assertNotIn("Madrid", self.names(**here))
        self.assertEqual(self.names(latitud=40.4, longitud=-3.7)[:3], ["Madrid"] * 3)
        self.assertEqual(len(self.names(limite=10)), 10)
        self.assertEqual(self.client.get("/animales/?latitud=95&longitud=0", headers=self.ana).status_code, 422)

    def test_far_animals_still_appear_when_there_are_few(self):
        self.add(2, 40.4, -3.7, "Madrid")
        self.assertEqual(self.names(latitud=4.71, longitud=179.9), ["Madrid"] * 2)

    def test_my_animals_are_only_mine_and_the_confirmations_are_right(self):
        self.add(2, 4.71, -74.07, "Ajeno")
        sighting = self.catch(self.ana, **DOG).json()["avistamiento"]["id_avistamiento"]
        self.client.post(f"/avistamientos/{sighting}/confirmar", headers=self.beto, json=HERE)
        mine = self.client.get("/usuarios/me/animales", headers=self.ana).json()
        self.assertEqual([(item["nombre"], item["cantidad_confirmaciones"]) for item in mine], [("Luna", 1)])
        self.assertEqual(self.client.get("/usuarios/me/animales").status_code, 401)

    def test_a_longer_list_needs_no_more_database_questions(self):
        asked = []
        event.listen(self.engine, "before_cursor_execute", lambda *args: asked.append(args[2]))
        self.add(2, 4.71, -74.07, "A")
        counts = []
        for _ in range(2):
            asked.clear()
            self.names(latitud=4.71, longitud=-74.07)
            counts.append(len(asked))
            self.add(40, 4.71, -74.07, "B")
        self.assertLessEqual(counts[1], counts[0])


if __name__ == "__main__":
    unittest.main()
