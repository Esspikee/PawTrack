import { CAT_BREEDS, DOG_BREEDS } from "../data/breeds";
import { useTranslation } from "../i18n/useTranslation";
import BreedSprite from "./codex/BreedSprite";
import Icon from "./Icon";

const BREEDS_BY_SPECIES = { Gato: CAT_BREEDS, Perro: DOG_BREEDS };

/** Who the animal is. Used when catching a new one and when editing it later. */
export default function AnimalFields({ form, onChange }) {
  const { t } = useTranslation();
  return <>
    <fieldset className="species-picker"><legend>{t("¿Qué animal es?")}</legend>{["Perro", "Gato"].map((species) => <label key={species}><input type="radio" name="species" value={species} checked={form.species === species} onChange={onChange} /><span><Icon name="paw" size={20} />{t(species)}</span></label>)}</fieldset>
    {form.species && <fieldset className="breed-picker"><legend>{t("¿Qué raza es?")}</legend>
      <label><input type="radio" name="breed" value="" checked={!form.breed} onChange={onChange} /><span><Icon name="search" size={30} />{t("No sé")}</span></label>
      {BREEDS_BY_SPECIES[form.species].map((breed) => <label key={breed.id}><input type="radio" name="breed" value={breed.id} checked={form.breed === breed.id} onChange={onChange} /><span><span aria-hidden="true"><BreedSprite breed={breed} /></span>{t(breed.displayName)}</span></label>)}
    </fieldset>}
    <label className="catch-field">{t("Color principal")}<input name="color" maxLength={50} placeholder={t("Dorado, negro, blanco...")} value={form.color} onChange={onChange} /></label>
    <label className="catch-field">{t("Nombre (opcional)")}<input name="name" maxLength={80} placeholder={t("¿Tiene un nombre?")} value={form.name} onChange={onChange} /></label>
  </>;
}
