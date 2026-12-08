/**
 * The interface locale. One place, so server and browser format numbers and dates the same way
 * (otherwise the server's default locale and the browser's differ and hydration fails).
 * When user-selectable locales arrive, this becomes a setting read from the user's preferences.
 */
export const APP_LOCALE = "en-GB";
