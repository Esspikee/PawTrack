// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { PawTrackContext } from "../context/usePawTrack";
import { api } from "../services/api";
import AnimalHistory from "./AnimalHistory";

const locate = vi.hoisted(() => vi.fn());
vi.mock("../hooks/useGeolocation", () => ({ useGeolocation: () => ({ locate, locationError: "" }) }));

function mountHistory(context, initial = "/animals/a/history") {
  return render(<PawTrackContext.Provider value={context}>
    <MemoryRouter initialEntries={[initial]}>
      <Link to="/animals/b/history">Open another animal</Link>
      <Routes><Route path="/animals/:animalId/history" element={<AnimalHistory />} /></Routes>
    </MemoryRouter>
  </PawTrackContext.Provider>);
}
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("animal history recovery", () => {
  it("clears an earlier load error when another animal loads successfully", async () => {
    const loadAnimalDetail = vi.fn().mockRejectedValueOnce(new Error("Animal unavailable"))
      .mockResolvedValue({ id: "b", name: "Luna" });
    mountHistory({ loadAnimalDetail, loadHistory: vi.fn().mockResolvedValue([]) });
    await screen.findByText("Animal unavailable");
    await userEvent.click(screen.getByText("Open another animal"));
    await screen.findByText("Luna");
    expect(screen.queryByText("Animal unavailable")).toBeNull();
  });

  it("refreshes catalog confirmation counts and preserves a successful confirmation if profile refresh fails", async () => {
    const confirm = vi.spyOn(api, "confirmSighting").mockResolvedValue({});
    locate.mockResolvedValueOnce(null).mockResolvedValue({ latitude: "4.7", longitude: "-74", accuracy: 12 });
    const loadAnimals = vi.fn().mockResolvedValue([]);
    const loadCurrentUser = vi.fn().mockRejectedValue(new Error("Profile unavailable"));
    mountHistory({ currentUser: { id: "me" }, loadAnimals, loadCurrentUser,
      loadAnimalDetail: vi.fn().mockResolvedValue({ id: "a", name: "Luna" }),
      loadHistory: vi.fn().mockResolvedValue([{ id: "s", isMine: false, confirmedByMe: false, confirmations: 0, description: "At the park" }]),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Confirmar" }));
    // Without a location nothing is sent, and the button stays.
    expect(confirm).not.toHaveBeenCalled();
    await userEvent.click(await screen.findByRole("button", { name: "Confirmar" }));
    await screen.findByRole("button", { name: "Retirar" });
    expect(confirm).toHaveBeenCalledWith("s", { latitud: 4.7, longitud: -74, precision_m: 12 });
    await waitFor(() => expect(loadAnimals).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
