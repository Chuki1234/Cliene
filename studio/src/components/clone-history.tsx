"use client";

import { useEffect, useState } from "react";

const BACKEND_HTTP = (process.env.NEXT_PUBLIC_BACKEND_WS ?? "ws://localhost:8100").replace(/^ws/, "http");

export type Saved = { id: string; url: string | null; title: string | null; step: string; status: string; fidelity: number | null; updated_at: string };

export const STATUS: Record<string, string> = {
  reading: "Đang đọc trang mẫu", planning: "Đang lên kế hoạch", building: "Đang dựng",
  "handed-over": "Đã bàn giao", finished: "Đã kết thúc", error: "Gặp lỗi",
};

/** Clone mode: saved sessions (Supabase, via the backend), newest first. `null` while loading; `[]` when the
 * store is off or empty; read again when `refresh` changes (another session opened). Shown in the history sidebar — open one to continue where it was. */
export function useCloneSessions(refresh: string): Saved[] | null {
  const [rows, setRows] = useState<Saved[] | null>(null);
  useEffect(() => {
    let alive = true;
    fetch(`${BACKEND_HTTP}/clone/sessions`)
      .then((r) => r.json())
      .then((d) => { if (alive) setRows(d.enabled ? d.sessions ?? [] : []); })
      .catch(() => alive && setRows([]));
    return () => { alive = false; };
  }, [refresh]);
  return rows;
}

export type Kept = { id: string; title: string; step: string; done: boolean; updated_at: string };

/** Creative mode: finished sessions the backend keeps on disk, also those made in another browser. */
export function useCreativeSessions(refresh: string): Kept[] {
  const [rows, setRows] = useState<Kept[]>([]);
  useEffect(() => {
    let alive = true;
    fetch(`${BACKEND_HTTP}/creative/sessions`)
      .then((r) => r.json())
      .then((d) => { if (alive) setRows(d.sessions ?? []); })
      .catch(() => {});
    return () => { alive = false; };
  }, [refresh]);
  return rows;
}

/** The saved conversation of a Clone session, as thread items (answers and Cliene's notices). */
type SavedMessage = { role: "user" | "assistant"; kind: string; text: string; step: string | null;
  payload?: { url?: string; status?: string | null } | null };

export async function savedThread(id: string): Promise<SavedMessage[]> {
  try {
    const r = await fetch(`${BACKEND_HTTP}/clone/sessions/${encodeURIComponent(id)}/messages`);
    const d = await r.json();
    return (d.messages ?? []).filter((m: SavedMessage) => m.kind !== "question")
      .map((m: SavedMessage) => ({ role: m.role, kind: m.kind, text: m.text, step: m.step, payload: m.payload ?? null }));
  } catch {
    return [];
  }
}

// ---------------------------------------------------------------- local persistence (this browser)
// localStorage can be unavailable (private window, blocked storage): every access is guarded.
// Sessions and conversations: lib/sessions.ts.

const DRAFT_KEY = "chromaswarm-clone-draft";

/** The link typed in the Clone form but not sent yet. */
export function loadDraft(): { url: string; owned: boolean } {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (raw) {
      const d = JSON.parse(raw);
      return { url: String(d.url ?? ""), owned: !!d.owned };
    }
  } catch {}
  return { url: "", owned: false };
}

export function saveDraft(url: string, owned: boolean) {
  try {
    if (url) localStorage.setItem(DRAFT_KEY, JSON.stringify({ url, owned }));
    else localStorage.removeItem(DRAFT_KEY);
  } catch {}
}
