"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, ChevronRight, CircleUserRound, Copy, LibraryBig, PanelLeft, Plus, Search, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tip } from "@/components/ui/tooltip";
import { ModeSwitch } from "@/components/mode-switch";
import { PipelineConsole, type Status } from "@/components/pipeline-console";
import { useCloneSessions, useCreativeSessions, STATUS, type Kept, type Saved } from "@/components/clone-history";
import { foldSidebar, go, goBack, goForward, goNew, setSessionMode, useLocalSessions, useNav, useSidebarFolded, type Mode, type SessionRow } from "@/lib/sessions";

const BACKEND_HTTP = (process.env.NEXT_PUBLIC_BACKEND_WS ?? "ws://localhost:8100").replace(/^ws/, "http");
const MODES: { value: Mode; label: string }[] = [{ value: "creative", label: "Creative" }, { value: "clone", label: "Clone" }];

type Row = SessionRow & { sub: string };

const ago = (iso: string) => {
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return "vừa xong";
  if (min < 60) return `${min} phút trước`;
  if (min < 60 * 24) return `${Math.round(min / 60)} giờ trước`;
  return new Date(iso).toLocaleDateString("vi-VN");
};
const hostOf = (url?: string | null) => {
  try {
    return url ? new URL(url).host.replace(/^www\./, "") : null;
  } catch {
    return url ?? null;
  }
};
const fold = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/gi, "d").toLowerCase();

/** This browser's sessions, plus the sessions the backend saved (Clone: all, Creative: finished ones); newest first. */
function merge(local: SessionRow[], saved: Saved[] | null, kept: Kept[]): Row[] {
  const mine = new Set(local.map((r) => r.id));
  const named = new Map(kept.map((k) => [k.id, k.title]));
  const rows: Row[] = local.map((r) => ({ ...r, title: named.get(r.id) ?? r.title, sub: r.error ? "Gặp lỗi" : r.done ? "Đã hoàn chỉnh" : `Bước ${r.stepNo}/12` }));
  for (const s of saved ?? []) {
    if (mine.has(s.id)) continue;
    rows.push({ id: s.id, mode: "clone", title: s.title || hostOf(s.url) || s.id, step: s.step, stepNo: Number(s.step?.slice(1)) || 1,
      done: s.status === "handed-over" || s.status === "finished", error: s.status === "error", url: s.url, score: s.fidelity,
      updated_at: s.updated_at, sub: STATUS[s.status] ?? s.status });
  }
  for (const k of kept) {
    if (mine.has(k.id)) continue;
    rows.push({ id: k.id, mode: "creative", title: k.title, step: k.step, stepNo: Number(k.step.slice(1)) || 12,
      done: k.done, updated_at: k.updated_at, sub: k.done ? "Đã hoàn chỉnh" : "Chưa đạt kiểm tra" });
  }
  return rows.sort((a, b) => b.updated_at.localeCompare(a.updated_at));
}

/** The Studio: sidebar (mode, back / forward, sessions, library) beside the open session. Every session stays:
 * changing mode or session never ends one, and a build goes on in the backend while another session is open. */
export function StudioShell() {
  const { place, canBack, canForward } = useNav();
  const local = useLocalSessions();
  const saved = useCloneSessions(place.id);
  const kept = useCreativeSessions(`${place.id}:${place.library ? 1 : 0}`);
  const folded = useSidebarFolded();
  const [drawer, setDrawer] = useState(false); // phones
  const [status, setStatus] = useState<Status>("connecting");
  const rows = useMemo(() => merge(local, saved, kept), [local, saved, kept]);
  const row = rows.find((r) => r.id === place.id);
  const blank = !row; // nothing sent in it yet

  useEffect(() => {
    if (!drawer) return;
    const close = (e: KeyboardEvent) => { if (e.key === "Escape") setDrawer(false); };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [drawer]);

  const then = (act: () => void) => () => { setDrawer(false); act(); };
  const open = (r: Row) => then(() => go({ id: r.id, mode: r.mode }))();
  const newSession = then(() => (blank ? go({ id: place.id, mode: place.mode }) : goNew(place.mode)));
  const changeMode = (m: Mode) => {
    if (m === place.mode) {
      if (place.library) go({ id: place.id, mode: m });
    } else if (blank) { // an empty session just changes sides
      setSessionMode(place.id, m);
      if (place.library) go({ id: place.id, mode: m });
    } else goNew(m);
    setDrawer(false);
  };

  const arrows = (
    <>
      <IconButton label="Quay lại phiên trước" id="nav-back" disabled={!canBack} onClick={then(goBack)}><ArrowLeft /></IconButton>
      <IconButton label="Tiến tới phiên sau" id="nav-forward" disabled={!canForward} onClick={then(goForward)}><ArrowRight /></IconButton>
    </>
  );
  // In the page's own header while the sidebar is out of sight: folded (wide screens) or a closed drawer (phones).
  const lead = (withMode: boolean) => (
    <div className={`flex shrink-0 items-center gap-1 ${folded ? "" : "md:hidden"}`}>
      <span className="md:hidden"><IconButton label="Mở thanh bên" id="open-panel" onClick={() => setDrawer(true)}><PanelLeft /></IconButton></span>
      <span className="hidden items-center gap-1 md:flex">
        <IconButton label="Mở thanh bên" id="unfold-sidebar" onClick={() => foldSidebar(false)}><PanelLeft /></IconButton>
        {arrows}
      </span>
      {withMode && <div className="ml-1 w-44"><ModeSwitch mode={place.mode} setMode={changeMode} compact id="header-mode" /></div>}
    </div>
  );

  return (
    <div className="flex h-dvh w-full overflow-hidden">
      {drawer && <div className="fixed inset-0 z-30 bg-fg/30 md:hidden" onClick={() => setDrawer(false)} aria-hidden />}
      <aside aria-label="Thanh bên" data-swarm-section="sidebar"
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col gap-3 border-r border-line bg-bg p-3 transition-[transform,visibility] duration-300 motion-reduce:transition-none md:static md:translate-x-0 md:bg-surface/60 ${drawer ? "translate-x-0" : "invisible -translate-x-full md:visible"} ${folded ? "md:hidden" : ""}`}>
        <div className="flex items-center gap-1">
          <span className="md:hidden"><IconButton label="Đóng thanh bên" id="close-panel" onClick={() => setDrawer(false)}><PanelLeft /></IconButton></span>
          <span className="hidden md:block"><IconButton label="Thu gọn thanh bên" id="fold-sidebar" onClick={() => foldSidebar(true)}><PanelLeft /></IconButton></span>
          {arrows}
          <span className="ml-auto flex items-center gap-2 pr-2 font-semibold"><span className="text-accent"><Logo size={20} /></span>Cliene</span>
        </div>
        <ModeSwitch mode={place.mode} setMode={changeMode} compact id="sidebar-mode" />
        <SessionList rows={rows} loading={saved === null} place={place} onOpen={open} onNew={newSession}
          onLibrary={then(() => go({ ...place, library: true }))} />
        <div className="flex items-center gap-3 border-t border-line px-2 pt-3">
          <CircleUserRound className="size-6 shrink-0 text-fg-3" strokeWidth={1.5} aria-hidden />
          <span className="flex min-w-0 flex-col">
            <span className="truncate text-sm font-medium">Khách</span>
            <span className="flex items-center gap-2 text-xs text-fg-2" role="status">
              <span className={`size-2 rounded-full ${status === "open" ? "bg-accent" : status === "closed" ? "bg-danger" : "bg-fg-3"}`} aria-hidden />
              {{ open: "Đã kết nối", connecting: "Đang kết nối", closed: "Mất kết nối" }[status]}
            </span>
          </span>
        </div>
      </aside>

      {place.library && <Library rows={rows.filter((r) => r.done)} loading={saved === null} lead={lead(false)} onOpen={open} onNew={newSession} />}
      {/* Kept running behind the library: its connection and what was typed stay. */}
      <div className={place.library ? "hidden" : "contents"}>
        <PipelineConsole key={place.id} session={place.id} mode={place.mode} setMode={changeMode} known={!blank}
          seen={row?.updated_at} lead={lead} onStatus={setStatus} />
      </div>
    </div>
  );
}

function IconButton({ label, id, onClick, disabled, children }: {
  label: string; id: string; onClick: () => void; disabled?: boolean; children: React.ReactNode;
}) {
  return (
    <Tip label={label} side="bottom">
      <Button variant="ghost" size="icon-lg" type="button" aria-label={label} onClick={onClick} disabled={disabled}
        data-swarm-id={id} data-swarm-role="button" className="text-fg-2 [&_svg]:size-[18px]">{children}</Button>
    </Tip>
  );
}

const navItem = "h-10 min-h-10 w-full justify-start gap-3 rounded-lg px-2 font-normal has-[>svg]:px-2";

function SessionList({ rows, loading, place, onOpen, onNew, onLibrary }: {
  rows: Row[]; loading: boolean; place: { id: string; library?: boolean }; onOpen: (r: Row) => void; onNew: () => void; onLibrary: () => void;
}) {
  const [find, setFind] = useState("");
  const [closed, setClosed] = useState<Record<string, boolean>>({});
  const q = fold(find.trim());
  const shown = q ? rows.filter((r) => fold(`${r.title} ${r.url ?? ""}`).includes(q)) : rows;
  return (
    <>
      <div className="flex flex-col gap-0.5">
        <Button variant="ghost" type="button" onClick={onNew} data-swarm-id="restart-session" data-swarm-role="button" className={navItem}><Plus aria-hidden />Phiên mới</Button>
        <label className="flex h-10 items-center gap-3 rounded-lg px-2 text-sm focus-within:bg-elevated focus-within:ring-2 focus-within:ring-accent hover:bg-accent-soft">
          <Search className="size-4 shrink-0" aria-hidden />
          <span className="sr-only">Tìm phiên</span>
          <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Tìm phiên" data-swarm-id="find-session" data-swarm-role="input"
            className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-fg" />
        </label>
        <Button variant="ghost" type="button" onClick={onLibrary} aria-current={place.library ? "page" : undefined} data-swarm-id="open-library" data-swarm-role="button"
          className={`${navItem} ${place.library ? "bg-surface font-medium" : ""}`}><LibraryBig aria-hidden />Thư viện của bạn</Button>
      </div>
      <nav aria-label="Lịch sử phiên" className="-mx-1 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-1 pt-1">
        {MODES.map((m) => {
          const list = shown.filter((r) => r.mode === m.value).slice(0, 50);
          const isOpen = !!q || !closed[m.value];
          return (
            <section key={m.value} aria-label={`Phiên ${m.label}`}>
              <Button variant="ghost" type="button" aria-expanded={isOpen} onClick={() => setClosed((c) => ({ ...c, [m.value]: isOpen }))}
                data-swarm-id={`group-${m.value}`} data-swarm-role="button" className="h-8 min-h-8 w-full justify-start gap-1 rounded-lg px-2 text-xs text-fg-2 has-[>svg]:px-2">
                {m.label}<ChevronRight className="chev size-3.5" aria-hidden />
              </Button>
              {isOpen && (list.length ? (
                <ul className="flex flex-col gap-0.5">
                  {list.map((r) => {
                    const here = r.id === place.id && !place.library;
                    return (
                      <li key={r.id}>
                        <Button variant="ghost" type="button" onClick={() => onOpen(r)} aria-current={here ? "page" : undefined}
                          data-swarm-id={`open-session-${r.id}`} data-swarm-role="button"
                          className={`h-auto w-full flex-col items-stretch justify-start gap-0.5 rounded-lg px-2 py-2 text-left ${here ? "bg-elevated shadow-card" : ""}`}>
                          <span className={`truncate text-sm ${here ? "font-medium" : "font-normal"}`}>{r.title}</span>
                          <span className="truncate text-xs font-normal text-fg-2">{r.sub} · {ago(r.updated_at)}</span>
                        </Button>
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <p className="px-2 py-1 text-xs leading-relaxed text-fg-3">
                  {q ? "Không có phiên nào khớp." : m.value === "clone" && loading ? "Đang tải…" : `Chưa có phiên ${m.label} nào.`}
                </p>
              ))}
            </section>
          );
        })}
      </nav>
    </>
  );
}

/** The finished pages of both modes; one opens its own session at its current result. */
function Library({ rows, loading, lead, onOpen, onNew }: {
  rows: Row[]; loading: boolean; lead: React.ReactNode; onOpen: (r: Row) => void; onNew: () => void;
}) {
  return (
    <main className="flex min-w-0 flex-1 flex-col" data-swarm-section="library">
      <header className="flex h-14 shrink-0 items-center gap-2 border-b border-line px-2 sm:px-4">
        {lead}<h1 className="px-2 font-semibold">Thư viện của bạn</h1>
      </header>
      <div className="flex-1 overflow-y-auto px-4 py-8 sm:px-8">
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-6">
          {rows.length ? (
            <>
              <p className="text-sm text-fg-2">{rows.length} trang đã hoàn chỉnh. Bấm vào một trang để mở lại đúng phiên chat và kết quả hiện tại.</p>
              <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {rows.map((r) => (
                  <li key={r.id}>
                    <Button variant="choice" type="button" onClick={() => onOpen(r)} data-swarm-id={`library-${r.id}`} data-swarm-role="button"
                      className="h-full w-full flex-col items-stretch justify-start gap-0 overflow-hidden rounded-2xl p-0">
                      <Thumb row={r} />
                      <span className="flex flex-col gap-1 p-4">
                        <span className="line-clamp-2 font-medium leading-snug">{r.title}</span>
                        <span className="text-xs font-normal text-fg-2">
                          {r.mode === "clone" ? "Clone" : "Creative"}{r.score != null && ` · giống ${Math.round(r.score)}%`} · {ago(r.updated_at)}
                        </span>
                      </span>
                    </Button>
                  </li>
                ))}
              </ul>
            </>
          ) : loading ? <p className="text-sm text-fg-2">Đang tải…</p> : (
            <div className="flex flex-col items-start gap-4 py-8">
              <p className="max-w-[56ch] text-fg-2">Chưa có trang nào hoàn chỉnh. Khi Cliene bàn giao một trang, trang đó tự có mặt ở đây.</p>
              <Button type="button" onClick={onNew} data-swarm-id="library-new" data-swarm-role="button"><Plus aria-hidden />Phiên mới</Button>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}

/** The finished page's first screen (backend `previews.py`) over the mode's mark, which shows until it is there. */
function Thumb({ row }: { row: Row }) {
  const [missing, setMissing] = useState(false);
  const Mark = row.mode === "clone" ? Copy : Sparkles;
  return (
    <span className="relative grid aspect-[16/10] w-full place-items-center overflow-hidden border-b border-line bg-surface text-fg-3">
      <Mark className="size-8" strokeWidth={1.5} aria-hidden />
      {!missing && (
        // eslint-disable-next-line @next/next/no-img-element -- a screenshot served by the local backend
        <img src={`${BACKEND_HTTP}/sessions/${encodeURIComponent(row.id)}/preview?v=${encodeURIComponent(row.updated_at)}`} alt=""
          loading="lazy" onError={() => setMissing(true)} className="absolute inset-0 size-full object-cover object-top" />
      )}
    </span>
  );
}

function Logo({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden>
      <path d="m12 2 9 5v10l-9 5-9-5V7l9-5Z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="m3 7 9 5 9-5M12 12v10" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
    </svg>
  );
}
