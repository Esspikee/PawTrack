import { useTranslation } from "../i18n/useTranslation";
import { mapUser } from "../utils/dataMappers";
import AchievementBadge from "./codex/AchievementBadge";
import Icon from "./Icon";
import PixelButton from "./PixelButton";

export default function CatchResult({ result, photo, onAgain }) {
  const { t, animalName } = useTranslation();
  const { animal } = result;
  const level = mapUser({ nivel_actual: result.level, puntos_totales: result.points });
  return <section className="catch-result" aria-label={t("Resultado de la captura")}>
    <h2 role="status">{result.isNewAnimal ? t("¡Nuevo descubrimiento!") : t("¡Lo encontraste otra vez!")}</h2>
    <article className={`catch-card ${result.isRare ? "is-rare" : ""}`}>
      <img src={photo || result.sighting.photoUrl} alt={t("Tu foto de {0}", { 0: animalName(animal) })} />
      <div className="catch-card-copy">
        <strong>{animalName(animal)}</strong>
        <span>{t(animal.species)} · {animal.breed ? t(animal.breed) : t("Raza sin identificar")}</span>
        {(result.isRare || result.isNewBreed) && <div className="catch-tags">
          {result.isRare && <b className="rare"><Icon name="star" size={14} />{t("Rara")}</b>}
          {result.isNewBreed && <b><Icon name="book" size={14} />{t("Raza nueva en tu colección")}</b>}
        </div>}
      </div>
    </article>
    <div className="catch-xp pixel-panel">
      <div><b>+{result.xp} XP</b><span>{level.xpLabel}</span></div>
      <div className="progress" role="progressbar" aria-label={t("Progreso de nivel")} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(level.xpProgress)}><span style={{ width: `${level.xpProgress}%` }} /></div>
      {result.leveledUp && <p className="catch-level-up">{t("¡Subiste al nivel {0}: {1}!", { 0: result.level, 1: t(level.rank) })}</p>}
    </div>
    {result.achievements.length > 0 && <div className="catch-achievements pixel-panel"><h3>{t("Logros desbloqueados")}</h3><ul>
      {result.achievements.map((achievement) => <li key={achievement.id}>
        <div className="collection-badge" aria-hidden="true"><AchievementBadge achievement={achievement} /></div>
        <span><strong>{t(achievement.label)}</strong><small>+{achievement.pawPrintReward} {t("Patitas")}</small></span>
      </li>)}
    </ul></div>}
    <PixelButton className="full-width" to="/codex/animals" icon={<Icon name="book" size={22} />}>{t("Ver mi colección")}</PixelButton>
    <PixelButton className="full-width" variant="secondary" onClick={onAgain} icon={<Icon name="camera" size={22} />}>{t("Capturar otro")}</PixelButton>
  </section>;
}
