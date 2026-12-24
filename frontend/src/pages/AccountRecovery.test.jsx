// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { PawTrackContext } from "../context/usePawTrack";
import { api } from "../services/api";
import Recover from "./Recover";
import Register from "./Register";
import Settings from "./Settings";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const mount = (page, context = {}) => render(<PawTrackContext.Provider value={context}><MemoryRouter>{page}</MemoryRouter></PawTrackContext.Provider>);

it("refuses short passwords and shows the recovery code once after signing up", async () => {
  const register = vi.fn().mockResolvedValue({ codigo_recuperacion: "TEST-CODE" });
  mount(<Register />, { register });
  await userEvent.type(screen.getByLabelText("Usuario"), "ana");
  await userEvent.type(screen.getByLabelText("Correo electrónico"), "ana@example.com");
  await userEvent.type(screen.getByLabelText("Contraseña"), "corta");
  await userEvent.type(screen.getByLabelText("Confirmar contraseña"), "corta");
  await userEvent.click(screen.getByRole("button", { name: "Crear cuenta" }));
  expect(screen.getByRole("alert").textContent).toContain("8 caracteres");
  expect(register).not.toHaveBeenCalled();
  await userEvent.type(screen.getByLabelText("Contraseña"), "-pero-ya-no");
  await userEvent.type(screen.getByLabelText("Confirmar contraseña"), "-pero-ya-no");
  await userEvent.click(screen.getByRole("button", { name: "Crear cuenta" }));
  await screen.findByText("TEST-CODE");
  expect(screen.getByRole("link", { name: /iniciar sesión/ }).getAttribute("href")).toBe("/login");
});

it("changes a forgotten password with the code and shows the next code", async () => {
  const recover = vi.spyOn(api, "recoverAccount").mockResolvedValue({ codigo_recuperacion: "NEXT-CODE" });
  mount(<Recover />);
  await userEvent.type(screen.getByLabelText("Correo electrónico"), "ana@example.com");
  await userEvent.type(screen.getByLabelText("Código de recuperación"), " TEST-CODE ");
  await userEvent.type(screen.getByLabelText("Contraseña nueva"), "otra-clave-larga");
  await userEvent.type(screen.getByLabelText("Confirmar contraseña"), "otra-clave-larga");
  await userEvent.click(screen.getByRole("button", { name: "Cambiar contraseña" }));
  await screen.findByText("NEXT-CODE");
  expect(recover).toHaveBeenCalledWith({ codigo: "TEST-CODE", email: "ana@example.com", password_nueva: "otra-clave-larga" });
});

it("creates a new code from settings only with the current password", async () => {
  vi.spyOn(api, "health").mockResolvedValue({});
  const renew = vi.spyOn(api, "renewRecoveryCode").mockRejectedValueOnce(new Error("La contraseña no es correcta.")).mockResolvedValue({ codigo_recuperacion: "FRESH-CODE" });
  mount(<Settings />, { currentUser: { username: "ana" } });
  await userEvent.type(screen.getByLabelText("Tu contraseña actual"), "mala");
  await userEvent.click(screen.getByRole("button", { name: "Crear código" }));
  await screen.findByText("La contraseña no es correcta.");
  await userEvent.click(screen.getByRole("button", { name: "Crear código" }));
  await screen.findByText("FRESH-CODE");
  expect(renew).toHaveBeenCalledTimes(2);
});
