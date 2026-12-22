import type { Element } from "./elements";
import { profile } from "./profile";

/**
 * JOURNEY — dates come from repository creation / activity dates on GitHub.
 * Add, remove, or reorder stops freely.
 */
export interface JourneyStop {
  date: string;
  title: string;
  body: string;
  element: Element;
  tags?: string[];
}

const stops: JourneyStop[] = [
  {
    date: "Jul 2025",
    title: "The first project",
    body: "Built Market Sales Tracker as a first-year CS student — a PyQt5 desktop app for recording daily sales.",
    element: "anemo",
    tags: ["Python", "PyQt5"],
  },
  {
    date: "Aug 2025",
    title: "Learning to read the data",
    body: "Market Price Predictor added product price histories and trend charts with Matplotlib.",
    element: "hydro",
    tags: ["Matplotlib"],
  },
  {
    date: "Sep 2025",
    title: "Into mobile",
    body: "Started experimenting with Flutter and Dart — the workspace that later became Peso Pilot.",
    element: "geo",
    tags: ["Flutter", "Dart"],
  },
  {
    date: "Feb – Apr 2026",
    title: "Intelligent systems",
    body: "Second year (BSCS 2B): modelled student attention with agent-based simulations in GAMA for CSEL302.",
    element: "electro",
    tags: ["GAML", "Simulation"],
  },
  {
    date: "May 2026",
    title: "Peso Pilot takes flight",
    body: "An AI-assisted finance app with Firebase, charts, and a financial chat assistant behind a serverless backend.",
    element: "geo",
    tags: ["Firebase", "AI"],
  },
  {
    date: "May – Aug 2026",
    title: "A world of folklore",
    body: "Built Bugtong Buhay, a first-person horror game in Unity inspired by Filipino folklore.",
    element: "pyro",
    tags: ["Unity", "C#"],
  },
  {
    date: "Jun – Sep 2026",
    title: "Foundations of machine learning",
    body: "Worked through NumPy, pandas, scikit-learn, KNN and linear models — then third-year coursework (BSCS 3B) in Jupyter, plus DataCamp's Intermediate Python.",
    element: "cryo",
    tags: ["scikit-learn", "Jupyter"],
  },
  {
    date: "Oct 2026",
    title: "Systems that serve people",
    body: "Iskolar ng Bayan: an ML-assisted scholarship screening system for LYDO Santa Cruz, rebuilt for the web with FastAPI and React — alongside a college internship monitoring portal.",
    element: "dendro",
    tags: ["FastAPI", "React", "ML"],
  },
  {
    date: "Nov 2026",
    title: "Champion, and a world to explore",
    body: "Iskolar ng Bayan won Champion at the CCS NovemCode 2026 Software Exposition. Built Portfolio World, this explorable 3D portfolio, and Jeep-inoy, a live jeepney tracker and trip planner.",
    element: "anemo",
    tags: ["three.js", "MapLibre GL"],
  },
  {
    date: "Dec 2026",
    title: "AI for a dental clinic",
    body: "Bitewing: a model reads panoramic X-rays and the dentist confirms every finding, running on the clinic's own computer.",
    element: "hydro",
    tags: ["PyTorch", "FastAPI"],
  },
  {
    date: "Dec 2026",
    title: "Catching scam job offers",
    body: "Trabaho o Bitag checks a job offer for a scam recruiter's warning signs, in Rust compiled to WebAssembly so the text stays on your device.",
    element: "electro",
    tags: ["Rust", "WebAssembly"],
  },
  {
    date: "Dec 2026",
    title: "Scholarships, rule by rule",
    body: "IskolarFinder AI checks each scholarship rule against a student's profile and shows the source behind every rule. Now in live beta.",
    element: "anemo",
    tags: ["Next.js", "FastAPI"],
  },
];

export const journey: JourneyStop[] = profile.previousBackground
  ? [
      {
        date: "2024",
        title: "Where it started",
        body: profile.previousBackground,
        element: "cryo",
      },
      ...stops,
    ]
  : stops;
