import { useEffect, useMemo, useState } from "react";
import { usePawTrack } from "../context/usePawTrack";
import { api } from "../services/api";
import { buildCodex } from "../utils/codex";
import { mapAnimal, mapSighting } from "../utils/dataMappers";

export function useCodexData() {
  const { animals, currentUser } = usePawTrack();
  const userId = currentUser?.id;
  const [own, setOwn] = useState({ animals: [], error: "", sightings: null });

  // `animals` changes after every catch or deletion, which is when this must reload.
  useEffect(() => {
    if (!userId) return undefined;
    let active = true;
    Promise.all([api.getMyAnimals(), api.getMySightings()])
      .then(([mine, rows]) => { if (active) setOwn({ animals: mine.map(mapAnimal), error: "", sightings: rows.map(mapSighting) }); })
      .catch((error) => { if (active) setOwn((current) => ({ ...current, error: error.message })); });
    return () => { active = false; };
  }, [animals, userId]);

  const codex = useMemo(() => buildCodex({ animals: own.animals, sightings: own.sightings ?? [] }), [own.animals, own.sightings]);
  return { codex, error: own.error, loading: Boolean(userId && !own.sightings && !own.error) };
}
