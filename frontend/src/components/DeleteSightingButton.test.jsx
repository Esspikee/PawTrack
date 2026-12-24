// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { PawTrackContext } from "../context/usePawTrack";
import { api } from "../services/api";
import DeleteSightingButton from "./DeleteSightingButton";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
function mount(isMine = true, currentUser = { id: "me" }) {
  const onDeleted = vi.fn();
  render(<PawTrackContext.Provider value={{ currentUser,
    loadAnimals: vi.fn().mockResolvedValue([]), loadCurrentUser: vi.fn().mockRejectedValue(new Error("offline")),
    loadAchievements: vi.fn().mockResolvedValue([]) }}>
    <DeleteSightingButton sighting={{ id: "s", isMine }} onDeleted={onDeleted} />
  </PawTrackContext.Provider>);
  return onDeleted;
}
it.each([[true, null], [false, { id: "me" }]])("hides deletion when mine=%s and user=%o", (isMine, user) => {
  mount(isMine, user);
  expect(screen.queryByRole("button")).toBeNull();
});
it("requires confirmation", async () => {
  vi.spyOn(window, "confirm").mockReturnValue(false);
  const remove = vi.spyOn(api, "deleteSighting");
  mount();
  await userEvent.click(screen.getByRole("button"));
  expect(remove).not.toHaveBeenCalled();
});
it("keeps successful deletion successful when profile refresh fails", async () => {
  vi.spyOn(window, "confirm").mockReturnValue(true);
  vi.spyOn(api, "deleteSighting").mockResolvedValue({ animal_eliminado: true });
  const onDeleted = mount();
  await userEvent.click(screen.getByRole("button"));
  await waitFor(() => expect(onDeleted).toHaveBeenCalledOnce());
  expect(screen.queryByRole("alert")).toBeNull();
});
it("keeps the sighting visible when deletion fails", async () => {
  vi.spyOn(window, "confirm").mockReturnValue(true);
  vi.spyOn(api, "deleteSighting").mockRejectedValue(new Error("Sin permisos"));
  const onDeleted = mount();
  await userEvent.click(screen.getByRole("button"));
  await screen.findByText("Sin permisos");
  expect(onDeleted).not.toHaveBeenCalled();
});

it("shows deletion controls for an administrator viewing another author", () => {
  render(<PawTrackContext.Provider value={{ currentUser: { id: "admin", isAdmin: true } }}><DeleteSightingButton sighting={{ id: "s", isMine: false }} /></PawTrackContext.Provider>);
  expect(screen.getByRole("button")).toBeTruthy();
});
