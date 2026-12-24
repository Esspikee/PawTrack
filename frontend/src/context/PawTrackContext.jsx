import { readLanguagePreference, resolveLocale } from "../i18n/translate";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AUTH_TOKEN_CLEARED_EVENT, api, clearToken, getToken, hasToken, setToken, tokenNeedsRenewal } from "../services/api";
import { clearDraft } from "../utils/catchDraft";
import { mapAchievementsResponse, mapAnimal, mapCatch, mapSighting, mapUser } from "../utils/dataMappers";
import { distanceKm, validPosition } from "../utils/nearby";
import { PawTrackContext } from "./usePawTrack";

export function PawTrackProvider({ children }) {
  const [animals, setAnimals] = useState([]);
  const [achievements, setAchievements] = useState([]);
  const [achievementCategories, setAchievementCategories] = useState([]);
  const [achievementPoints, setAchievementPoints] = useState(0);
  const [achievementRarities, setAchievementRarities] = useState([]);
  const [recentAchievement, setRecentAchievement] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);
  const [authenticated, setAuthenticated] = useState(hasToken());
  const [animalsLoading, setAnimalsLoading] = useState(hasToken());
  const [userLoading, setUserLoading] = useState(hasToken());
  const [animalsError, setAnimalsError] = useState("");
  const [userError, setUserError] = useState("");
  const achievementsRef = useRef([]);
  const animalsPlace = useRef(null); // Where the loaded animals are around, once known.
  const animalsRequest = useRef(0);
  const achievementToastTimer = useRef(null);
  const [languagePreference, setLanguagePreference] = useState(readLanguagePreference);
  const [browserLanguage, setBrowserLanguage] = useState(() => typeof navigator === "undefined" ? "es" : navigator.language);
  const locale = resolveLocale(languagePreference, browserLanguage);
  const setLocale = useCallback((value) => {
    setLanguagePreference(["es", "en", "auto"].includes(value) ? value : "es");
  }, []);
  useEffect(() => {
    const changed = () => setBrowserLanguage(navigator.language);
    window.addEventListener("languagechange", changed);
    return () => window.removeEventListener("languagechange", changed);
  }, []);

  const loadAnimals = useCallback(async () => {
    const sessionToken = getToken();
    if (!sessionToken) {
      setAnimals([]);
      setAnimalsLoading(false);
      return [];
    }
    const request = animalsRequest.current + 1;
    animalsRequest.current = request;
    const isCurrent = () => getToken() === sessionToken && animalsRequest.current === request;
    setAnimalsLoading(true);
    setAnimalsError("");
    try {
      const mapped = (await api.listAnimals(animalsPlace.current))
        .map(mapAnimal)
        .sort((a, b) => new Date(b.lastSeenAt) - new Date(a.lastSeenAt));
      if (!isCurrent()) return [];
      setAnimals(mapped);
      return mapped;
    } catch (error) {
      if (!isCurrent()) return [];
      setAnimalsError(error.message);
      throw error;
    } finally {
      if (isCurrent()) setAnimalsLoading(false);
    }
  }, []);

  // Screens call this when they learn where the player is. The server sends the
  // closest animals, so it only has to be asked again after moving a while.
  const loadAnimalsNear = useCallback((position) => {
    if (!validPosition(position)) return;
    if (animalsPlace.current && distanceKm(animalsPlace.current, position) < 1) return;
    animalsPlace.current = { latitude: position.latitude, longitude: position.longitude };
    loadAnimals().catch(() => {});
  }, [loadAnimals]);

  const loadCurrentUser = useCallback(async () => {
    const sessionToken = getToken();
    if (!sessionToken) {
      setAuthenticated(false);
      setCurrentUser(null);
      setUserLoading(false);
      return null;
    }

    setUserLoading(true);
    setUserError("");
    try {
      const user = mapUser(await api.getMe());
      if (getToken() !== sessionToken) return null;
      setCurrentUser(user);
      setAuthenticated(true);
      return user;
    } catch (error) {
      if (getToken() !== sessionToken) return null;
      if (error.status === 401) {
        clearToken();
        setAuthenticated(false);
        setCurrentUser(null);
        setUserError("");
        return null;
      }
      setUserError(error.message);
      throw error;
    } finally {
      if (getToken() === sessionToken) setUserLoading(false);
    }
  }, []);

  const clearRecentAchievement = useCallback(() => {
    if (achievementToastTimer.current) {
      window.clearTimeout(achievementToastTimer.current);
      achievementToastTimer.current = null;
    }
    setRecentAchievement(null);
  }, []);

  const showAchievementToast = useCallback((achievement) => {
    if (achievementToastTimer.current) {
      window.clearTimeout(achievementToastTimer.current);
    }
    setRecentAchievement(achievement);
    achievementToastTimer.current = window.setTimeout(() => {
      setRecentAchievement(null);
      achievementToastTimer.current = null;
    }, 6500);
  }, []);

  const loadAchievements = useCallback(async ({ notify = false } = {}) => {
    const sessionToken = getToken();
    if (!sessionToken) {
      achievementsRef.current = [];
      setAchievements([]);
      setAchievementCategories([]);
      setAchievementPoints(0);
      setAchievementRarities([]);
      return { achievementPoints: 0, achievements: [] };
    }

    const mapped = mapAchievementsResponse(await api.listAchievements());
    if (getToken() !== sessionToken) return null;
    const previous = achievementsRef.current;
    if (notify && previous.length > 0) {
      const unlocked = mapped.achievements.find((achievement) => {
        const previousAchievement = previous.find((item) => item.id === achievement.id);
        return achievement.completed && previousAchievement && !previousAchievement.completed;
      });
      if (unlocked) {
        showAchievementToast(unlocked);
      }
    }

    achievementsRef.current = mapped.achievements;
    setAchievementCategories(mapped.categories);
    setAchievementPoints(mapped.achievementPoints);
    setAchievementRarities(mapped.rarities);
    setAchievements(mapped.achievements);
    return mapped;
  }, [showAchievementToast]);

  useEffect(() => {
    if (authenticated) {
      const timer = window.setTimeout(async () => {
        // Before the other requests, which are dropped if the token changes under them.
        const token = getToken();
        if (tokenNeedsRenewal(token)) {
          const renewed = await api.renewSession().catch(() => null);
          if (renewed && getToken() === token) setToken(renewed.access_token);
        }
        if (!hasToken()) return;
        loadAnimals().catch(() => {});
        loadCurrentUser().catch(() => {});
        loadAchievements().catch(() => {});
      }, 0);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [authenticated, loadAchievements, loadAnimals, loadCurrentUser]);

  useEffect(() => {
    const handleTokenCleared = () => {
      setAuthenticated(false);
      animalsPlace.current = null;
      setAnimals([]);
      setAnimalsError("");
      setAnimalsLoading(false);
      achievementsRef.current = [];
      setAchievements([]);
      setAchievementCategories([]);
      setAchievementPoints(0);
      setAchievementRarities([]);
      setCurrentUser(null);
      clearRecentAchievement();
      setUserLoading(false);
      setUserError("");
    };

    window.addEventListener(AUTH_TOKEN_CLEARED_EVENT, handleTokenCleared);
    return () => window.removeEventListener(AUTH_TOKEN_CLEARED_EVENT, handleTokenCleared);
  }, [clearRecentAchievement]);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
    }
    if (typeof window !== "undefined") {
      try { window.localStorage.setItem("pawtrack-locale", languagePreference); } catch { /* Keep the in-memory choice when storage is blocked. */ }
    }
  }, [locale, languagePreference]);

  const login = useCallback(async (email, password) => {
    const result = await api.login(email, password);
    setToken(result.access_token);
    setAuthenticated(true);
    return loadCurrentUser();
  }, [loadCurrentUser]);

  const register = useCallback((data) => api.register(data), []);

  // Clearing the token fires AUTH_TOKEN_CLEARED_EVENT, which empties the session above.
  const logout = useCallback(() => { clearDraft(); clearToken(); }, []);

  const catchAnimal = useCallback(async (payload) => {
    const result = mapCatch(await api.catchAnimal(payload));
    // The catch is saved. Refresh in the background so the result shows at once
    // and a failed refresh never invites a second attempt.
    Promise.allSettled([loadAnimals(), loadCurrentUser(), loadAchievements()]);
    return result;
  }, [loadAchievements, loadAnimals, loadCurrentUser]);

  const loadAnimalDetail = useCallback(async (animalId) => mapAnimal(await api.getAnimal(animalId)), []);

  const loadHistory = useCallback(async (animalId) => {
    const data = await api.getAnimalHistory(animalId);
    return data.map(mapSighting);
  }, []);

  const value = useMemo(() => ({
    achievementCategories,
    achievementPoints,
    achievementRarities,
    achievements,
    animals,
    animalsError,
    animalsLoading,
    authenticated,
    clearRecentAchievement,
    catchAnimal,
    currentUser,
    loadAchievements,
    loadAnimalDetail,
    loadAnimals,
    loadAnimalsNear,
    loadCurrentUser,
    loadHistory,
    login,
    logout,
    recentAchievement,
    register,
    locale,
    languagePreference,
    setLocale,
    userError,
    userLoading,
  }), [
    achievementCategories,
    achievementPoints,
    achievementRarities,
    achievements,
    animals,
    animalsError,
    animalsLoading,
    authenticated,
    clearRecentAchievement,
    catchAnimal,
    currentUser,
    loadAchievements,
    loadAnimalDetail,
    loadAnimals,
    loadAnimalsNear,
    loadCurrentUser,
    loadHistory,
    login,
    logout,
    recentAchievement,
    register,
    locale,
    languagePreference,
    setLocale,
    userError,
    userLoading,
  ]);

  return <PawTrackContext.Provider value={value}>{children}</PawTrackContext.Provider>;
}
