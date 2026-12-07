/**
 * ─────────────────────────────────────────────────────────────
 *  PROFILE — edit this file to change your personal details.
 * ─────────────────────────────────────────────────────────────
 *  Everything here was taken from your public GitHub profile and
 *  repositories (github.com/choivxcz). Fields left as empty strings
 *  are simply hidden on the site — fill them in to make them appear.
 */

export const profile = {
  name: "Karl Sebastian V. Cuerdo",
  shortName: "K. Cuerdo",
  initials: "KC",
  location: "Manila, Philippines",

  degree: "BS Computer Science",
  yearLevel: "Third", // repo names show CS2B (AY 2025–26) → CS3B (AY 2026–27)

  /** TODO: your university, e.g. "University of the Philippines". Hidden while empty. */
  university: "",

  /**
   * TODO (optional): your academic background before Computer Science
   * (e.g. senior high school strand). Shown as the first stop on the
   * Journey timeline and in the About journal. Hidden while empty.
   */
  previousBackground:
    "Came from the Humanities and Social Sciences (HUMSS) strand, graduating valedictorian of the Class of 2024 after a year as Supreme Student Government president.",

  tagline: "I build practical software for the offices that serve students.",
  intro:
    "I'm a Computer Science student from the Philippines. Recently: a scholarship screening system where machine learning advises and officials decide, and an internship hub that shows college coordinators who needs follow-up.",

  links: {
    github: "https://github.com/choivxcz",
    githubHandle: "choivxcz",
    /** TODO: e.g. "you@example.com". When empty, the email button is hidden and GitHub becomes the main contact. */
    email: "",
    /** TODO: e.g. "https://www.linkedin.com/in/your-handle". Hidden while empty. */
    linkedin: "",
    instagram: "https://www.instagram.com/iudex.choi/",
    instagramHandle: "iudex.choi",
    facebook: "https://www.facebook.com/karl.sebastian.villaflor.cuerdo.2024/",
    /** Add other verified links here: { label: "Itch.io", href: "https://..." } */
    others: [] as { label: string; href: string }[],
    /** Public GitHub account ID (from api.github.com/users/choivxcz), shown like an in-game UID. */
    githubId: "196051006",
  },

  /** GitHub shows "Available for hire" on this profile. */
  openToOpportunities: true,

  /**
   * Private reviews (the Traveler's Guestbook). Each review is emailed to you through
   * Web3Forms; nothing is stored or shown on the site. This is the same access key as
   * your main portfolio (choivxcz.github.io), so reviews from both arrive in one inbox.
   * The key is designed to be public: it only lets the form send mail to you.
   * Leave it empty to hide the review form.
   */
  reviews: {
    web3formsAccessKey: "1b56f644-daf1-4e26-94b6-8ae1d3435e52",
  },
};

export type Profile = typeof profile;
