// Keeps a half-finished catch on this device, so an expired session or a closed
// tab does not lose it. One draft, tied to the player who wrote it.
const KEY = "pawtrack-catch-draft";
const FORM_HOURS = 24;
// The server refuses photos older than 10 minutes.
const PHOTO_MINUTES = 9;

export function saveDraft(userId, animalId, { form, who, photo, place }) {
  if (!userId) return;
  const empty = !photo?.url && !Object.values(form).some(Boolean);
  try {
    if (empty) { if (JSON.parse(window.localStorage.getItem(KEY))?.userId === userId) window.localStorage.removeItem(KEY); }
    else window.localStorage.setItem(KEY, JSON.stringify({
      userId, animalId: animalId ?? null, savedAt: Date.now(), form, who,
      photo: photo?.url ? { url: photo.url, takenAt: photo.takenAt } : null,
      place: photo?.url ? place : null,
    }));
  } catch { /* Storage is full or blocked: the catch still works, only without a copy. */ }
}

export function readDraft(userId, animalId) {
  try {
    const draft = JSON.parse(window.localStorage.getItem(KEY));
    if (!userId || draft?.userId !== userId || draft.animalId !== (animalId ?? null)) return null;
    if (Date.now() - draft.savedAt > FORM_HOURS * 3600000) return null;
    if (draft.photo && Date.now() - draft.photo.takenAt > PHOTO_MINUTES * 60000) return { ...draft, photo: null, place: null, who: "" };
    return draft;
  } catch { return null; }
}

export function clearDraft() {
  try { window.localStorage.removeItem(KEY); } catch { /* Nothing was stored. */ }
}
