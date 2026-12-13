import avatarUrl from "../../avatar/test-avatar.glb?url";

/** Central place for app-wide constants. */
export const APP_NAME = "ISL Avatar Communication Assistant";

/** Temporary test avatar, not an ISL avatar. */
export const AVATAR_URL: string = avatarUrl;

/** Demo glosses: placeholders, NOT ISL signs. */
export const DEMO_GLOSSES =
  "TEST_WAVE TEST_YES TEST_NO TEST_THUMBS_UP";

/** Playback speeds offered in the UI. */
export const SPEED_OPTIONS = [0.25, 0.5, 1, 1.5] as const;