"""The activity list and editing an animal."""
import unittest

import models
from test_catch import DOG, GameTestCase, HERE


class ActivityTest(GameTestCase):
    def activity(self, who):
        response = self.client.get("/usuarios/me/actividad", headers=who)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_shows_what_others_did_with_my_animals_and_my_achievements(self):
        first = self.catch(self.ana, **DOG).json()
        animal, sighting = first["animal"]["id_animal"], first["avistamiento"]["id_avistamiento"]
        self.assertEqual({item["tipo"] for item in self.activity(self.ana)}, {"logro"})
        self.assertEqual(self.activity(self.beto), [])
        self.client.post(f"/avistamientos/{sighting}/confirmar", headers=self.beto, json=HERE)
        self.assertEqual(self.catch(self.beto, id_animal=animal).status_code, 200)

        items = self.activity(self.ana)
        self.assertEqual([item["tipo"] for item in items[:2]], ["avistamiento", "confirmacion"])
        self.assertEqual((items[1]["xp"], items[1]["animal"]["nombre"]), (1, "Luna"))
        self.assertNotIn("beto", str(items))
        self.assertNotIn("latitud", str(items))
        self.assertEqual(items, sorted(items, key=lambda item: item["fecha"], reverse=True))
        # Ana saw Luna first, so that is not news for Beto.
        self.assertEqual({item["tipo"] for item in self.activity(self.beto)}, {"logro"})

    def test_needs_a_session(self):
        self.assertEqual(self.client.get("/usuarios/me/actividad").status_code, 401)


class EditAnimalTest(GameTestCase):
    def test_only_the_discoverer_edits_and_the_photo_stays(self):
        animal = self.catch(self.ana, **DOG).json()["animal"]
        url = f"/animales/{animal['id_animal']}"
        change = {"nombre": "  ", "especie": "Gato", "color_principal": " Negro ", "raza": "siames"}
        self.assertEqual(self.client.put(url, headers=self.beto, json=change).status_code, 403)
        self.assertEqual(self.client.put(url, headers=self.ana, json={**change, "raza": "husky"}).status_code, 422)
        self.assertEqual(self.client.put(url, headers=self.ana, json={**change, "color_principal": "  "}).status_code, 422)
        edited = self.client.put(url, headers=self.ana, json=change)
        self.assertEqual(edited.status_code, 200, edited.text)
        body = edited.json()
        self.assertEqual((body["nombre"], body["color_principal"], body["raza"]), (None, "Negro", "siames"))
        self.assertEqual(body["foto_principal"], animal["foto_principal"])
        self.assertEqual(self.db.query(models.Animal).one().especie.value, "Gato")


del GameTestCase

if __name__ == "__main__":
    unittest.main()
