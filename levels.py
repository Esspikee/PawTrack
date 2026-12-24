"""The level curve. frontend/src/data/levels.js holds the same numbers for the progress bars."""

# (level, title, XP needed). A catch gives 5 XP, so the top level takes 1,400 catches.
LEVELS = [
    (1, "Novato", 0),
    (2, "Explorador", 10),
    (3, "Veterano", 50),
    (4, "Héroe", 150),
    (5, "Guardián", 350),
    (6, "Experto", 700),
    (7, "Maestro", 1300),
    (8, "Campeón", 2300),
    (9, "Mítico", 4000),
    (10, "Leyenda", 7000),
]


def level_for(points: int) -> int:
    return max(level for level, _, needed in LEVELS if needed <= max(0, points))
