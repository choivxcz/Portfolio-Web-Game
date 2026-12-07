import type { Element } from "./elements";
import github from "./github.json";

/**
 * MILESTONES — awards, certifications, education and leadership, as listed on the
 * main portfolio (choivxcz.github.io/portfolio/#achievements). Newest first.
 */
export interface Milestone {
  title: string;
  detail: string;
  date: string;
  element: Element;
  numeral: string;
  category: "Awards & Honors" | "Certifications" | "Education & Leadership";
}

export const achievementCategories = ["Awards & Honors", "Certifications", "Education & Leadership"] as const;

export const milestones: Milestone[] = [
  { title: "Claude 101", category: "Certifications", detail: "DataCamp. Working with Anthropic's Claude AI assistant.", date: "Dec 2026", element: "anemo", numeral: "I" },
  { title: "Data Manipulation with pandas", category: "Certifications", detail: "DataCamp.", date: "Dec 2026", element: "hydro", numeral: "II" },
  {
    title: "Champion, Software Exposition",
    category: "Awards & Honors",
    detail: "CCS NovemCode 2026, Laguna State Polytechnic University, Santa Cruz Campus. Won with Iskolar ng Bayan.",
    date: "Nov 2026",
    element: "geo",
    numeral: "III",
  },
  { title: "Intermediate Python", category: "Certifications", detail: "DataCamp.", date: "Sep 2026", element: "cryo", numeral: "IV" },
  { title: "DataCamp Scholar", category: "Awards & Honors", detail: `A scholarship for DataCamp's courses. ${github.user.publicRepos} public repositories and counting.`, date: "Aug 2026 – present", element: "dendro", numeral: "V" },
  { title: "Introduction to Python", category: "Certifications", detail: "DataCamp.", date: "Aug 2026", element: "anemo", numeral: "VI" },
  { title: "Data Science Essentials With Python", category: "Certifications", detail: "Cisco Networking Academy.", date: "Jul 2026", element: "hydro", numeral: "VII" },
  {
    title: "AI Fundamentals: Language and Vision in AI",
    category: "Certifications",
    detail: "Cisco Networking Academy and IBM SkillsBuild.",
    date: "Jul 2026",
    element: "electro",
    numeral: "VIII",
  },
  {
    title: "AI Fundamentals: Foundations for Understanding AI",
    category: "Certifications",
    detail: "Cisco Networking Academy and IBM SkillsBuild.",
    date: "Jul 2026",
    element: "electro",
    numeral: "IX",
  },
  { title: "BS Computer Science", category: "Education & Leadership", detail: "Third year.", date: "2024 – present", element: "geo", numeral: "X" },
  { title: "Valedictorian, Class of 2024", category: "Awards & Honors", detail: "Senior High, HUMSS strand.", date: "2024", element: "geo", numeral: "XI" },
  { title: "Academic Excellence Award", category: "Awards & Honors", detail: "With Highest Honor. Senior high GWA 98.", date: "2024", element: "pyro", numeral: "XII" },
  { title: "President, Supreme Student Government", category: "Education & Leadership", detail: "Senior high.", date: "S.Y. 2023–2024", element: "pyro", numeral: "XIII" },
  { title: "Graduating class president", category: "Education & Leadership", detail: "Senior high.", date: "S.Y. 2023–2024", element: "cryo", numeral: "XIV" },
];
