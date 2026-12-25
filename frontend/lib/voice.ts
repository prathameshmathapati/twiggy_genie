import { tidy } from "./reply";

/** Speaking and listening with what the browser has built in. Nothing here needs a key or a server of ours. */

type Recogniser = {
  lang: string;
  interimResults: boolean;
  onresult: ((event: { results: SpeechRecognitionResultList }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

// Indian English hears Hinglish too, and writes it in Latin letters, which the allergy and "yes" checks read.
const LANGUAGE = "en-IN";

const PROBLEMS: Record<string, string> = {
  "not-allowed": "Allow the microphone for this site to speak your order.",
  "service-not-allowed": "This browser does not allow speech input here.",
  "audio-capture": "No microphone was found.",
  "no-speech": "I did not hear anything. Tap the microphone and try again.",
  network: "Speech input needs an internet connection.",
};

function recogniser(): (new () => Recogniser) | undefined {
  if (typeof window === "undefined") return undefined;
  const found = window as unknown as Record<string, (new () => Recogniser) | undefined>;
  return found.SpeechRecognition ?? found.webkitSpeechRecognition;
}

export const canListen = () => recogniser() !== undefined;
export const canSpeak = () => typeof window !== "undefined" && "speechSynthesis" in window;

type Heard = {
  /** The words so far, while still listening. */
  onWords: (text: string) => void;
  /** Listening is over. `text` is empty if nothing was understood. */
  onDone: (text: string, problem?: string) => void;
};

/** Listens to one sentence. The returned function gives up without reporting anything. */
export function listen({ onWords, onDone }: Heard): () => void {
  const session = new (recogniser()!)();
  let text = "";
  let final = false;
  let problem: string | undefined;
  session.lang = LANGUAGE;
  session.interimResults = true;
  session.onresult = ({ results }) => {
    const parts = Array.from(results);
    text = parts.map((part) => part[0].transcript).join("").trim();
    final = parts.every((part) => part.isFinal);
    onWords(text);
  };
  session.onerror = ({ error }) => {
    problem = PROBLEMS[error] ?? "Speech input stopped working. You can type instead.";
  };
  // Half a sentence is never sent: "no pea" is not "no peanuts".
  session.onend = () => onDone(final && !problem ? text : "", problem);
  session.start();
  return () => {
    session.onresult = session.onerror = session.onend = null;
    session.abort();
  };
}

/** What a voice should say for a reply written to be read. */
export function spoken(reply: string): string {
  return tidy(reply)
    .replaceAll("**", "")
    .replace(/^• (.*?)[.,]?$/gm, "$1.")
    .replaceAll(" · ", ", ")
    .replace(/₹\s?(\d+(?:,\d+)*)/g, "$1 rupees")
    .replace(/\s*Order id \S+/g, "")
    .replace(/(\d+) × /g, "$1 ")
    .replace(/\s+/g, " ")
    .trim();
}

export function speak(reply: string): void {
  if (!canSpeak()) return;
  speechSynthesis.cancel();
  const words = new SpeechSynthesisUtterance(spoken(reply));
  const voices = speechSynthesis.getVoices();
  words.voice = voices.find((voice) => voice.lang.replace("_", "-") === LANGUAGE) ?? null;
  words.lang = LANGUAGE;
  speechSynthesis.speak(words);
}

export function hush(): void {
  if (canSpeak()) speechSynthesis.cancel();
}
