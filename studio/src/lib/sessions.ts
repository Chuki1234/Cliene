/** The Studio's sessions in this browser: which one is open (with back / forward), the list for the sidebar and
 * the library, and each conversation as shown. Nobody has to sign in: a guest's sessions live here, not in the
 * database. Storage can be unavailable (private window, full): every access is guarded, memory keeps the rest. */
import { useSyncExternalStore } from "react";

export type Mode = "creative" | "clone";
/** One place the user was: a session, or the library opened from that session. */
export type Place = { id: string; mode: Mode; library?: boolean };
type Nav = { stack: Place[]; pos: number };
export type SessionRow = {
  id: string; mode: Mode; title: string; step: string; stepNo: number;
  /** The page was handed over at least once: it is in the library, also while it is being refined. */
  done: boolean; error?: boolean; url?: string | null; thumb?: string | null; score?: number | null; updated_at: string;
};

function createStore<T>(key: string, area: () => Storage, server: T, first: () => T) {
  let value: T | undefined;
  const subs = new Set<() => void>();
  const read = (): T | null => {
    try {
      const raw = area().getItem(key);
      return raw ? (JSON.parse(raw) as T) : null;
    } catch {
      return null;
    }
  };
  const write = (v: T) => {
    value = v;
    try {
      area().setItem(key, JSON.stringify(v));
    } catch {}
  };
  const get = (): T => {
    if (value === undefined) {
      const saved = read();
      if (saved) value = saved;
      else write(first());
    }
    return value as T;
  };
  const onStorage = (e: StorageEvent) => {
    if (e.key !== key) return;
    value = read() ?? value;
    subs.forEach((f) => f());
  };
  return {
    get,
    /** Another tab may have written since: the change is made on what is stored now. */
    update(change: (v: T) => T) {
      const before = read() ?? get();
      const after = change(before);
      if (after === before) return;
      write(after);
      subs.forEach((f) => f());
    },
    use: () => useSyncExternalStore(
      (f) => {
        subs.add(f);
        if (subs.size === 1) window.addEventListener("storage", onStorage);
        return () => { subs.delete(f); if (!subs.size) window.removeEventListener("storage", onStorage); };
      },
      get, () => server),
  };
}

const LAST = "chromaswarm-session"; // the session a new tab opens with
const LAST_MODE = "chromaswarm-mode";
const newSessionId = () => `s-${Date.now().toString(36)}`;

const index = createStore<SessionRow[]>("cliene-sessions", () => localStorage, [], () => []);
export const useLocalSessions = index.use;

/** Add or refresh a session in the list. It moves to the top only when something happened in it, not when opened. */
export function rememberSession(row: Omit<SessionRow, "updated_at">, seen?: string) {
  index.update((rows) => {
    const old = rows.find((r) => r.id === row.id);
    const next: SessionRow = { ...row, done: row.done || !!old?.done, thumb: row.thumb ?? old?.thumb,
      updated_at: old?.updated_at ?? seen ?? new Date().toISOString() };
    if (old && (Object.keys(next) as (keyof SessionRow)[]).every((k) => (next[k] ?? null) === (old[k] ?? null))) return rows;
    if (old && (old.step !== next.step || old.done !== next.done)) next.updated_at = new Date().toISOString();
    return [next, ...rows.filter((r) => r.id !== row.id)];
  });
}

/** The user sent something in this session. */
export const touchSession = (id: string) =>
  index.update((rows) => rows.map((r) => (r.id === id ? { ...r, updated_at: new Date().toISOString() } : r)));

// ---------------------------------------------------------------- where the user is (per tab)
function firstPlace(): Nav {
  let id = newSessionId();
  let mode: Mode = "creative";
  try {
    id = localStorage.getItem(LAST) || id;
    mode = localStorage.getItem(LAST_MODE) === "clone" ? "clone" : "creative";
  } catch {}
  return { stack: [{ id, mode: index.get().find((r) => r.id === id)?.mode ?? mode }], pos: 0 };
}

const SERVER_NAV: Nav = { stack: [{ id: "", mode: "creative" }], pos: 0 };
const nav = createStore<Nav>("cliene-nav", () => sessionStorage, SERVER_NAV, firstPlace);
const MAX_PLACES = 50;

const here = (n: Nav) => n.stack[n.pos];
function move(change: (n: Nav) => Nav) {
  nav.update(change);
  const at = here(nav.get());
  try {
    localStorage.setItem(LAST, at.id);
    localStorage.setItem(LAST_MODE, at.mode);
  } catch {}
}

export function useNav() {
  const n = nav.use();
  return { place: here(n), canBack: n.pos > 0, canForward: n.pos < n.stack.length - 1 };
}

/** Go to a new place: what was ahead is dropped, as in a browser. */
export const go = (to: Place) => move((n) => {
  const at = here(n);
  if (at.id === to.id && !at.library === !to.library && at.mode === to.mode) return n;
  const stack = [...n.stack.slice(0, n.pos + 1), to].slice(-MAX_PLACES);
  return { stack, pos: stack.length - 1 };
});
export const goNew = (mode: Mode) => go({ id: newSessionId(), mode });
export const goBack = () => move((n) => (n.pos > 0 ? { ...n, pos: n.pos - 1 } : n));
export const goForward = () => move((n) => (n.pos < n.stack.length - 1 ? { ...n, pos: n.pos + 1 } : n));
/** The mode of a session everywhere it appears: nothing was sent yet, or the backend says which it is. */
export const setSessionMode = (id: string, mode: Mode) => move((n) =>
  n.stack.every((p) => p.id !== id || p.mode === mode) ? n
    : { ...n, stack: n.stack.map((p) => (p.id === id ? { ...p, mode } : p)) });

// ---------------------------------------------------------------- the sidebar, open or folded (wide screens)
const sidebar = createStore<{ folded: boolean }>("cliene-sidebar", () => localStorage, { folded: false }, () => ({ folded: false }));
export const useSidebarFolded = () => sidebar.use().folded;
export const foldSidebar = (folded: boolean) => sidebar.update(() => ({ folded }));

// ---------------------------------------------------------------- conversations
const THREAD = (id: string) => `cliene-thread:${id}`;
const OLD_THREAD = (id: string) => `chromaswarm-clone-thread:${id}`; // Clone threads kept before Creative had them
const KEPT = ["user", "assistant", "question", "page", "motion", "analysis", "brief", "sketch"];
const MAX_ITEMS = 200;

type Kept = { kind: string };

/** A session's conversation as it was shown, oldest first. */
export function loadThread<T extends Kept>(id: string): T[] {
  try {
    const raw = localStorage.getItem(THREAD(id)) ?? localStorage.getItem(OLD_THREAD(id));
    const items = raw ? JSON.parse(raw) : [];
    return Array.isArray(items) ? items : [];
  } catch {
    return [];
  }
}

/** Questions keep only their words: the live one always comes from the backend. */
const slim = (it: Kept) => {
  const q = (it as { q?: { key: string; kind: string; text: string } }).q;
  return it.kind === "question" && q ? { ...it, q: { key: q.key, kind: q.kind, text: q.text } } : it;
};

export function saveThread(id: string, items: Kept[]) {
  const data = JSON.stringify(items.filter((it) => KEPT.includes(it.kind)).slice(-MAX_ITEMS).map(slim));
  // Full: the conversations untouched for longest make room (the backend still has those sessions).
  const oldest = index.get().filter((r) => r.id !== id).sort((a, b) => a.updated_at.localeCompare(b.updated_at));
  for (;;) {
    try {
      localStorage.setItem(THREAD(id), data);
      localStorage.removeItem(OLD_THREAD(id));
      return;
    } catch {
      const drop = oldest.shift();
      if (!drop) return;
      try {
        localStorage.removeItem(THREAD(drop.id));
        localStorage.removeItem(OLD_THREAD(drop.id));
      } catch {
        return;
      }
    }
  }
}
