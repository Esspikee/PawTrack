import { useNavigate } from "react-router-dom";
import { useTranslation } from "../i18n/useTranslation";
import Icon from "./Icon";
import PixelDivider from "./PixelDivider";

function TopBar({ title, backTo }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  return (
    <header className="top-bar">
      <button aria-label={t("Volver")} className="icon-button" onClick={() => navigate(backTo ?? -1)} type="button">
        <Icon name="arrowLeft" />
      </button>
      <h1>{title}</h1>
      <PixelDivider compact />
    </header>
  );
}

export default TopBar;
