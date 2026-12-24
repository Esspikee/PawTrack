import { getLevelAvatar } from "../data/levelAvatars";
import PetAvatar from "./PetAvatar";

/** The player's own avatar: what they put on in the shop, or the one of their level. */
export default function PlayerAvatar({ user, size }) {
  return <span className={`avatar-frame ${user.frame ?? ""}`}><PetAvatar size={size} type={user.avatar ?? getLevelAvatar(user.level)} /></span>;
}
