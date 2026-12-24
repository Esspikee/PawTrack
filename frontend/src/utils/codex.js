import { BREEDS, CAT_BREEDS, DOG_BREEDS } from "../data/breeds";
import { parseBackendDate } from "./dataMappers";

export function normalizeCodexText(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

const time = (sighting) => parseBackendDate(sighting.createdAt).getTime();

// One card per animal the player has caught, most recent first. `sightings` are
// the player's own; the photo on the card is always one they took.
export function buildCaughtAnimals({ animals = [], sightings = [] } = {}) {
  const byId = new Map(animals.map((animal) => [animal.id, animal]));
  const groups = new Map();
  for (const sighting of sightings) {
    const animal = byId.get(sighting.animalId);
    if (!animal) continue;
    if (!groups.has(animal.id)) groups.set(animal.id, { animal, id: animal.id, sightings: [] });
    groups.get(animal.id).sightings.push(sighting);
  }
  return [...groups.values()].map((entry) => {
    const ordered = entry.sightings.sort((a, b) => time(a) - time(b));
    return { ...entry, photoUrl: ordered.findLast((item) => item.photoUrl)?.photoUrl ?? null, sightings: ordered };
  }).sort((a, b) => time(b.sightings.at(-1)) - time(a.sightings.at(-1)));
}

export function buildBreedEntries({ breedList = [], caught = [] } = {}) {
  return breedList.map((breed) => {
    const matches = caught.filter((entry) => entry.animal.breedId === breed.id).flatMap((entry) => entry.sightings);
    const base = { animalType: breed.animalType, breed, discovered: matches.length > 0, id: breed.id };
    if (!matches.length) return base;
    matches.sort((a, b) => time(a) - time(b));
    const first = matches[0];
    const recent = matches.at(-1);
    return {
      ...base,
      firstPhotoUrl: matches.find((item) => item.photoUrl)?.photoUrl ?? null,
      firstSightingAt: first.createdAt,
      recentDescription: recent.description,
      totalSightings: matches.length,
    };
  });
}

export function getProgress(entries) {
  const discovered = entries.filter((entry) => entry.discovered).length;
  const total = entries.length;
  return {
    discovered,
    percent: total > 0 ? Math.round((discovered / total) * 100) : 0,
    total,
  };
}

export function buildCodex({ animals = [], sightings = [] } = {}) {
  const caught = buildCaughtAnimals({ animals, sightings });
  const dogs = buildBreedEntries({ breedList: DOG_BREEDS, caught });
  const cats = buildBreedEntries({ breedList: CAT_BREEDS, caught });
  const all = [...dogs, ...cats];

  return {
    all,
    cats,
    caught,
    dogs,
    overallProgress: getProgress(all),
    progressByType: {
      cat: getProgress(cats),
      dog: getProgress(dogs),
    },
  };
}

export function getBreedListByCategory(category) {
  if (category === "dogs") return DOG_BREEDS;
  if (category === "cats") return CAT_BREEDS;
  return [];
}

export function getBreedByCategoryAndId(category, breedId) {
  return getBreedListByCategory(category).find((breed) => breed.id === breedId) ?? null;
}

export function getEntriesByCategory(codex, category) {
  if (category === "dogs") return codex.dogs;
  if (category === "cats") return codex.cats;
  return [];
}

export function getCategoryCopy(category) {
  if (category === "dogs") {
    return {
      animalTypeLabel: "Perro",
      label: "Perros",
      title: "Perros",
    };
  }

  return {
    animalTypeLabel: "Gato",
    label: "Gatos",
    title: "Gatos",
  };
}

export function findBreedEntry(codex, category, breedId) {
  return getEntriesByCategory(codex, category).find((entry) => entry.id === breedId) ?? null;
}

export { BREEDS, CAT_BREEDS, DOG_BREEDS };
