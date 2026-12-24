// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { PawTrackContext } from "../context/usePawTrack";
import { api } from "../services/api";
import { mapCatch } from "../utils/dataMappers";
import Catch from "./Catch";

vi.mock("../utils/image", () => ({ compressImage: async (file) => file }));
const locate = vi.hoisted(() => vi.fn());
vi.mock("../hooks/useGeolocation", () => ({ useGeolocation: () => ({
  accuracy: 10, coordinates: { latitude: "4.7", longitude: "-74" }, locate, locating: false, locationError: "",
}) }));

const luna = { id: "luna", name: "Luna", customName: "Luna", species: "Perro", breed: "Husky", color: "Gris", latitude: 4.703, longitude: -74 };
const far = { ...luna, id: "far", name: "Lejano", customName: "Lejano", latitude: 5 };
const saved = mapCatch({
  animal: { id_animal: "new", nombre: "Michi", especie: "Gato", raza: "siames", color_principal: "Crema" },
  avistamiento: { id_avistamiento: "s", id_animal: "new", foto_url: "/uploads/a.jpg" },
  es_animal_nuevo: true, raza_nueva: true, raza_rara: true, xp_ganado: 5, puntos_totales: 10, nivel_actual: 2, subio_nivel: true,
  logros_nuevos: [{ clave: "first", titulo: "Primer encuentro", descripcion: "", patitas: 5, objetivo: 1, progreso: 1, completado: true }],
});
const photo = () => new File(["jpg"], "cat.jpg", { type: "image/jpeg" });

const loadAnimalsNear = vi.fn();
function mount({ animals = [], loadAnimalDetail = vi.fn().mockRejectedValue(new Error("404")), catchAnimal = vi.fn().mockResolvedValue(saved), currentUser, locale = "es", path = "/catch" } = {}) {
  const view = render(<PawTrackContext.Provider value={{ animals, catchAnimal, currentUser, loadAnimalDetail, loadAnimalsNear, locale }}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/catch/:animalId?" element={<Catch />} /></Routes></MemoryRouter>
  </PawTrackContext.Provider>);
  return { ...view, catchAnimal };
}
async function choosePhoto(container) {
  await waitFor(() => expect(container.querySelector('input[type="file"]')).toBeTruthy());
  await userEvent.upload(container.querySelector('input[type="file"]'), photo());
}

describe("catching an animal", () => {
  beforeEach(() => {
    window.localStorage.clear();
    locate.mockReset().mockResolvedValue({ accuracy: 10, latitude: "4.7", longitude: "-74" });
    vi.spyOn(api, "getCatchRules").mockResolvedValue({ permite_archivos: true, precision_maxima_m: 150, radio_m: 300 });
    vi.spyOn(api, "uploadImage").mockResolvedValue({ url: "/uploads/a.jpg" });
    vi.stubGlobal("URL", class extends URL {
      static createObjectURL() { return "blob:preview"; }
      static revokeObjectURL() {}
    });
    window.scrollTo = vi.fn();
  });
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it("does not offer a file picker on a computer unless the server allows it", async () => {
    api.getCatchRules.mockResolvedValue({ permite_archivos: false, precision_maxima_m: 150, radio_m: 300 });
    const { container } = mount();
    await waitFor(() => expect(api.getCatchRules).toHaveBeenCalled());
    expect(screen.getByText(/No encontramos una cámara/)).toBeTruthy();
    expect(container.querySelector('input[type="file"]')).toBeNull();
  });

  it("keeps a half-finished catch for the same player and forgets it once caught", async () => {
    const ana = { id: "ana" };
    const first = mount({ currentUser: ana });
    await choosePhoto(first.container);
    await userEvent.click(await screen.findByRole("radio", { name: "Gato" }));
    await userEvent.type(screen.getByLabelText("Color principal"), "Crema");
    first.unmount();

    const stranger = mount({ currentUser: { id: "beto" } });
    expect(screen.queryByLabelText("Color principal")).toBeNull();
    stranger.unmount();
    // Beto typed nothing, so Ana's copy is still there.

    const back = mount({ currentUser: ana });
    await screen.findByText("Recuperamos tu captura sin terminar.");
    expect(screen.getByLabelText("Color principal").value).toBe("Crema");
    await userEvent.click(screen.getByRole("button", { name: "Capturar" }));
    await screen.findByText("¡Nuevo descubrimiento!");
    expect(back.catchAnimal.mock.calls[0][0]).toMatchObject({ color_principal: "Crema", foto_url: "/uploads/a.jpg", latitud: 4.7 });
    back.unmount();
    mount({ currentUser: ana });
    expect(screen.queryByText("Recuperamos tu captura sin terminar.")).toBeNull();
  });

  it("asks for a new photo when the saved one is too old, but keeps the text", async () => {
    window.localStorage.setItem("pawtrack-catch-draft", JSON.stringify({ userId: "ana", animalId: null, savedAt: Date.now(), who: "",
      form: { species: "Gato", color: "Crema" }, photo: { url: "/uploads/old.jpg", takenAt: Date.now() - 11 * 60000 }, place: null }));
    const { container } = mount({ currentUser: { id: "ana" } });
    expect(screen.getByText(/Toma otra foto para terminar/)).toBeTruthy();
    await choosePhoto(container);
    expect((await screen.findByLabelText("Color principal")).value).toBe("Crema");
  });

  it("catches a new animal with the photo, the place and the chosen breed, then shows the result card", async () => {
    const { container, catchAnimal } = mount({ animals: [far] });
    await choosePhoto(container);
    // Nothing nearby, so it starts as a new animal.
    await userEvent.click(await screen.findByRole("radio", { name: "Gato" }));
    await userEvent.click(screen.getByRole("radio", { name: "Siamés" }));
    await userEvent.type(screen.getByLabelText("Color principal"), "Crema");
    await userEvent.click(screen.getByRole("button", { name: "Capturar" }));
    expect(locate).toHaveBeenCalledWith({ fresh: true });
    expect(catchAnimal).toHaveBeenCalledWith({
      color_principal: "Crema", descripcion: null, especie: "Gato", foto_url: "/uploads/a.jpg",
      latitud: 4.7, longitud: -74, nombre: null, precision_m: 10, raza: "siames", zona_horaria: expect.any(String),
    });
    await screen.findByText("¡Nuevo descubrimiento!");
    expect(screen.getByText("+5 XP")).toBeTruthy();
    expect(screen.getByText("Raza nueva en tu colección")).toBeTruthy();
    expect(screen.getByText("¡Subiste al nivel 2: Explorador!")).toBeTruthy();
    expect(screen.getByText("Primer encuentro")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ver mi colección" }).getAttribute("href")).toBe("/codex/animals");
    await userEvent.click(screen.getByRole("button", { name: "Capturar otro" }));
    expect(screen.queryByText("¡Nuevo descubrimiento!")).toBeNull();
  });

  it("loads the animal in the address when it is not among the closest ones", async () => {
    const loadAnimalDetail = vi.fn().mockResolvedValue(luna);
    const { container } = mount({ animals: [], loadAnimalDetail, path: "/catch/luna" });
    await waitFor(() => expect(loadAnimalDetail).toHaveBeenCalledWith("luna"));
    await choosePhoto(container);
    await waitFor(() => expect(container.querySelector('input[value="luna"]').checked).toBe(true));
    expect(loadAnimalsNear).toHaveBeenCalledWith(expect.objectContaining({ latitude: "4.7" }));
  });

  it("lists only animals seen nearby and asks who it is", async () => {
    const { container, catchAnimal } = mount({ animals: [luna, far] });
    await choosePhoto(container);
    await screen.findByRole("radio", { name: /Luna/ });
    expect(screen.queryByRole("radio", { name: /Lejano/ })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Capturar" }));
    expect(catchAnimal).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toContain("Elige qué animal viste");
    await userEvent.click(screen.getByRole("radio", { name: /Luna/ }));
    await userEvent.click(screen.getByRole("button", { name: "Capturar" }));
    expect(catchAnimal).toHaveBeenCalledWith(expect.objectContaining({ id_animal: "luna", foto_url: "/uploads/a.jpg" }));
  });

  it("starts from the chosen animal and clears a breed when the species changes", async () => {
    const { container } = mount({ animals: [luna], path: "/catch/luna", locale: "en" });
    await choosePhoto(container);
    expect((await screen.findByRole("radio", { name: /Luna/ })).checked).toBe(true);
    await userEvent.click(screen.getByRole("radio", { name: /new animal/ }));
    await userEvent.click(screen.getByRole("radio", { name: "Dog" }));
    await userEvent.click(screen.getByRole("radio", { name: "Pug" }));
    await userEvent.click(screen.getByRole("radio", { name: "Cat" }));
    expect(screen.getByRole("radio", { name: "Not sure" }).checked).toBe(true);
  });

  it.each([[null, /Necesitamos tu ubicación/], [{ accuracy: 900, latitude: "4.7", longitude: "-74" }, /no es lo bastante precisa/]])("blocks the catch without a usable location", async (position, message) => {
    locate.mockResolvedValue(position);
    const { container } = mount();
    await choosePhoto(container);
    await screen.findByText(message);
    expect(screen.getByRole("button", { name: "Capturar" }).disabled).toBe(true);
    locate.mockResolvedValue({ accuracy: 10, latitude: "4.7", longitude: "-74" });
    await userEvent.click(screen.getByRole("button", { name: "Localizar" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Capturar" }).disabled).toBe(false));
  });

  it("retries a failed upload and keeps the form after a rejected catch", async () => {
    api.uploadImage.mockRejectedValueOnce(new Error("Connection lost"));
    const catchAnimal = vi.fn().mockRejectedValue(new Error("Espera unos segundos antes de otra captura."));
    const { container } = mount({ catchAnimal });
    await choosePhoto(container);
    await screen.findByText("Connection lost");
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    await userEvent.click(await screen.findByRole("radio", { name: "Perro" }));
    await userEvent.type(screen.getByLabelText("Color principal"), "Negro");
    await userEvent.click(screen.getByRole("button", { name: "Capturar" }));
    await screen.findByText("Espera unos segundos antes de otra captura.");
    expect(screen.getByLabelText("Color principal").value).toBe("Negro");
  });
});

describe("live camera", () => {
  const track = { stop: vi.fn() };
  afterEach(() => { cleanup(); vi.restoreAllMocks(); track.stop.mockClear(); delete navigator.mediaDevices; });

  it("asks for the rear camera and turns it off when leaving", async () => {
    vi.spyOn(api, "getCatchRules").mockRejectedValue(new Error("offline"));
    vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
    const getUserMedia = vi.fn().mockResolvedValue({ getTracks: () => [track] });
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
    const { unmount } = mount();
    await screen.findByRole("button", { name: "Tomar foto" });
    expect(getUserMedia.mock.calls[0][0].video.facingMode).toEqual({ ideal: "environment" });
    unmount();
    expect(track.stop).toHaveBeenCalledTimes(1);
  });

  it("explains a refused permission and lets the player try again", async () => {
    vi.spyOn(api, "getCatchRules").mockRejectedValue(new Error("offline"));
    const getUserMedia = vi.fn().mockRejectedValue(Object.assign(new Error("no"), { name: "NotAllowedError" }));
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
    mount();
    await screen.findByText(/no tiene permiso/);
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    await waitFor(() => expect(getUserMedia).toHaveBeenCalledTimes(2));
  });
});
