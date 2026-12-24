import { useEffect, useMemo, useState } from "react";
import { usePawTrack } from "../context/usePawTrack";
import { api } from "../services/api";
import { buildCodex } from "../utils/codex";
import { mapSighting } from "../utils/dataMappers";

export function useCodexData() {
  const { animals, animalsError, animalsLoading, currentUser } = usePawTrack();
  const userId = currentUser?.id;
  const [own, setOwn] = useState({ error: "", sightings: null });

  // `animals` changes after every catch or deletion, which is when this must reload.
  useEffect(() => {
    if (!userId) return undefined;
    let active = true;
    api.getMySightings()
      .then((rows) => { if (active) setOwn({ error: "", sightings: rows.map(mapSighting) }); })
      .catch((error) => { if (active) setOwn((current) => ({ ...current, error: error.message })); });
    return () => { active = false; };
  }, [animals, userId]);

  const codex = useMemo(() => buildCodex({ animals, sightings: own.sightings ?? [] }), [animals, own.sightings]);
  const error = animalsError || own.error;
  return { codex, error, loading: animalsLoading || Boolean(userId && !own.sightings && !error) };
}
