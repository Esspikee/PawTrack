const coats = {
  "level-tabby": { outline: "#663c25", fur: "#e7aa58", light: "#ffd18a", muzzle: "#fff0cf", patch: "#b96e2a", collar: "#78a83b" },
  "level-husky": { outline: "#343650", fur: "#8995b3", light: "#bdc9dd", muzzle: "#fff7e7", patch: "#525d7c", collar: "#315ed0" },
  "level-tuxedo": { outline: "#343650", fur: "#4b4b6d", light: "#72738e", muzzle: "#fff7e7", patch: "#292a45", collar: "#8d79dd" },
  "level-golden": { outline: "#6b4320", fur: "#d9983f", light: "#f3c87e", muzzle: "#fff0cf", patch: "#a8672a", collar: "#d8475f", dog: true, eyes: "#241b1b" },
  "level-panther": { outline: "#3b3a63", fur: "#23223f", light: "#3f3e66", muzzle: "#34335a", patch: "#15142b", collar: "#f5c84c", eyes: "#f5c84c" },
  "level-snow": { outline: "#6d7fa8", fur: "#eef4ff", light: "#ffffff", muzzle: "#ffffff", patch: "#b9cbea", collar: "#37cad4", eyes: "#2f8fe0", stripes: true },
  "level-mythic": { outline: "#4a2a80", fur: "#9a63e0", light: "#c79bff", muzzle: "#f0e0ff", patch: "#6b3bb0", collar: "#37cad4", eyes: "#0f6f7a", stripes: true },
  "level-legend": { outline: "#8a5a10", fur: "#f5c84c", light: "#ffe79a", muzzle: "#fff7e7", patch: "#d29522", collar: "#d8475f", eyes: "#7a2a10", stripes: true, crown: true },
  "shop-ginger": { outline: "#7a3512", fur: "#ee8a3a", light: "#ffb972", muzzle: "#fff0cf", patch: "#c25f1c", collar: "#37cad4", stripes: true },
  "shop-midnight": { outline: "#3d4b9a", fur: "#1d2350", light: "#36408a", muzzle: "#2c3573", patch: "#10143a", collar: "#c9d4ff", eyes: "#7dffb2" },
  "shop-shepherd": { outline: "#4a3020", fur: "#b9813f", light: "#dba968", muzzle: "#4b3527", patch: "#3a2719", collar: "#315ed0", dog: true, eyes: "#f0c060" },
  "shop-ghost": { outline: "#5fb7c4", fur: "#c9fbff", light: "#ffffff", muzzle: "#eaffff", patch: "#8fe3ee", collar: "#8d79dd", eyes: "#4a2a80" },
  "level-siamese": { outline: "#594337", fur: "#edcf9b", light: "#fff0cf", muzzle: "#d1a578", patch: "#805d49", collar: "#8d79dd" },
};

export default function LevelSprite({ type }) {
  const c = coats[type];
  const dog = type === "level-husky" || c.dog;
  return <>
    {/* Integer coordinates keep every edge aligned to the same 32px grid as the puppy. */}
    <path fill={c.outline} d="M4 3h3v2h3v2h12V5h3V3h3v17h2v4h-3v3h-5v3H10v-3H5v-3H2v-4h2z" />
    <path fill={c.fur} d="M6 6h2v3h4V9h8v1h4V8h2v13h2v2h-3v3h-5v2h-8v-2H7v-3H4v-2h2z" />
    <path fill={c.patch} d="M6 7h2v3h2v2H6zM26 7h-2v3h-2v2h4z" />
    <path fill="#ed8292" d="M7 9h1v2H7zM24 9h1v2h-1z" />
    <path fill={c.light} d="M11 10h10v2H11zM8 12h3v2H8z" />
    {(type === "level-tabby" || c.stripes) && <path fill={c.patch} d="M14 9h4v5h-4zM6 18h4v2H6zM22 18h4v2h-4z" />}
    {dog && <path fill={c.muzzle} d="M8 14h5v3h6v-3h5v8h-3v4H11v-4H8zM14 11h4v8h-4z" />}
    {type === "level-tuxedo" && <path fill={c.muzzle} d="M15 13h2v6h3v6h-8v-6h3z" />}
    {type === "level-siamese" && <path fill={c.patch} d="M8 14h16v8h-3v3H11v-3H8z" />}
    <path fill={c.muzzle} d="M11 20h10v2h2v2h-3v2h-8v-2H9v-2h2z" />
    <path fill={c.eyes ?? (dog ? "#315ed0" : type === "level-siamese" ? "#37cad4" : "#241b1b")} d="M9 15h3v3H9zM20 15h3v3h-3z" />
    <path fill="#fff7e7" d="M9 15h1v1H9zM20 15h1v1h-1z" />
    <path fill={dog ? "#241b1b" : "#bd687c"} d="M14 20h4v2h-1v1h-2v-1h-1z" />
    <path fill="#422414" d="M15 23h2v1h2v1h-2v-1h-2v1h-2v-1h2z" />
    {!dog && <path fill={c.outline} d="M3 20h4v1H3zM2 23h5v1H2zM25 20h4v1h-4zM25 23h5v1h-5z" />}
    <path fill={c.collar} d="M10 28h12v2H10z" />
    <path fill="#ffe08a" d="M15 29h2v2h-2z" />
    {c.crown && <path fill="#d8475f" d="M11 7V1h2v2h2V0h2v3h2V1h2v6z" />}
  </>;
}
