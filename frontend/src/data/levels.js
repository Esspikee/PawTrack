// Same curve as levels.py on the server, which decides the level. A test keeps them equal.
export const LEVELS = [
  { title: "Novato", xp: 0 },
  { title: "Explorador", xp: 10 },
  { title: "Veterano", xp: 50 },
  { title: "Héroe", xp: 150 },
  { title: "Guardián", xp: 350 },
  { title: "Experto", xp: 700 },
  { title: "Maestro", xp: 1300 },
  { title: "Campeón", xp: 2300 },
  { title: "Mítico", xp: 4000 },
  { title: "Leyenda", xp: 7000 },
];

/** XP needed for the next level, or undefined at the top. */
export const nextLevelXp = (level) => LEVELS[level]?.xp;
