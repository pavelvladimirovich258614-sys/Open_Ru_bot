import { CONTROL_BUSY_OPENING, CONTROL_NOT_READY_OPENING } from "./control-client.ts";
import { serverLine, type ServerLineKey } from "./server-lines.ts";

export interface ComputerHolder {
  name: string;
  task?: string;
}

const DURATION: Record<"minute" | "second", { one: ServerLineKey; many: ServerLineKey }> = {
  minute: { one: "server.computerWait.minute.one", many: "server.computerWait.minute.many" },
  second: { one: "server.computerWait.second.one", many: "server.computerWait.second.many" },
};

const minutes = (ms: number, language?: string): string => {
  const value = ms >= 60_000 ? Math.round(ms / 60_000) : Math.round(ms / 1000);
  const unit = DURATION[ms >= 60_000 ? "minute" : "second"];
  return serverLine(language, value === 1 ? unit.one : unit.many, { value });
};

/** The wait's length in words, in the language of the person who reads it; undefined reads as English. */
export function computerWaitDuration(ms: number, language?: string): string {
  return ms < 1_000 ? serverLine(language, "server.computerWait.underASecond") : minutes(ms, language);
}

const holderPhrase = (holder: ComputerHolder, language?: string, still = false): string =>
  holder.task
    ? serverLine(language, still ? "server.computerWait.holderStillRunning" : "server.computerWait.holderRunning", { name: holder.name, task: holder.task })
    : serverLine(language, still ? "server.computerWait.holderStillUsing" : "server.computerWait.holderUsing", { name: holder.name });

export interface WaitQueueFact {
  position?: number;
  estimateMs?: number;
}

const ORDINAL_KEYS = { st: "server.computerWait.ordinalSt", nd: "server.computerWait.ordinalNd", rd: "server.computerWait.ordinalRd", th: "server.computerWait.ordinalTh" } as const;
const ordinal = (position: number, language?: string): string => {
  const mod100 = position % 100;
  const mod10 = position % 10;
  const suffix = mod100 >= 11 && mod100 <= 13 ? "th" : mod10 === 1 ? "st" : mod10 === 2 ? "nd" : mod10 === 3 ? "rd" : "th";
  return serverLine(language, ORDINAL_KEYS[suffix], { position });
};

export function computerWaitingText(holder: ComputerHolder | null | undefined, queue?: WaitQueueFact, language?: string): string {
  const position = queue?.position && queue.position > 0 ? queue.position : undefined;
  const place = position ? serverLine(language, "server.computerWait.queuePlace", { place: ordinal(position, language) }) : "";
  const estimate = queue?.estimateMs !== undefined
    ? serverLine(language, "server.computerWait.estimate", { duration: computerWaitDuration(queue.estimateMs, language) })
    : "";
  // Behind more than the holder: the freed seat goes to the front waiter first.
  const starts = position && position > 1
    ? serverLine(language, "server.computerWait.startsAfterTurnsAhead")
    : holder
      ? serverLine(language, "server.computerWait.startsWhenThatFinishes")
      : serverLine(language, "server.computerWait.startsWhenFree");
  if (!holder) return serverLine(language, "server.computerWait.waiting", { place, starts, estimate });
  return serverLine(language, "server.computerWait.waitingBehind", { place, holder: holderPhrase(holder, language), starts, estimate });
}

export function computerFreeAfterText(holder: ComputerHolder | null | undefined, waitedMs: number, language?: string): string {
  const who = holder
    ? (holder.task
      ? serverLine(language, "server.computerWait.freeHolderTask", { name: holder.name, task: holder.task })
      : serverLine(language, "server.computerWait.freeHolder", { name: holder.name }))
    : "";
  return serverLine(language, "server.computerWait.free", { waited: computerWaitDuration(waitedMs, language), holder: who });
}

export function computerStoppedWaitingText(holder: ComputerHolder | null | undefined, waitedMs: number, language?: string): string {
  const who = holder ? ` — ${holderPhrase(holder, language)}` : "";
  return serverLine(language, "server.computerWait.stopped", { waited: computerWaitDuration(waitedMs, language), holder: who });
}

export function computerParkedText(holder: ComputerHolder | null | undefined, ceilingMs: number, language?: string): string {
  const who = holder ? ` — ${holderPhrase(holder, language, true)}` : "";
  return serverLine(language, "server.computerWait.parked", { waited: minutes(ceilingMs, language), holder: who });
}

export function computerPersonAwayText(ceilingMs: number): string {
  return `A person has had control of this computer for over ${minutes(ceilingMs)}, so this call was NOT performed and this turn stops waiting for them. ` +
    "Pause this task: tell the person you are waiting for them to hand control back, and take a fresh screenshot before your next action once they have.";
}

/** No holder (the seat may be between turns), and no promise to resume: a goal step that parks is reassigned, not continued. */
export function computerParkedRefusal(ceilingMs: number): string {
  return `This turn waited ${minutes(ceilingMs)} for this computer without getting it, so this call was NOT performed. ` +
    "Stop calling the computer tools now; nothing is broken.";
}

export const isComputerParkedRefusal = (text: string): boolean =>
  /^This turn waited \d+ (?:second|minute)s? for this computer without getting it, so this call was NOT performed\./u.test(text);

export interface ComputerContention {
  position?: number;
  heldForMs?: number;
  estimateMs?: number;
}

const timings = (facts: ComputerContention, held: boolean): string[] => [
  held && facts.heldForMs !== undefined ? `the other thread has had it ${computerWaitDuration(facts.heldForMs)}` : "",
  facts.estimateMs !== undefined ? `recent waits ${computerWaitDuration(facts.estimateMs)}` : "",
].filter(Boolean);
const inBrackets = (parts: string[]): string => (parts.length ? ` (${parts.join("; ")})` : "");

export function computerBusyText(facts: ComputerContention): string {
  const head = `${CONTROL_BUSY_OPENING} This call was not performed. No screen or app state was checked.`;
  const parts = timings(facts, true);
  if (!facts.position) {
    const said = parts.length ? ` ${parts.join("; ").replace(/^t/u, "T")}.` : "";
    return `${head}${said} To check again, take a screenshot instead of ending your turn.`;
  }
  return `${head} This turn is ${ordinal(facts.position)} in line${inBrackets(parts)} and gets it automatically. To keep waiting, take a screenshot.`;
}

/** Queued, but nobody holds the seat at this instant (the turn ahead has not taken it yet). */
export function computerQueuedText(facts: ComputerContention & { position: number }): string {
  return `${CONTROL_NOT_READY_OPENING}, so this call was NOT performed. This turn is ${ordinal(facts.position)} in line${inBrackets(timings(facts, false))} and gets it automatically. ` +
    "No screen or app state was checked. To keep waiting, take a screenshot.";
}
