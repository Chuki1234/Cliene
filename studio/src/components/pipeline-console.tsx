"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Globe } from "lucide-react";
import { SketchCard, type SketchResult } from "@/components/sketch-card";
import { ReferenceInspection, type InspectionSummary } from "@/components/reference-inspection";
import { BuildPanel } from "@/components/build-panel";
import { useAttachments } from "@/components/attachments";
import { ChatComposer } from "@/components/chat-composer";
import { PhotoChoices, type FoundPhoto } from "@/components/photo-choices";
import type { WebSearchMode } from "@/components/chat-attachments";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { Progress } from "@/components/ui/progress";
import { Disclosure } from "@/components/ui/disclosure";
import { Tip } from "@/components/ui/tooltip";
import { ModeSwitch } from "@/components/mode-switch";
import { savedThread, saveDraft as saveCloneDraft } from "@/components/clone-history";
import { loadThread, rememberSession, saveThread, setSessionMode, touchSession, useSidebarFolded, type Mode } from "@/lib/sessions";
import { CloneSource, QuestionCard, type Answer, type Question } from "@/components/question-card";

const BACKEND_WS = process.env.NEXT_PUBLIC_BACKEND_WS ?? "ws://localhost:8100";

// What each pipeline step means for the user, in their words (ids stay the backend's B1..B12).
const STEPS: { id: string; label: string; phase: string; subs?: string[] }[] = [
  { id: "B1", label: "Lắng nghe ý tưởng", phase: "Thấu hiểu" },
  { id: "B2", label: "Chọn trang làm trước", phase: "Thấu hiểu" },
  { id: "B3", label: "Phong cách & khách hàng", phase: "Thấu hiểu" },
  { id: "B4", label: "Ảnh, logo & trang mẫu", phase: "Thấu hiểu" },
  { id: "B5", label: "Màu, chữ & khoảng cách", phase: "Lên kế hoạch" },
  { id: "B6", label: "Bố cục từng phần", phase: "Lên kế hoạch" },
  { id: "B7", label: "Bạn duyệt kế hoạch", phase: "Lên kế hoạch" },
  { id: "B8", label: "Cài đặt giao diện", phase: "Dựng trang" },
  { id: "B9", label: "Dựng từng phần trang", phase: "Dựng trang" },
  { id: "B10", label: "Ghép trang hoàn chỉnh", phase: "Dựng trang" },
  { id: "B11", label: "Kiểm tra & chấm điểm", phase: "Hoàn thiện" },
  { id: "B12", label: "Bàn giao cho bạn", phase: "Hoàn thiện" },
];
type Step = (typeof STEPS)[number];

// Clone runs the same 12 steps, but the first four read the reference page instead of asking questions.
const CLONE_STEPS: Step[] = [
  { id: "B1", label: "Đọc URL & phân tích", phase: "Đọc trang mẫu" },
  { id: "B2", label: "Tách phần & kiểm tra hiệu ứng", phase: "Đọc trang mẫu",
    subs: ["Master dò từng component theo section: khung, màu, chữ và hình", "Kiểm tra hiệu ứng: Playwright cuộn, rê chuột, đo thời gian"] },
  { id: "B3", label: "Phong cách từ trang mẫu", phase: "Đọc trang mẫu" },
  { id: "B4", label: "Font, ngôn ngữ & ảnh", phase: "Đọc trang mẫu" },
  { id: "B5", label: "Hệ màu, chữ & khoảng cách", phase: "Thiết kế" },
  { id: "B6", label: "Chọn layout từng phần", phase: "Thiết kế" },
  { id: "B7", label: "Bạn duyệt kế hoạch", phase: "Thiết kế" },
  { id: "B8", label: "Chuẩn bị khung & token", phase: "Dựng trang" },
  { id: "B9", label: "Dựng wireframe", phase: "Dựng trang",
    subs: ["Cursor section → tổ chữ / nút / ảnh → cursor từng component", "Tinh chỉnh từng component theo trang mẫu, nhập về"] },
  { id: "B10", label: "Tô màu & điền nội dung", phase: "Dựng trang" },
  { id: "B11", label: "Kiểm tra & nghiệm thu 1:1", phase: "Hoàn thiện",
    subs: ["Master QA: 4 bài kiểm tra", "Master Cursor so 1:1 từng component với link gốc"] },
  { id: "B12", label: "Bàn giao template", phase: "Hoàn thiện" },
];

// One click from the empty screen: a complete prompt goes straight to the plan (agents/brief.py).
const EXAMPLES: { tag: string; text: string }[] = [
  { tag: "Bán hàng", text: "Landing page bán nến thơm handmade, phong cách sang trọng, nền kem, màu xanh rêu, khách văn phòng 25-35 tuổi, muốn họ bấm Đặt mua" },
  { tag: "Đặt lịch", text: "Trang đặt lịch spa, tông tối sang trọng, muốn khách bấm Đặt lịch ngay" },
  { tag: "SaaS", text: "Landing page cho phần mềm quản lý dự án, giao diện hiện đại, nền tối, nút Dùng thử miễn phí" },
  { tag: "Thời trang", text: "Web bán giày sneaker cho sinh viên, phong cách cá tính, nhiều sản phẩm" },
];

export type PipelineState = {
  step: string;
  mode: "creative" | "clone" | null;
  clone: {
    url: string; owned: boolean; title: string | null; notes: string[];
    motion_report?: MotionReport | null;
    inspection?: InspectionSummary | null;
    analysis?: string | null;
    brief?: string | null;
    spec?: CloneSpec | null;
    sketch?: SketchResult | null;
    sketch_built?: SketchResult | null;
  } | null;
  session_id: string;
  design_md: string | null;
  product_md: string | null;
  plan_md: string | null;
  pillars: Record<string, string | null>;
  sections_planned: string[];
  sections_done: string[];
  sections_checked: string[];
  preview_url: string | null;
  token_changes: string[];
  open_findings: string[];
  build_error: string | null;
  qa_passed: boolean;
  qa_summary: string | null;
  qa_failures: string[];
  design_score: number | null;
  clone_fidelity?: number | null;
  clone_fidelity_notes?: string[];
  clone_compare?: CompareResult | null;
  clone_verdict?: CloneVerdict | null;
  compare_rounds?: number;
  factory_log?: string[];
  design_critique: string[];
  heal_history: { iteration: number; failures: string[] }[];
  heal_rules: string[];
  escalated_to_user: boolean;
  section_reviews?: Record<string, { name: string; files: string[]; ok: boolean; score: number; issues: string[]; fixed: number; tries: number; first_score: number }>;
  page_routes: Record<string, string>;
  motion_effects: string[];
  handover_closed: boolean;
};

export type { SketchResult } from "@/components/sketch-card";

/** clone/spec.py: what the rebuild copies / replaces / skips, item by item; the user changes it at B7. */
export type CloneSpec = {
  items: { id: string; kind: string; section: string | null; action: string; why: string; replace_with: string; data: Record<string, unknown> }[];
  goal: string | null;
  overrides: Record<string, string>;
};

export type MotionReport = {
  has_motion: boolean; steps?: number; hovered?: number; libs?: string[]; unsupported?: string[]; error?: string;
  items: { effect: string; section: string; label: string; how: string; params: Record<string, number | string> }[];
};
export type CompareSection = {
  id: string; name: string; score: number; parts: Record<string, number>; matched: number;
  diffs: string[]; effects_missing: string[]; ref_height: number; built_height: number;
  ref_image: string | null; built_image: string | null;
};
/** clone/verdict.py: Master QA's verdict on a Clone — every criterion measured against its threshold. */
export type CloneVerdict = {
  status: "success" | "close" | "failed"; title: string; next_steps: string[];
  qa_passed: boolean; qa_failures: string[]; passed: number; total: number; pct: number;
  sections: { id: string; name: string; passed: number; total: number; failed: string[] }[];
  indicators: { key: string; label: string; value: number | null; detail: string }[];
};
export type CompareResult = { total: number; rounds: number; tuned: number; sections: CompareSection[] };

type Snapshot = {
  state: PipelineState;
  question: Question | null;
  notice: string | null;
  finished: boolean;
  missing: string[];
  tools: string[];
  clarity_score: number;
  running: boolean;
  /** Why the AI is paused (402 credit used up, 401 bad key); null when it works. */
  ai_down?: string | null;
  /** Files sent from the chat bar are stored (Supabase configured). */
  cloud_files?: boolean;
  web_search?: boolean; // the backend can search the web (an OpenRouter model is configured)
};
type Source = { title: string; url: string };

export type Status = "connecting" | "open" | "closed";
/** The conversation as the user reads it, oldest first. Questions stay in place once answered. */
type Item =
  | { kind: "user"; text: string; web?: boolean }
  // live = a progress notice while Cliene works (no question waiting): shown inside that step's activity block.
  // sources = the pages a web search answer came from.
  | { kind: "assistant"; text: string; tone?: "error"; step?: string; live?: boolean; at?: number; sources?: Source[]; photos?: FoundPhoto[] }
  | { kind: "question"; sig: string; q: Question; note: string | null }
  | { kind: "motion"; report: MotionReport }
  | { kind: "inspection"; report: InspectionSummary }
  | { kind: "analysis"; text: string }
  | { kind: "brief"; text: string }
  | { kind: "sketch"; stage: "read" | "built"; result: SketchResult }
  // Clone: the finished page's permanent link (backend /sessions/<id>/page), sent once per finished build.
  | { kind: "page"; text: string; url: string; status?: string | null };

// Gate keys from the backend (pipeline_state.missing_for_exit) in the user's words.
const NEEDS: Record<string, string> = {
  mode: "Chọn Creative hoặc Clone", raw_prompt: "Mô tả trang web bạn muốn", domain: "Xác định lĩnh vực",
  clone_url: "Link trang mẫu", clone_analysis: "Đọc trang mẫu", sitemap: "Danh sách trang", selected_page: "Chọn trang làm trước",
  "pillar:theme": "Phong cách", "pillar:layout": "Bố cục", "pillar:color": "Tông màu", "pillar:margins": "Độ thoáng",
  "pillar:scope": "Khách hàng & nút chính", assets_confirmed: "Ảnh, logo (hoặc bỏ qua)", design_md: "Bộ nhận diện",
  product_md: "Mô tả sản phẩm", plan_md: "Kế hoạch bố cục", user_approval: "Bạn duyệt kế hoạch",
  design_system: "Cài đặt giao diện", sections_planned: "Danh sách phần trang", integrated: "Ghép trang", qa_passed: "Qua kiểm tra chất lượng",
};
// Clone asks only for the link; everything else is read from the reference page.
const CLONE_NEEDS: Record<string, string> = {
  raw_prompt: "Dán link trang mẫu", domain: "Nhận loại trang (tự động)", "pillar:scope": "Đối tượng (tự động)",
};
const needLabel = (k: string, clone = false) =>
  (clone ? CLONE_NEEDS[k] : undefined) ?? NEEDS[k] ?? (k.startsWith("write:") ? `Dựng phần “${k.slice(6)}”` : k.startsWith("check:") ? `Kiểm tra phần “${k.slice(6)}”` : k);

const PROGRESS_KEY = "chromaswarm-progress"; // the steps panel stays as the user left it (wide screens)
const wide = () => typeof window !== "undefined" && window.matchMedia("(min-width: 1024px)").matches;
function savedProgress(): boolean {
  try {
    return wide() && localStorage.getItem(PROGRESS_KEY) !== "closed";
  } catch {
    return wide();
  }
}

const sigOf = (s: Snapshot) => (s.question ? `${s.state.step}|${s.question.key}|${s.question.text}` : "");

/** Lines the backend kept that this browser's copy lacks (sent from another tab, answered while away). */
function notIn(local: Item[], lines: Item[]): Item[] {
  const key = (it: Item) => (it.kind === "user" || it.kind === "assistant" ? `${it.kind}|${it.text}` : "");
  const have = new Map<string, number>();
  for (const it of local) have.set(key(it), (have.get(key(it)) ?? 0) + 1);
  return lines.filter((it) => {
    const n = have.get(key(it)) ?? 0;
    have.set(key(it), n - 1);
    return n <= 0;
  });
}

/** One session, Creative or Clone. The shell mounts a new one (key = session id) for each session opened. */
export function PipelineConsole({ session, mode, setMode, known, seen, lead, onStatus }: {
  session: string; mode: Mode;
  /** On the empty screen: picks the side; in a running session: opens the other mode beside it. */
  setMode: (m: Mode) => void;
  /** Something was already sent in it: opening shows a loading line, not the empty screen. */
  known: boolean;
  seen?: string;
  /** The sidebar's controls, for this header while the sidebar is out of sight. */
  lead: (withMode: boolean) => React.ReactNode;
  onStatus: (s: Status) => void;
}) {
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [status, setStatus] = useState<Status>("connecting");
  const [busy, setBusy] = useState(false);
  const [webSearch, setWebSearch] = useState(false); // composer mode: stays on until the user turns it off
  const [picked, setPicked] = useState<string[]>([]);
  const [searching, setSearching] = useState(false); // a web search answer is on its way
  const [items, setItems] = useState<Item[]>([]);
  const [progressOpen, setProgressOpen] = useState(false); // steps panel: beside the thread on wide screens, a drawer below
  const folded = useSidebarFolded();
  const wsRef = useRef<WebSocket | null>(null);
  const lastSig = useRef("");
  const lastNote = useRef<string | null>(null);
  const motionShown = useRef(false); // the B2 effect-check report goes into the thread once
  const inspectionShown = useRef(false);
  const threadRestored = useRef(false); // the saved conversation is loaded once per opening
  const replayed = useRef<Item[]>([]); // the backend's own copy of the chat, sent before the first state
  const analysisShown = useRef(false); // and the top-down analysis
  const briefShown = useRef(false); // and the build team's preparation sheet (CLONE_BRIEF.md)
  const sketchShown = useRef({ read: false, built: false }); // and the sketches (B2 reading, B10 rebuild)
  const endRef = useRef<HTMLDivElement>(null);
  const assetsInUse = busy || !!snap?.running || ["B8", "B9", "B10", "B11"].includes(snap?.state.step ?? "");
  const assetTools = useAttachments(session || undefined, assetsInUse || !!snap?.state.handover_closed,
    assetsInUse ? "Có thể xóa file đã gửi khi Cliene xử lý xong bước hiện tại." : null);

  const draft = assetTools.text;
  const setDraft = assetTools.setText;
  const send = (payload: object) => wsRef.current?.send(JSON.stringify(payload));

  useEffect(() => {
    if (!session) return; // server render: the browser knows which session is open
    const sid = session;
    replayed.current = [];
    const ws = new WebSocket(`${BACKEND_WS}/ws/session/${sid}`);
    wsRef.current = ws;
    ws.onopen = () => {
      if (wsRef.current !== ws) return;
      setStatus("open");
      setProgressOpen(savedProgress());
    };
    ws.onclose = () => { 
      if (wsRef.current !== ws) return;
      setStatus("closed");
      if (!threadRestored.current) { // no backend: the conversation can still be read
        threadRestored.current = true;
        setItems(loadThread<Item>(sid));
      }
    };
    ws.onmessage = (ev) => {
      if (wsRef.current !== ws) return;
      const msg = JSON.parse(ev.data);
      if (msg.type === "state") {
        const s = msg as Snapshot;
        setSnap(s);
        if (!threadRestored.current) {
          // First state after (re)connecting: the session gets its conversation back.
          threadRestored.current = true;
          if (s.state?.mode) setSessionMode(sid, s.state.mode);
          {
            // This browser's copy first (instant, no database), then what only the backend has.
            const kept = loadThread<Item>(sid);
            const sig = sigOf(s);
            const local = [...kept.filter((x) => x.kind !== "question" || x.sig !== sig), ...notIn(kept, replayed.current)];
            const last = local.findLast((x) => x.kind === "assistant");
            if (last?.kind === "assistant" && last.text === s.notice) lastNote.current = s.notice;
            if (local.length) {
              setItems((it) => [...local, ...it]);
              motionShown.current = local.some((x) => x.kind === "motion");
              inspectionShown.current = local.some((x) => x.kind === "inspection");
              analysisShown.current = local.some((x) => x.kind === "analysis");
              briefShown.current = local.some((x) => x.kind === "brief");
              sketchShown.current = { read: local.some((x) => x.kind === "sketch" && x.stage === "read"),
                                      built: local.some((x) => x.kind === "sketch" && x.stage === "built") };
            } else if (s.state?.mode === "clone" && s.state.step !== "B1") {
              savedThread(sid).then((rows) => {
                const restored: Item[] = rows.length
                  ? rows.map((r): Item => (r.role === "user" ? { kind: "user", text: r.text }
                      : r.kind === "page_link" && r.payload?.url ? { kind: "page", text: r.text, url: r.payload.url, status: r.payload.status }
                      : { kind: "assistant", text: r.text, step: r.step ?? undefined, live: true }))
                  : s.state.clone?.url ? [{ kind: "user", text: s.state.clone.url }] : [];  // at least the link sent
                if (restored.length) setItems((it) => [...restored, ...it]);
              });
            }
          }
        }
        setBusy(false);
        const sig = sigOf(s);
        if (sig && sig !== lastSig.current) {
          lastSig.current = sig;
          lastNote.current = s.notice;
          // The mode choice lives on the empty screen, not in the thread.
          if (s.question!.kind !== "mode") setItems((it) => [...it, { kind: "question", sig, q: s.question!, note: s.notice }]);
        } else if (s.notice && s.notice !== lastNote.current) {
          lastNote.current = s.notice; // same question, new remark ("chưa hiểu rõ…", "đã ghi lại…")
          const live = s.running || !s.question;
          setItems((it) => [...it, { kind: "assistant", text: s.notice!, step: s.state.step, live, at: Date.now() }]);
        }
        const inventory = s.state?.clone?.inspection;
        if (inventory && !inspectionShown.current) {
          inspectionShown.current = true;
          setItems(it => [...it, { kind: "inspection", report: inventory }]);
        }
        const mr = s.state?.clone?.motion_report;
        if (mr && !motionShown.current) {
          motionShown.current = true;
          setItems((it) => [...it, { kind: "motion", report: mr }]);
        }
        const an = s.state?.clone?.analysis;
        if (an && !analysisShown.current) {
          analysisShown.current = true;
          setItems((it) => [...it, { kind: "analysis", text: an }]);
        }
        for (const stage of ["read", "built"] as const) {
          const sk = stage === "read" ? s.state?.clone?.sketch : s.state?.clone?.sketch_built;
          if (sk && !sk.error && !sketchShown.current[stage]) {
            sketchShown.current[stage] = true;
            setItems((it) => [...it, { kind: "sketch", stage, result: sk }]);
          }
        }
        const br = s.state?.clone?.brief;
        if (br && !briefShown.current) {
          briefShown.current = true;
          setItems((it) => [...it, { kind: "brief", text: br }]);
        } else if (br) {  // the spec changed at B7: the sheet in the thread shows the new version
          setItems((it) => it.map((x) => (x.kind === "brief" && x.text !== br ? { ...x, text: br } : x)));
        }
      } else if (msg.type === "page_link") {
        setItems((it) => it.some((x) => x.kind === "page" && x.text === msg.text) ? it
          : [...it, { kind: "page", text: msg.text, url: msg.url, status: msg.status }]);
      } else if (msg.type === "chat") {
        const web = msg.web === true;
        if (Array.isArray(msg.picked)) setPicked(msg.picked);  // the photos chosen for the page (developer/photo_search.py)
        const line: Item = msg.role === "user" ? { kind: "user", text: msg.text, web }
          : { kind: "assistant", text: msg.text, sources: Array.isArray(msg.sources) ? msg.sources : undefined,
              photos: Array.isArray(msg.photos) && msg.photos.length ? msg.photos : undefined };
        if (msg.replay) { // the conversation so far, merged with this browser's copy at the first state
          if (msg.text) replayed.current.push(line);
          return;
        }
        if (msg.text) setItems((it) => [...it, line]);
        setSearching(msg.role === "user" && web);
        // user echo: the reply is on its way. Cliene's reply: done — an answer to a question ("Bento là gì?")
        // comes with no new state, so waiting for one would leave the composer locked.
        setBusy(msg.role === "user");
      } else if (msg.type === "submission_ack") {
        window.dispatchEvent(new CustomEvent("chromaswarm-submission-ack", {detail: msg.id}));
      } else if (msg.type === "error") {
        setBusy(false);
        setSearching(false);
        setItems((it) => [...it, { kind: "assistant", tone: "error", text: `${msg.message} Bạn gửi lại giúp mình nhé.` }]);
      }
    };
    return () => {
      ws.onopen = null; ws.onclose = null; ws.onmessage = null;
      if (wsRef.current === ws) wsRef.current = null;
      ws.close();
    };
  }, [session]);

  useEffect(() => { onStatus(status); }, [status, onStatus]);

  const acknowledgeSubmission = assetTools.acknowledge;
  useEffect(() => {
    const ack = (event: Event) => { void acknowledgeSubmission((event as CustomEvent<string>).detail); };
    window.addEventListener("chromaswarm-submission-ack", ack);
    return () => window.removeEventListener("chromaswarm-submission-ack", ack);
  }, [acknowledgeSubmission]);
  const dispatched = useRef<string | null>(null);
  useEffect(() => {
    if (status === "open" && assetTools.outbox && dispatched.current !== assetTools.outbox) {
      dispatched.current = assetTools.outbox;
      wsRef.current?.send(JSON.stringify({type: "submission", id: assetTools.outbox}));
    }
  }, [status, assetTools.outbox]);

  useLayoutEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [items, busy, snap?.state.sections_checked?.length, snap?.state.qa_summary]);

  useEffect(() => {
    if (!progressOpen) return;
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !wide()) setProgressOpen(false); // on a wide screen the panel is part of the layout
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [progressOpen]);

  const toggleProgress = () => {
    const next = !progressOpen;
    setProgressOpen(next);
    if (wide()) {
      try {
        localStorage.setItem(PROGRESS_KEY, next ? "open" : "closed");
      } catch {}
    }
  };

  // Keep the conversation in this browser (both modes): a refresh, or coming back to the session, shows it again.
  const loaded = !!snap;
  useEffect(() => {
    if (loaded && items.some((it) => it.kind !== "question")) saveThread(session, items);
  }, [items, loaded, session]);

  const question = snap?.question ?? null;
  const step = snap?.state.step ?? "B1";
  // A Clone session past B1 (its link sent, Cliene reading or building) is never the empty screen, even before
  // its conversation is back after a refresh.
  const clonePastLink = snap?.state.mode === "clone" && snap.state.step !== "B1";
  const opening = known && !snap && status !== "closed"; // a session with a past, its state still on the way
  const empty = !opening && items.length === 0 && (!question || question.kind === "mode") && !clonePastLink;
  const cloneMode = snap ? snap.state.mode === "clone" : !empty && mode === "clone";
  const cloneView = cloneMode || (empty && mode === "clone");  // the tracker follows the switch on the empty screen
  const steps = cloneView ? CLONE_STEPS : STEPS;
  const stepIdx = steps.findIndex((s) => s.id === step);
  // Clone fills its own form; every other question accepts plain chat (answers, questions, changes of mind).
  // At handover a Clone takes plain text too: it is feedback to refine the page.
  const cloneRefine = cloneMode && question?.kind === "handover";
  const chatOpen = status === "open" && (cloneRefine || (!cloneMode && question?.kind !== "clone_source"));
  // Web search belongs to Creative chat; Clone talks through its forms and refine feedback.
  const searchAvailable = !!snap?.web_search;
  const searchMode: WebSearchMode = {
    on: webSearch && searchAvailable, available: searchAvailable, setOn: setWebSearch,
    unavailableReason: snap?.web_search === false ? "Cần model OpenRouter trong backend/.env" : "Khởi động lại backend để bật",
  };

  const persistAndSend = async (payload: Record<string, unknown>, consumeText = false) => {
    if (busy || assetTools.busy || status !== "open") return false;
    if (snap?.cloud_files === false && assetTools.pending === 0) {
      // No Supabase on this backend: words go straight over the socket. Only files need the store.
      if (payload.type === "clone_source") saveCloneDraft("", false);
      if (consumeText) setDraft("");
      setBusy(true);
      send(payload);
      touchSession(session);
      return true;
    }
    const id = await assetTools.commit(payload, consumeText);
    if (!id) return false;
    if (payload.type === "clone_source") saveCloneDraft("", false);
    setBusy(true);
    dispatched.current = id;
    send({type: "submission", id});
    touchSession(session);
    return true;
  };
  const answer = async (a: Answer) => {
    if (!question) return;
    if (await persistAndSend({type: "answer", value: a.value}))
      setItems(it => [...it, {kind: "user", text: a.label}]);
  };
  const submit = async (text: string) => {
    const t = text.trim();
    if (!t && !assetTools.pending) return;
    // Web search: a question answered from the web; the pending pipeline question stays untouched.
    const web = searchMode.on && !!t && !cloneRefine ? {web: true} : {};
    const payload = !t ? {type: "attachments"}
      : question?.kind === "mode" ? {type: "creative_prompt", text: t, ...web}
      : cloneRefine ? {type: "answer", value: {action: "refine", feedback: t}}
      : {type: "chat", text: t, ...web};
    if (await persistAndSend(payload, true)) {
      if (!t) setItems(it => [...it, {kind: "user", text: "Gửi file đính kèm"}]);
      else if (cloneRefine) setItems(it => [...it, {kind: "user", text: `Tinh chỉnh: ${t}`}]);
    }
  };
  const submitClone = async (a: Answer) => {
    if (await persistAndSend({type: "clone_source", value: a.value}))
      setItems(it => [...it, {kind: "user", text: a.label}]);
  };

  const building = !!snap && !question && (snap.running || snap.finished) && stepIdx >= steps.findIndex((s) => s.id === "B8");
  const lastQuestionIdx = items.map((i) => i.kind).lastIndexOf("question");

  // Cliene's progress notices, grouped per step into activity blocks (like a chatbot's "thinking" trace).
  type Block = { kind: "item"; it: Item; i: number } | { kind: "activity"; step: string; notes: { text: string; at?: number }[]; i: number };
  const blocks: Block[] = [];
  items.forEach((it, i) => {
    if (it.kind === "assistant" && it.live && !it.tone) {
      const last = blocks[blocks.length - 1];
      const note = { text: it.text, at: it.at };
      if (last?.kind === "activity" && last.step === (it.step ?? "")) last.notes.push(note);
      else blocks.push({ kind: "activity", step: it.step ?? "", notes: [note], i });
    } else blocks.push({ kind: "item", it, i });
  });
  const working = !!snap?.running && !question;
  const lastBlock = blocks[blocks.length - 1];
  const activeActivity = working && lastBlock?.kind === "activity" ? lastBlock.i : -1;
  const stepLabel = (id: string) => {
    const k = steps.findIndex((s) => s.id === id);
    return k < 0 ? null : { n: k + 1, label: steps[k].label };
  };

  const clone = snap?.state.clone;
  const firstUser = items.find((it) => it.kind === "user") as { text: string } | undefined;
  const title = clone?.title || hostOf(clone?.url) || firstUser?.text?.trim().slice(0, 120) || "";
  // A Creative page that failed the quality check is shown, not handed over: it is not in the library.
  const notReady = !cloneMode && !!snap?.state.preview_url && !snap.state.qa_passed;
  const handedOver = !notReady && (question?.kind === "handover" || (!!snap?.finished && !!snap.state.preview_url));
  // The sidebar and the library list what this browser has seen (lib/sessions.ts).
  useEffect(() => {
    if (!loaded || empty || !title) return;
    rememberSession({ id: session, mode: cloneMode ? "clone" : "creative", title, step, stepNo: stepIdx + 1, done: handedOver,
      error: !!snap?.state.build_error, url: clone?.url ?? null, score: snap?.state.clone_fidelity ?? null }, seen);
  }, [loaded, empty, title, session, cloneMode, step, stepIdx, handedOver, snap?.state.build_error, snap?.state.clone_fidelity, clone?.url, seen]);

  return (
    <>
      <main className="flex min-w-0 flex-1 flex-col">
        <header className={`flex h-14 shrink-0 items-center gap-2 border-b border-line px-2 sm:gap-3 sm:px-4 ${empty && !folded ? "md:hidden" : ""}`}>
          {lead(!empty)}
          {!empty && !folded && (
            <span className="hidden whitespace-nowrap rounded-full border border-line px-3 py-1 text-xs text-fg-2 md:inline">
              {cloneMode ? "Clone · từ trang có sẵn" : "Creative · từ ý tưởng"}
            </span>
          )}
          {!empty && (
            <Button variant="ghost" type="button" onClick={toggleProgress} aria-pressed={progressOpen} aria-controls="progress-panel"
              data-swarm-id="toggle-progress" data-swarm-role="button"
              className={`ml-auto flex h-10 min-w-0 shrink items-center gap-2 rounded-lg border px-3 text-sm transition-colors duration-200 ${progressOpen ? "border-line-strong bg-surface text-fg" : "border-line text-fg-2 hover:bg-surface hover:text-fg"}`}>
              {working ? <span className="dot-live size-2 shrink-0 rounded-full bg-accent" aria-hidden />
                : <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden className="shrink-0"><path d="M3 4h10M3 8h7M3 12h4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>}
              <span className="hidden truncate sm:inline">{steps[stepIdx]?.label}</span>
              <span className="font-mono text-xs tabular-nums text-fg-2">{stepIdx + 1}/{steps.length}</span>
              <span className="sr-only">Tiến trình</span>
            </Button>
          )}
        </header>

        {empty ? (
          <EmptyState mode={mode} setMode={setMode} status={status}>
            <div className="stack-cell">
              <div data-hidden={mode !== "creative"} aria-hidden={mode !== "creative"} className="flex flex-col gap-4">
                <ChatComposer value={draft} onChange={setDraft} onSubmit={() => submit(draft)} disabled={status !== "open" || mode !== "creative"}
                  attachments={assetTools} busy={busy || assetTools.busy} placeholder="Hỏi Cliene hoặc mô tả ý tưởng của bạn…" search={searchMode} />
                <p className="px-2 text-xs text-fg-3">Gợi ý — bấm để thử ngay:</p>
                <ul className="grid gap-3 sm:grid-cols-2" aria-label="Gợi ý">
                  {EXAMPLES.map((e) => (
                    <li key={e.text}>
                      <Button variant="choice" type="button" tabIndex={mode === "creative" ? 0 : -1} disabled={busy || status !== "open"} onClick={() => submit(e.text)}
                        data-swarm-role="button"
                        className="group flex h-full w-full flex-col items-stretch gap-2 rounded-2xl border border-line bg-elevated p-4 text-left shadow-card transition-[transform,box-shadow,border-color] duration-300 hover:-translate-y-0.5 hover:border-line-strong hover:shadow-float disabled:opacity-50">
                        <span className="self-start rounded-full bg-accent-soft px-2.5 py-0.5 text-xs font-medium text-accent">{e.tag}</span>
                        <span className="text-sm leading-relaxed text-fg-2 group-hover:text-fg">{e.text}</span>
                      </Button>
                    </li>
                  ))}
                </ul>
              </div>
              {/* self-start: the card keeps its own height instead of stretching to the taller Creative panel */}
              <div data-hidden={mode !== "clone"} aria-hidden={mode !== "clone"}
                className="self-start">
                {/* inert while hidden: its fields must not take focus behind the Creative panel */}
                <fieldset disabled={mode !== "clone"} className="contents">
                  <CloneSource busy={busy || assetTools.busy || status !== "open"} onAnswer={submitClone} attachments={assetTools} />
                </fieldset>
              </div>
            </div>
          </EmptyState>
        ) : (
          <>
            <div className="flex-1 overflow-y-auto" data-swarm-section="conversation">
              <ol className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8" aria-label="Hội thoại với Cliene">
                {blocks.map((b) => {
                  if (b.kind === "activity") {
                    const sl = stepLabel(b.step);
                    // A step lasts until the next step's first update (a one-update step still gets its time).
                    const next = blocks.find((x) => x.kind === "activity" && x.i > b.i) as { notes: { at?: number }[] } | undefined;
                    return (
                      <ActivityBlock key={`a${b.i}`} active={b.i === activeActivity} notes={b.notes} until={next?.notes[0]?.at}
                        title={sl ? sl.label : "Hoạt động của Cliene"} stepNo={sl?.n ?? null} />
                    );
                  }
                  const { it, i } = b;
                  return it.kind === "user" ? (
                    <li key={i} className="msg-in flex max-w-[85%] flex-col items-end gap-1.5 self-end">
                      {it.web && <span className="flex items-center gap-1.5 px-2 text-xs text-fg-2">
                        <Globe className="size-3.5" strokeWidth={1.8} aria-hidden />Tìm kiếm trên mạng
                      </span>}
                      <span className="whitespace-pre-wrap rounded-3xl bg-surface px-5 py-3 leading-relaxed">{it.text}</span>
                    </li>
                  ) : it.kind === "assistant" ? (
                    <Assistant key={i}>
                      <p className={`whitespace-pre-wrap leading-relaxed ${it.tone === "error" ? "text-danger" : "text-fg"}`}
                        role={it.tone === "error" ? "alert" : undefined}>{it.text}</p>
                      {it.sources && <Sources sources={it.sources} />}
                      {it.photos && <PhotoChoices photos={it.photos} picked={picked} onUse={(urls) => send({type: "photos", urls})} />}
                    </Assistant>
                  ) : it.kind === "motion" ? (
                    <Assistant key={i}><MotionCard report={it.report} /></Assistant>
                  ) : it.kind === "analysis" ? (
                    <Assistant key={i}>
                      <Disclosure className="rounded-xl border border-line p-4" data-swarm-section="analysis" toggleId="toggle-analysis"
                        summaryClassName="min-h-11 text-sm font-medium" summary="Phân tích trang mẫu: tổng quan, rồi từng phần từ trên xuống">
                        <pre className="mt-3 max-h-[480px] overflow-auto whitespace-pre-wrap font-mono text-xs leading-relaxed text-fg-2">{it.text}</pre>
                      </Disclosure>
                    </Assistant>
                  ) : it.kind === "page" ? (
                    <Assistant key={i}><PageLink text={it.text} url={it.url} /></Assistant>
                  ) : it.kind === "sketch" ? (
                    <Assistant key={i}><SketchCard stage={it.stage} result={it.result} session={snap?.state.session_id ?? ""} /></Assistant>
                  ) : it.kind === "inspection" ? (
                    <Assistant key={i}><ReferenceInspection summary={it.report} session={snap?.state.session_id ?? ""} /></Assistant>
                  ) : it.kind === "brief" ? (
                    <Assistant key={i}>
                      <Disclosure className="rounded-xl border border-line p-4" data-swarm-section="clone-brief" toggleId="toggle-brief"
                        summaryClassName="min-h-11 text-sm font-medium" summary="Tài liệu chuẩn bị cho đội thi công: concept, section, khoảng cách, hình, nút, hiệu ứng, clone được gì">
                        <pre className="mt-3 max-h-[560px] overflow-auto whitespace-pre-wrap font-mono text-xs leading-relaxed text-fg-2">{it.text}</pre>
                      </Disclosure>
                      {question?.kind === "approval" && snap?.state.clone?.spec && (
                        <SpecSections spec={snap.state.clone.spec} busy={busy || status !== "open"}
                          onChange={(id, name, build) => answer({ label: `${build ? "Dựng" : "Không dựng"}: ${name}`, value: { spec: { [id]: build ? "copy" : "skip" } } })} />
                      )}
                    </Assistant>
                  ) : i === lastQuestionIdx && question && it.sig === sigOf(snap!) ? (
                    <Assistant key={i}>
                      {question.kind === "handover" && <BuildPanel state={snap!.state} notice={null} running={false} />}
                      <QuestionCard key={it.sig} question={question} notice={it.note} state={snap!.state}
                        busy={busy || assetTools.busy || status !== "open"} onAnswer={answer} chatMode={chatOpen} attachments={assetTools}
                        cloudFiles={snap?.cloud_files === true} />
                    </Assistant>
                  ) : (
                    <Assistant key={i}>
                      {it.note && <p className="mb-2 text-sm text-fg-2">{it.note}</p>}
                      <p className="whitespace-pre-line leading-relaxed text-fg-2">{it.q.text}</p>
                    </Assistant>
                  );
                })}
                {building && (
                  <Assistant>
                    <BuildPanel state={snap!.state} notice={snap!.notice} running={snap!.running} />
                  </Assistant>
                )}
                {(busy || opening || (working && !building)) && activeActivity < 0 && (
                  // Waiting for Cliene: a live line naming what it is on (a chatbot's "thinking…"), not bare dots.
                  <ActivityBlock key={`wait-${searching ? "web" : step}`} active notes={[]} stepNo={null}
                    title={opening ? "Đang mở phiên" : searching ? "Tìm kiếm trên mạng" : steps[stepIdx]?.label ?? "Suy nghĩ"} />
                )}
                {status === "closed" && (
                  <Assistant>
                    <p role="alert" className="text-danger">Mất kết nối tới backend (cổng 8100). Hãy chạy backend rồi tải lại trang.</p>
                  </Assistant>
                )}
              </ol>
              <div ref={endRef} />
            </div>
            <div className="shrink-0 px-4 pb-4 pt-2">
              <div className="mx-auto w-full max-w-3xl">
                {snap?.ai_down && (
                  // Never let a page built by the rules pass for one written by the AI.
                  <p role="status" className="mb-2 rounded-xl border border-line bg-elevated px-3 py-2 text-sm text-fg-2">
                    <span className="font-medium text-danger">AI đang tạm dừng.</span> {snap.ai_down} Trong lúc này trang được dựng bằng luật có sẵn,
                    chữ là chữ mẫu theo ngành.
                  </p>
                )}
                <ChatComposer value={draft} onChange={setDraft} onSubmit={() => submit(draft)} disabled={!chatOpen} busy={busy || assetTools.busy} attachments={assetTools}
                  search={cloneMode ? undefined : searchMode}
                  placeholder={cloneRefine ? "Ghi góp ý để tinh chỉnh trang này (vd: tông tối hơn, khoảng cách gọn hơn)…"
                    : cloneMode ? "Clone mode: điền form trong hội thoại ở trên" : "Trả lời Cliene, hỏi lại (vd: “Bento là gì?”) hoặc đổi ý…"} />
                <p className="mt-2 text-center text-xs text-fg-3">Cliene chỉ dựng sau khi bạn duyệt kế hoạch ở bước B7.</p>
              </div>
            </div>
          </>
        )}
      </main>

      {progressOpen && !empty && (
        <ProgressPanel onClose={() => setProgressOpen(false)} snap={snap} stepIdx={stepIdx} steps={steps} clone={cloneView} working={working} />
      )}
    </>
  );
}

const hostOf = (url?: string | null) => {
  if (!url) return null;
  try {
    return new URL(url).host.replace(/^www\./, "");
  } catch {
    return url;
  }
};

const fmtDur = (ms: number) => {
  const sec = Math.max(1, Math.round(ms / 1000));
  return sec < 60 ? `${sec} giây` : `${Math.floor(sec / 60)} phút${sec % 60 ? ` ${sec % 60} giây` : ""}`;
};

/** One step of Cliene's work, as a chatbot shows its reasoning: open with a live label while the step runs,
 * folded to one line ("Bước 2 · … · 4 cập nhật · 38 giây") once it is done; the user can open or fold it. */
function ActivityBlock({ title, stepNo, notes, active, until }: {
  title: string; stepNo: number | null; notes: { text: string; at?: number }[]; active: boolean; until?: number;
}) {
  const [manual, setManual] = useState<boolean | null>(null); // null = follow the step (open while it runs)
  const open = manual ?? active;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [active]);
  const first = notes[0]?.at;
  const last = notes[notes.length - 1]?.at;
  const span = first ? (active ? now : until ?? last ?? first) - first : 0;
  const meta = notes.length ? [`${notes.length} cập nhật`, span >= 1000 ? fmtDur(span) : null].filter(Boolean).join(" · ") : "";
  const lower = title.charAt(0).toLowerCase() + title.slice(1);
  return (
    <li className="msg-in flex gap-3" data-swarm-section="activity">
      <span className="mt-1.5 grid size-8 shrink-0 place-items-center text-fg-3" aria-hidden>
        {active ? (
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" className="spin text-accent"><circle cx="8" cy="8" r="6" stroke="currentColor" strokeOpacity="0.25" strokeWidth="1.8" /><path d="M14 8a6 6 0 0 0-6-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" className="text-accent"><path d="m3.5 8.5 3 3 6-7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
        )}
      </span>
      <div className="flex min-w-0 flex-1 flex-col">
        <Button variant="ghost" type="button" aria-expanded={notes.length ? open : undefined} disabled={!notes.length} onClick={() => setManual(!open)}
          data-swarm-role="button" aria-live={active ? "polite" : undefined}
          className="-mx-2 flex min-h-11 items-center justify-start gap-2 rounded-lg px-2 text-left text-sm transition-colors duration-200 enabled:hover:bg-surface disabled:cursor-default">
          <span className={`min-w-0 truncate ${active ? "shimmer font-medium" : "text-fg-2"}`}>
            {active ? `Đang ${lower}…` : stepNo ? `Bước ${stepNo} · ${title}` : title}
          </span>
          <span className="shrink-0 font-mono text-xs tabular-nums text-fg-3">{meta}</span>
          {notes.length > 0 && <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden className="chev ml-auto shrink-0 text-fg-3"><path d="m6 4 4 4-4 4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>}
        </Button>
        {open && notes.length > 0 && (
          <ol className="ml-1 mt-1 flex flex-col gap-2 border-l border-line pb-1 pl-4" aria-label={`Chi tiết: ${title}`}>
            {notes.map((n, k) => (
              <li key={k} className={`whitespace-pre-wrap text-sm leading-relaxed ${active && k === notes.length - 1 ? "text-fg" : "text-fg-2"}`}>
                {n.text}
              </li>
            ))}
          </ol>
        )}
      </div>
    </li>
  );
}

/** B7 (Clone): the CloneSpec's sections — untick one and it is not built (the plan and the brief follow). */
function SpecSections({ spec, busy, onChange }: {
  spec: CloneSpec; busy: boolean; onChange: (id: string, name: string, build: boolean) => void;
}) {
  const sections = spec.items.filter((i) => i.kind === "section");
  const counts = spec.items.reduce<Record<string, number>>((n, i) => {
    const a = spec.overrides[i.id] ?? i.action;
    n[a] = (n[a] ?? 0) + 1;
    return n;
  }, {});
  return (
    <fieldset className="flex flex-col gap-3 rounded-xl border border-line p-4" data-swarm-section="clone-spec" disabled={busy}>
      <legend className="px-1 text-sm font-medium">Dựng những phần nào?</legend>
      <p className="text-xs text-fg-2">
        {counts.copy ?? 0} mục dựng giống · {counts.replace ?? 0} thay bằng của bạn · {counts.skip ?? 0} không dựng · {counts.todo ?? 0} chưa tự động.
        Bỏ chọn một phần để không dựng nó.
      </p>
      <ul className="grid gap-1 sm:grid-cols-2">
        {sections.map((s) => {
          const build = (spec.overrides[s.id] ?? s.action) !== "skip";
          const name = String(s.data.name ?? s.section);
          return (
            <li key={s.id}>
              <Label htmlFor={`spec-${s.id}`} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-lg px-2 text-sm hover:bg-surface">
                <Checkbox id={`spec-${s.id}`} checked={build} onCheckedChange={(value) => onChange(s.id, name, value === true)}
                  data-swarm-id={`spec-${s.section}`} data-swarm-role="input" />
                <span className={build ? "" : "text-fg-3 line-through"}>{name}</span>
              </Label>
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}

/** B2 effect check: what Playwright found by operating the reference page, and how each effect moves. */
function MotionCard({ report }: { report: MotionReport }) {
  const fmt = (p: Record<string, number | string>) =>
    Object.entries(p).map(([k, v]) => `${PARAM_LABEL[k] ?? k} ${v}${PARAM_UNIT[k] ?? ""}`).join(" · ");
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-line p-4" data-swarm-section="motion-report">
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="text-sm font-medium">Kiểm tra hiệu ứng (Playwright)</h3>
        <span className={`font-mono text-xs ${report.has_motion ? "text-accent" : "text-fg-2"}`}>
          {report.has_motion ? `${report.items.length} hiệu ứng` : "Không có hiệu ứng"}
        </span>
      </div>
      <p className="text-sm text-fg-2">
        {report.error ? `Không chạy được: ${report.error}` :
          `Đã cuộn ${report.steps ?? 0} màn hình và rê chuột thật lên ${report.hovered ?? 0} phần tử trên trang mẫu.`}
      </p>
      {report.items.length > 0 && (
        <ul className="flex flex-col divide-y divide-line">
          {report.items.map((m, i) => (
            <li key={i} className="flex flex-col gap-1 py-2">
              <span className="flex items-baseline justify-between gap-4 text-sm">
                <span className="font-medium">{m.label}</span>
                <span className="font-mono text-xs text-fg-3">{m.section}</span>
              </span>
              <span className="text-sm text-fg-2">{m.how}</span>
              {Object.keys(m.params).length > 0 && <span className="font-mono text-xs text-fg-3">{fmt(m.params)}</span>}
            </li>
          ))}
        </ul>
      )}
      {(report.libs?.length ?? 0) > 0 && <p className="text-xs text-fg-2">Thư viện chuyển động: {report.libs!.join(", ")}</p>}
      {(report.unsupported?.length ?? 0) > 0 && (
        <p className="text-xs text-fg-2">Chưa dựng lại được bằng CSS: {report.unsupported!.join(", ")}</p>
      )}
    </div>
  );
}

const PARAM_LABEL: Record<string, string> = {
  duration_ms: "thời gian", easing: "easing", distance_px: "quãng", stagger_ms: "trễ thẻ", scale: "tỉ lệ",
  cycle_s: "một vòng", blur_px: "blur",
};
const PARAM_UNIT: Record<string, string> = { duration_ms: "ms", distance_px: "px", stagger_ms: "ms", cycle_s: "s", blur_px: "px", scale: "×" };

/** Clone: the finished page, reachable any time later (the backend starts its app again when needed). */
function PageLink({ text, url }: { text: string; url: string }) {
  const lines = text.split("\n").filter((l) => !l.includes(url));
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-line p-4" data-swarm-section="page-link">
      {lines.map((l, k) => <p key={k} className="leading-relaxed text-fg">{l}</p>)}
      <a href={url} target="_blank" rel="noreferrer" data-swarm-id="open-clone-page" data-swarm-role="link"
        className="inline-flex min-h-12 items-center gap-2 self-start rounded-xl bg-accent px-5 text-sm font-medium text-accent-fg transition-[filter,transform] duration-200 hover:brightness-95 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
        Mở trang clone ↗
      </a>
      <p className="break-all font-mono text-xs text-fg-2">{url}</p>
      <p className="text-xs text-fg-2">Lần mở đầu sau khi khởi động lại có thể mất vài giây để chạy lại trang.</p>
    </div>
  );
}

/** Where a web search answer came from: one chip per page (site name; the page title on hover). */
function Sources({ sources }: { sources: Source[] }) {
  const links = sources.filter((s) => /^https?:\/\//.test(s.url));
  if (!links.length) return <p className="text-xs text-fg-3">Không có nguồn kèm theo câu trả lời này.</p>;
  return (
    <ul aria-label="Nguồn" className="flex flex-wrap gap-2">
      {links.map((s) => (
        <li key={s.url} className="min-w-0 max-w-full">
          <Tip label={s.title}>
          <a href={s.url} target="_blank" rel="noreferrer" data-swarm-role="link"
            className="inline-flex min-h-9 max-w-64 items-center gap-1.5 rounded-full border border-line bg-elevated px-3 text-xs text-fg-2 transition-colors duration-200 hover:border-line-strong hover:text-fg focus-visible:outline-2 focus-visible:outline-accent">
            <Globe className="size-3.5 shrink-0" strokeWidth={1.8} aria-hidden />
            <span className="truncate">{hostOf(s.url)}</span>
            <span className="sr-only">: {s.title}</span>
          </a>
          </Tip>
        </li>
      ))}
    </ul>
  );
}

function Assistant({ children }: { children: React.ReactNode }) {
  return (
    <li className="msg-in flex gap-3">
      <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full border border-line text-accent" aria-hidden>
        <Logo size={16} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-3 pt-1">{children}</div>
    </li>
  );
}

const TRUST = [
  { title: "Kiểm thử tự động", text: "4 bài QA trên 4 kích thước màn hình" },
  { title: "Chấm điểm thẩm mỹ", text: "So với chuẩn các trang mẫu hàng đầu" },
  { title: "Code thật, của bạn", text: "Next.js, chạy được và sửa tiếp được" },
];

function EmptyState({ mode, setMode, status, children }: {
  mode: "creative" | "clone"; setMode: (m: "creative" | "clone") => void; status: Status; children: React.ReactNode;
}) {
  return (
    // Anchored from the top (not centred): switching panels changes nothing above them.
    <div className="flex-1 overflow-y-auto px-4" data-swarm-section="welcome">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 pb-16 pt-[clamp(32px,10vh,112px)]">
        <div className="msg-in flex flex-col items-center gap-4 text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-line bg-elevated px-3 py-1 text-xs text-fg-2 shadow-card">
            <span className="size-1.5 rounded-full bg-accent" aria-hidden />
            Đội thiết kế AI · 12 bước · bạn duyệt trước khi dựng
          </span>
          <h1 className="text-balance text-4xl font-semibold tracking-tight sm:text-5xl">
            Hôm nay bạn muốn làm <span className="text-accent">trang web</span> gì?
          </h1>
          <p className="max-w-[56ch] text-pretty text-lg leading-relaxed text-fg-2">
            Kể bằng lời thường. Cliene hiểu phong cách, màu và khách hàng của bạn, chỉ hỏi phần còn thiếu, rồi dựng trang thật để bạn xem ngay.
          </p>
        </div>

        <ModeSwitch mode={mode} setMode={setMode} />
        {children}

        <ul className="grid gap-4 border-t border-line pt-8 sm:grid-cols-3" aria-label="Cam kết">
          {TRUST.map((t) => (
            <li key={t.title} className="flex items-start gap-3">
              <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-accent-soft text-accent" aria-hidden>
                <svg width="12" height="12" viewBox="0 0 16 16" fill="none"><path d="m3.5 8.5 3 3 6-7" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>
              </span>
              <span className="flex flex-col gap-0.5">
                <span className="text-sm font-medium">{t.title}</span>
                <span className="text-sm text-fg-2">{t.text}</span>
              </span>
            </li>
          ))}
        </ul>
        {status === "closed" && (
          <p role="alert" className="text-center text-sm text-danger">Không kết nối được tới backend (cổng 8100). Hãy chạy backend rồi tải lại trang.</p>
        )}
      </div>
    </div>
  );
}

/** Right column: where the session is in the 12 steps (toggled from the header; a drawer on narrow screens). */
function ProgressPanel({ onClose, snap, stepIdx, steps, clone, working }: {
  onClose: () => void; snap: Snapshot | null; stepIdx: number; steps: Step[]; clone: boolean; working: boolean;
}) {
  const STEPS = steps;
  const phases = [...new Set(STEPS.map((s) => s.phase))];
  return (
    <>
      <div className="fixed inset-0 z-30 bg-fg/30 lg:hidden" onClick={onClose} aria-hidden />
      <aside id="progress-panel" className="fixed inset-y-0 right-0 z-40 flex w-80 max-w-[88vw] flex-col gap-6 overflow-y-auto border-l border-line bg-bg p-4 lg:static lg:z-auto lg:max-w-none lg:bg-surface/40"
        aria-label="Tiến trình" data-swarm-section="step-tracker">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-medium">Tiến trình</h2>
          <Button variant="ghost" type="button" onClick={onClose} aria-label="Đóng tiến trình" data-swarm-id="close-progress" data-swarm-role="button"
            className="grid size-10 place-items-center rounded-lg hover:bg-surface">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden><path d="m4 4 8 8M12 4l-8 8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
          </Button>
        </div>
        <div className="flex flex-col gap-2">
          <div className="flex justify-between text-xs text-fg-2"><span>{working ? "Cliene đang làm việc" : "Tiến độ dự án"}</span><span className="font-mono">{stepIdx + 1}/{STEPS.length}</span></div>
          <Progress className="h-1.5 bg-surface" aria-label="Tiến độ 12 bước"
            value={((stepIdx + 1) / STEPS.length) * 100} />
        </div>
        <nav aria-label="Các bước" className="flex flex-col gap-3">
          {phases.map((phase) => (
            <div key={phase} className="flex flex-col">
              <p className="px-2 pb-1 text-xs font-medium text-fg-3">{phase}</p>
              <ol className="flex flex-col">
                {STEPS.filter((s) => s.phase === phase).map((s) => {
                  const i = STEPS.indexOf(s);
                  const state = i < stepIdx ? "done" : i === stepIdx ? "current" : "todo";
                  return (
                    <li key={s.id} aria-current={state === "current" ? "step" : undefined}
                      className={`flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm ${state === "current" ? "bg-surface font-medium text-fg" : state === "done" ? "text-fg-2" : "text-fg-3"}`}>
                      <span className="grid size-4 shrink-0 place-items-center" aria-hidden>
                        {state === "done" ? (
                          <svg width="13" height="13" viewBox="0 0 16 16" fill="none" className="text-accent"><path d="m3.5 8.5 3 3 6-7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
                        ) : state === "current" ? <span className="dot-live size-2 rounded-full bg-accent" /> : <span className="size-1.5 rounded-full bg-line" />}
                      </span>
                      <span className="w-5 text-right font-mono text-[11px] tabular-nums">{i + 1}</span>
                      <span className="flex min-w-0 flex-col">
                        <span className="truncate">{s.label}</span>
                        {s.subs && state === "current" && (
                          <span className="flex flex-col gap-0.5 pt-1">
                            {s.subs.map((sub) => (
                              <span key={sub} className="text-xs font-normal leading-snug text-fg-2">· {sub}</span>
                            ))}
                          </span>
                        )}
                      </span>
                    </li>
                  );
                })}
              </ol>
            </div>
          ))}
        </nav>
        {snap && snap.missing.length > 0 && (
          <div className="flex flex-col gap-2 rounded-xl border border-line p-3">
            <p className="text-xs font-medium">Việc tiếp theo</p>
            <ul className="flex flex-col gap-1 text-xs text-fg-2">
              {snap.missing.slice(0, 5).map((m) => (
                <li key={m} className="flex items-start gap-2"><span className="mt-1.5 size-1 shrink-0 rounded-full bg-fg-3" aria-hidden />{needLabel(m, clone)}</li>
              ))}
            </ul>
            <p className="text-xs text-fg-3">Đã rõ {Math.round(snap.clarity_score * 100)}% yêu cầu thiết kế</p>
          </div>
        )}
      </aside>
    </>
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
