// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { PawTrackContext } from "../context/usePawTrack";
import { api } from "../services/api";
import { mapAnimal } from "../utils/dataMappers";
import EditAnimal from "./EditAnimal";
import Moderation from "./Moderation";
import Notifications from "./Notifications";
import Settings from "./Settings";

const position = vi.hoisted(() => ({ value: { latitude: "", longitude: "" } }));
vi.mock("../hooks/useGeolocation", () => ({ useGeolocation: () => ({ coordinates: position.value, locate: vi.fn(), locating: false, locationError: "" }) }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); position.value = { latitude: "", longitude: "" }; });

const raw = { id_animal: "luna", nombre: "Luna", especie: "Perro", raza: "husky", color_principal: "Gris", total_avistamientos: 1,
  ultima_latitud: 4.71, ultima_longitud: -74.07, fecha_ultimo_avistamiento: new Date().toISOString(), es_descubridor: true };
function mount(page, context = {}, path = "/") {
  return render(<PawTrackContext.Provider value={{ animals: [], loadAnimals: vi.fn(), loadAnimalsNear: vi.fn(), loadCurrentUser: vi.fn(), loadAchievements: vi.fn(), ...context }}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/" element={page} /><Route path="/animals/:animalId/edit" element={page} /><Route path="/animals/:animalId" element={<p>Ficha</p>} /></Routes></MemoryRouter>
  </PawTrackContext.Provider>);
}

it("lists what happened to the player, and only other people's recent finds nearby", async () => {
  position.value = { latitude: "4.711", longitude: "-74.07" };
  const old = new Date(Date.now() - 9 * 86400000).toISOString();
  const other = { ...raw, es_descubridor: false };
  vi.spyOn(api, "getActivity").mockResolvedValue([
    { tipo: "confirmacion", fecha: new Date().toISOString(), animal: raw, xp: 1 },
    { tipo: "avistamiento", fecha: new Date().toISOString(), animal: raw },
    { tipo: "logro", fecha: new Date().toISOString(), clave: "first_steps", titulo: "Primeros pasos", rareza: "common", patitas: 5 },
  ]);
  mount(<Notifications />, { animals: [raw, { ...other, id_animal: "a", nombre: "Cerca" }, { ...other, id_animal: "b", nombre: "Viejo", fecha_ultimo_avistamiento: old },
    { ...other, id_animal: "c", nombre: "Lejos", ultima_latitud: 5 }].map(mapAnimal) });
  await screen.findByText("Alguien confirmó tu avistamiento de Luna");
  expect(screen.getByText("+1 XP")).toBeTruthy();
  expect(screen.getByText("Otro jugador vio a Luna")).toBeTruthy();
  expect(screen.getByText("Desbloqueaste el logro Primeros pasos")).toBeTruthy();
  expect(screen.getByText("Cerca", { selector: ".discovery-copy strong" })).toBeTruthy();
  for (const name of ["Viejo", "Lejos"]) expect(screen.queryByText(name)).toBeNull();
});

it("explains an empty activity list and can retry after an error", async () => {
  vi.spyOn(api, "getActivity").mockRejectedValueOnce(new Error("Sin red")).mockResolvedValue([]);
  mount(<Notifications />);
  await screen.findByText("Sin red");
  await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
  await screen.findByText(/Aquí verás tus logros/);
});

it("lets the discoverer correct the animal", async () => {
  const save = vi.spyOn(api, "updateAnimal").mockResolvedValue({});
  const loadAnimals = vi.fn();
  mount(<EditAnimal />, { loadAnimals, loadAnimalDetail: vi.fn().mockResolvedValue(mapAnimal(raw)) }, "/animals/luna/edit");
  const color = await screen.findByLabelText("Color principal");
  expect(screen.getByRole("radio", { name: "Husky" }).checked).toBe(true);
  await userEvent.clear(color);
  await userEvent.click(screen.getByRole("button", { name: "Guardar cambios" }));
  expect(screen.getByRole("alert").textContent).toContain("color");
  await userEvent.type(color, "Blanco");
  await userEvent.click(screen.getByRole("radio", { name: "Gato" }));
  await userEvent.click(screen.getByRole("button", { name: "Guardar cambios" }));
  await screen.findByText("Ficha");
  expect(save).toHaveBeenCalledExactlyOnceWith("luna", { color_principal: "Blanco", especie: "Gato", nombre: "Luna", raza: null });
  expect(loadAnimals).toHaveBeenCalled();
});

it("does not show the form to other players", async () => {
  mount(<EditAnimal />, { loadAnimalDetail: vi.fn().mockResolvedValue(mapAnimal({ ...raw, es_descubridor: false })) }, "/animals/luna/edit");
  await screen.findByText("Solo quien descubrió a este animal puede editarlo.");
  expect(screen.queryByLabelText("Color principal")).toBeNull();
});

it("shows server details to administrators only", async () => {
  const health = vi.spyOn(api, "health").mockResolvedValue({ environment: "staging", version: "unknown" });
  vi.spyOn(api, "listReports").mockResolvedValue([]);
  vi.spyOn(api, "listBlocked").mockResolvedValue([]);
  mount(<Settings />, { currentUser: { username: "ana" } });
  expect(health).not.toHaveBeenCalled();
  expect(screen.queryByText("Ambiente")).toBeNull();
  cleanup();
  mount(<Moderation />);
  await waitFor(() => expect(screen.getByText("staging")).toBeTruthy());
});
