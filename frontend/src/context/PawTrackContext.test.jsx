// @vitest-environment jsdom
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PawTrackProvider } from "./PawTrackContext";
import { usePawTrack } from "./usePawTrack";
import { api, clearToken, getToken, setToken } from "../services/api";

const user = { id_usuario: "user-a", username: "Ana", nivel_actual: 1, puntos_totales: 0 };
const caught = {
  animal: { id_animal: "animal-a", especie: "Gato", color_principal: "Negro" },
  avistamiento: { id_avistamiento: "sighting-a", id_animal: "animal-a" },
  logros_nuevos: [],
};
async function mountSession() {
  const hook = renderHook(usePawTrack, { wrapper: PawTrackProvider });
  await waitFor(() => expect(hook.result.current.currentUser?.id).toBe("user-a"));
  return hook;
}

describe("session and save recovery", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clearToken();
    setToken("session-a");
    vi.spyOn(api, "listAnimals").mockResolvedValue([]);
    vi.spyOn(api, "getMe").mockResolvedValue(user);
    vi.spyOn(api, "listAchievements").mockResolvedValue({ logros: [], puntos_logros: 0 });
  });
  afterEach(() => { cleanup(); clearToken(); vi.restoreAllMocks(); });

  it("returns the saved catch when a later stats refresh fails", async () => {
    vi.spyOn(api, "catchAnimal").mockResolvedValue(caught);
    const { result } = await mountSession();
    api.getMe.mockRejectedValue(new Error("Temporary profile outage"));
    await act(async () => {
      await expect(result.current.catchAnimal({})).resolves.toMatchObject({ animal: { id: "animal-a" }, sighting: { id: "sighting-a" } });
    });
    expect(api.catchAnimal).toHaveBeenCalledTimes(1);
  });

  it("asks again only after the player moves, and ignores an older answer that arrives late", async () => {
    setToken("t");
    const answers = [];
    api.listAnimals.mockImplementation(() => new Promise((resolve) => answers.push(resolve)));
    const { result } = renderHook(() => usePawTrack(), { wrapper: PawTrackProvider });
    await waitFor(() => expect(answers).toHaveLength(1));
    act(() => { result.current.loadAnimalsNear({ latitude: "", longitude: "" }); });
    act(() => { result.current.loadAnimalsNear({ latitude: "4.7110", longitude: "-74.0721" }); });
    act(() => { result.current.loadAnimalsNear({ latitude: "4.7112", longitude: "-74.0722" }); });
    expect(answers).toHaveLength(2);
    expect(api.listAnimals).toHaveBeenLastCalledWith({ latitude: "4.7110", longitude: "-74.0721" });
    await act(async () => { answers[1]([caught.animal]); });
    await act(async () => { answers[0]([]); });
    expect(result.current.animals).toHaveLength(1);
    expect(result.current.animalsLoading).toBe(false);
  });

  it("asks for animals only with a session and forgets them on logout", async () => {
    api.listAnimals.mockResolvedValue([caught.animal]);
    const { result } = await mountSession();
    await waitFor(() => expect(result.current.animals).toHaveLength(1));
    act(() => result.current.logout());
    expect(result.current.animals).toEqual([]);
    api.listAnimals.mockClear();
    await act(async () => { await result.current.loadAnimals(); });
    expect(api.listAnimals).not.toHaveBeenCalled();
  });

  it("swaps an old session for a new one before loading", async () => {
    setToken(`x.${window.btoa(JSON.stringify({ sub: "ana" }))}.y`);
    const renew = vi.spyOn(api, "renewSession").mockResolvedValue({ access_token: "session-b" });
    await mountSession();
    expect(renew).toHaveBeenCalledTimes(1);
    expect(getToken()).toBe("session-b");
  });

  it("does not restore a profile after logout while its request is pending", async () => {
    const { result } = await mountSession();
    const pending = Promise.withResolvers();
    api.getMe.mockReturnValue(pending.promise);
    let refresh;
    act(() => { refresh = result.current.loadCurrentUser(); });
    act(() => result.current.logout());
    await act(async () => { pending.resolve(user); await refresh; });
    expect(result.current.authenticated).toBe(false);
    expect(result.current.currentUser).toBeNull();
  });

  it("does not restore achievement points after logout", async () => {
    const { result } = await mountSession();
    const pending = Promise.withResolvers();
    api.listAchievements.mockReturnValue(pending.promise);
    let refresh;
    act(() => { refresh = result.current.loadAchievements(); });
    act(() => result.current.logout());
    await act(async () => { pending.resolve({ logros: [], puntos_logros: 100 }); await refresh; });
    expect(result.current.achievementPoints).toBe(0);
  });
});
