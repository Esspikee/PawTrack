// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import ReportButton from "../components/ReportButton";
import { PawTrackContext } from "../context/usePawTrack";
import { api } from "../services/api";
import Moderation from "./Moderation";
import Settings from "./Settings";
import Shop from "./Shop";

beforeEach(() => { vi.spyOn(window, "confirm").mockReturnValue(true); vi.spyOn(window, "alert").mockReturnValue(); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const mount = (page, context = {}) => render(<PawTrackContext.Provider value={{ loadAchievements: vi.fn(), loadAnimals: vi.fn(), loadCurrentUser: vi.fn(), ...context }}><MemoryRouter>{page}</MemoryRouter></PawTrackContext.Provider>);
const shop = (patitas, avatar, bought) => ({ patitas, avatar, marco: null, articulos: [
  { id: "shop-ginger", tipo: "avatar", precio: 20, comprado: bought }, { id: "frame-gold", tipo: "marco", precio: 120, comprado: false }] });

it("buys an item, wears it and can take it off", async () => {
  vi.spyOn(api, "getShop").mockResolvedValue(shop(30, null, false));
  const buy = vi.spyOn(api, "buyItem").mockResolvedValue(shop(10, "shop-ginger", true));
  const equip = vi.spyOn(api, "equipItem").mockResolvedValue(shop(10, null, true));
  mount(<Shop />, { currentUser: { level: 2 } });
  await screen.findByText("30 Patitas");
  expect(screen.getByText("Te faltan 90")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Comprar Gato naranja" }));
  await screen.findByText("10 Patitas");
  expect(buy).toHaveBeenCalledWith("shop-ginger");
  await userEvent.click(screen.getByRole("button", { name: "Poner Avatar de tu nivel" }));
  await waitFor(() => expect(equip).toHaveBeenCalledWith("avatar", null));
});

it("does not buy when the player says no", async () => {
  window.confirm.mockReturnValue(false);
  vi.spyOn(api, "getShop").mockResolvedValue(shop(30, null, false));
  const buy = vi.spyOn(api, "buyItem");
  mount(<Shop />);
  await userEvent.click(await screen.findByRole("button", { name: "Comprar Gato naranja" }));
  expect(buy).not.toHaveBeenCalled();
});

it("needs a reason before sending a report", async () => {
  const report = vi.spyOn(api, "report").mockResolvedValue({ mensaje: "Gracias. Un moderador lo revisará." });
  mount(<ReportButton type="animal" id="a" label="Reportar este animal" />);
  await userEvent.click(screen.getByRole("button", { name: "Reportar este animal" }));
  await userEvent.click(screen.getByRole("button", { name: "Enviar reporte" }));
  expect(screen.getByRole("alert").textContent).toBe("Elige un motivo.");
  await userEvent.click(screen.getByLabelText("Foto inapropiada"));
  await userEvent.click(screen.getByRole("button", { name: "Enviar reporte" }));
  await screen.findByRole("status");
  expect(report).toHaveBeenCalledWith({ tipo: "animal", id_objeto: "a", motivo: "foto_inapropiada", detalle: "" });
});

it("shows reports to an administrator and settles them", async () => {
  const item = { tipo: "avistamiento", id_objeto: "s", id_animal: "a", animal: "Luna", foto_url: null, descripcion: "", autor: "ana", autor_es_admin: false, total_avistamientos: 2,
    reportes: [{ motivo: "privacidad", detalle: "Se ve una cara", fecha_creacion: "2026-12-23T12:00:00Z" }] };
  vi.spyOn(api, "listReports").mockResolvedValueOnce([item]).mockResolvedValue([]);
  vi.spyOn(api, "listBlocked").mockResolvedValueOnce([]).mockResolvedValue([{ id_usuario: "u", username: "ana" }]);
  const settle = vi.spyOn(api, "settleReport").mockResolvedValue({ mensaje: "Contenido eliminado y jugador bloqueado." });
  mount(<Moderation />);
  await screen.findByText("Se ve una cara");
  await userEvent.click(screen.getByRole("button", { name: "Eliminar y bloquear a ana" }));
  await screen.findByText("No hay reportes pendientes.");
  expect(settle).toHaveBeenCalledWith("avistamiento", "s", "bloquear");
  expect(screen.getByRole("button", { name: "Desbloquear a ana" })).toBeTruthy();
});

it("deletes the account only with the right password, then signs out", async () => {
  vi.spyOn(api, "health").mockResolvedValue({});
  const remove = vi.spyOn(api, "deleteAccount").mockRejectedValueOnce(new Error("La contraseña no es correcta.")).mockResolvedValue({});
  const logout = vi.fn();
  mount(<Settings />, { currentUser: { username: "ana" }, logout });
  expect(screen.queryByRole("link", { name: "Revisar reportes" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Quiero eliminar mi cuenta" }));
  await userEvent.type(screen.getByLabelText("Escribe tu contraseña para eliminar la cuenta"), "clave");
  await userEvent.click(screen.getByRole("button", { name: "Eliminar mi cuenta para siempre" }));
  await screen.findByText("La contraseña no es correcta.");
  expect(logout).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Eliminar mi cuenta para siempre" }));
  await waitFor(() => expect(logout).toHaveBeenCalledTimes(1));
  expect(remove).toHaveBeenCalledTimes(2);
});
