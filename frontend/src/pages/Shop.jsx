import { useCallback, useEffect, useState } from "react";
import AppShell from "../components/AppShell";
import Icon from "../components/Icon";
import PetAvatar from "../components/PetAvatar";
import PlayerAvatar from "../components/PlayerAvatar";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { getLevelAvatar } from "../data/levelAvatars";
import { SHOP_ITEMS } from "../data/shop";
import { useTranslation } from "../i18n/useTranslation";
import { api } from "../services/api";

const SECTIONS = [
  { type: "avatar", title: "Avatares", none: "Avatar de tu nivel" },
  { type: "marco", title: "Marcos", none: "Sin marco" },
];

export default function Shop() {
  const { t } = useTranslation();
  const { currentUser, loadAchievements, loadCurrentUser } = usePawTrack();
  const [shop, setShop] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => api.getShop().then((data) => { setShop(data); setError(""); }).catch((failure) => setError(failure.message)), []);
  useEffect(() => { load(); }, [load]);

  const act = async (request, message) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      setShop(await request());
      setNotice(message);
      // The purchase is done even if refreshing the rest of the app fails.
      await Promise.allSettled([loadCurrentUser(), loadAchievements()]);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };
  const buy = (item, name) => {
    if (window.confirm(t("¿Comprar {0} por {1} Patitas?", { 0: name, 1: item.precio }))) act(() => api.buyItem(item.id), t("Compraste {0} y ya lo llevas puesto.", { 0: name }));
  };

  // currentUser is replaced by a loading state while it refreshes, so only the shop's own data drives this page.
  if (!shop) return <AppShell><TopBar backTo="/profile" title={t("Tienda de Patitas")} /><StatusPanel message={error ? t(error) : t("Abriendo la tienda...")} type={error ? "error" : "loading"} action={error ? load : undefined} /></AppShell>;

  const level = currentUser?.level ?? 1;
  const look = { avatar: shop.avatar, frame: shop.marco, level };
  const preview = (type, id) => type === "avatar" ? <PetAvatar size="md" type={id ?? getLevelAvatar(level)} /> : <PlayerAvatar size="md" user={{ ...look, frame: id }} />;
  return <AppShell>
    <TopBar backTo="/profile" title={t("Tienda de Patitas")} />
    <section className="shop-balance pixel-panel">
      <PlayerAvatar size="md" user={look} />
      <div><strong><Icon name="paw" size={24} />{shop.patitas} {t("Patitas")}</strong><p>{t("Las ganas al completar logros. Tu nivel no cambia al gastarlas.")}</p></div>
    </section>
    {notice && <p className="shop-notice" role="status">{notice}</p>}
    {error && <p className="form-message error" role="alert">{t(error)}</p>}
    {SECTIONS.map((section) => {
      const options = [{ id: null, precio: 0, comprado: true }, ...shop.articulos.filter((item) => item.tipo === section.type)];
      return <section className="shop-section" key={section.type} aria-label={t(section.title)}>
        <h2>{t(section.title)}</h2>
        <ul className="shop-grid">{options.map((item) => {
          const name = t(item.id ? SHOP_ITEMS.find((entry) => entry.id === item.id)?.name ?? item.id : section.none);
          const wearing = (shop[section.type] ?? null) === item.id;
          const missing = item.precio - shop.patitas;
          return <li key={item.id ?? "none"} className={wearing ? "is-wearing" : ""}>
            {preview(section.type, item.id)}
            <strong>{name}</strong>
            {wearing ? <span className="shop-wearing"><Icon name="check" size={15} />{t("Puesto")}</span>
              : item.comprado ? <button className="mini-pixel-button" type="button" disabled={busy} aria-label={t("Poner {0}", { 0: name })} onClick={() => act(() => api.equipItem(section.type, item.id), t("Listo. Así te ves ahora."))}>{t("Poner")}</button>
                : missing > 0 ? <span className="shop-missing"><b><Icon name="paw" size={15} />{item.precio}</b>{t("Te faltan {0}", { 0: missing })}</span>
                  : <button className="mini-pixel-button shop-buy" type="button" disabled={busy} aria-label={t("Comprar {0}", { 0: name })} onClick={() => buy(item, name)}><Icon name="paw" size={15} />{item.precio}</button>}
          </li>;
        })}</ul>
      </section>;
    })}
  </AppShell>;
}
