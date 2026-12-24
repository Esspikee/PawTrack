const levelAvatars = [
  "puppy", "level-tabby", "level-husky", "level-tuxedo", "level-siamese",
  "level-golden", "level-panther", "level-snow", "level-mythic", "level-legend",
];

export function getLevelAvatar(level) {
  return levelAvatars[Number(level) - 1] ?? "puppy";
}
