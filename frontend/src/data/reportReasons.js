// Ids accepted by POST /reportes.
export const REPORT_REASONS = [
  { id: "foto_inapropiada", label: "Foto inapropiada" },
  { id: "no_es_animal", label: "No es un animal de la calle" },
  { id: "privacidad", label: "Muestra a una persona o su casa" },
  { id: "maltrato", label: "Maltrato o peligro para el animal" },
  { id: "otro", label: "Otro motivo" },
];

export const reasonLabel = (id) => REPORT_REASONS.find((reason) => reason.id === id)?.label ?? id;
