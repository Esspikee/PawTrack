import { describe, expect, it } from "vitest";
import { DOG_BREEDS } from "../data/breeds";
import { buildBreedEntries, buildCaughtAnimals, buildCodex, normalizeCodexText } from "./codex";

const animals = [
  { breedId: "husky", id: "nube", name: "Nube", photoUrl: "/uploads/someone-else.jpg", species: "Perro" },
  { breedId: null, customName: "Pug", description: "No es un husky", id: "sol", name: "Pug", species: "Perro" },
  { breedId: "labrador", id: "never-caught", name: "Rex", species: "Perro" },
];
const sightings = [
  { animalId: "nube", createdAt: "2026-07-02T10:00:00Z", description: "Second route", photoUrl: null },
  { animalId: "nube", createdAt: "2026-07-01T10:00:00Z", description: "Near the park", photoUrl: "/uploads/first.jpg" },
  { animalId: "sol", createdAt: "2026-07-03T10:00:00Z", description: "", photoUrl: "/uploads/sol.jpg" },
  { animalId: "deleted", createdAt: "2026-07-04T10:00:00Z", photoUrl: null },
];

describe("codex discovery engine", () => {
  it("builds an empty initial codex before sightings load", () => {
    const codex = buildCodex();
    expect(codex.overallProgress).toMatchObject({ discovered: 0, total: 22 });
    expect(codex.dogs).toHaveLength(11);
    expect(codex.cats).toHaveLength(11);
    expect(codex.caught).toEqual([]);
  });

  it("normalizes accented breed text for searching", () => {
    expect(normalizeCodexText("Pastor Alemán")).toBe("pastor aleman");
    expect(normalizeCodexText("Siamés")).toBe("siames");
  });

  it("makes one card per caught animal, newest first, with the player's own photo", () => {
    const caught = buildCaughtAnimals({ animals, sightings });
    expect(caught.map((entry) => entry.id)).toEqual(["sol", "nube"]);
    expect(caught[1].photoUrl).toBe("/uploads/first.jpg");
    expect(caught[1].sightings).toHaveLength(2);
  });

  it("discovers a breed only from the breed chosen for a caught animal, never from words", () => {
    const entries = buildBreedEntries({ breedList: DOG_BREEDS, caught: buildCaughtAnimals({ animals, sightings }) });
    const find = (id) => entries.find((entry) => entry.id === id);
    expect(find("husky")).toMatchObject({
      discovered: true, firstPhotoUrl: "/uploads/first.jpg", firstSightingAt: "2026-07-01T10:00:00Z",
      recentDescription: "Second route", totalSightings: 2,
    });
    expect(find("pug").discovered).toBe(false);
    expect(find("labrador").discovered).toBe(false);
  });

  it("builds dynamic category and overall progress", () => {
    const codex = buildCodex({ animals, sightings });
    expect(codex.progressByType.dog).toMatchObject({ discovered: 1, total: 11 });
    expect(codex.progressByType.cat).toMatchObject({ discovered: 0, total: 11 });
    expect(codex.overallProgress).toMatchObject({ discovered: 1, total: 22 });
  });
});
