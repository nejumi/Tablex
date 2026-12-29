import React, { useCallback, useEffect, useRef, useState } from "react";
import { ArrowUpRight, ChevronDown, Compass, Hash, Lightbulb, Loader2, MessageCircle, MessagesSquare, Reply, Send, ShieldCheck, UserRound, Users, X } from "lucide-react";
import "./team.css";

type Mode = "question" | "review" | "insight" | "consult";
type Channel = "all" | "reviews" | "lead";
type Post = { at: string; message: string };
type Evidence = { run_id: string; metric: string; value: number | null; replay_status: string };
type Response = Post & { role: "mio" | "ren"; model: string | null; references: Evidence[] };
type Discussion = Post & {
  id: string; mode: Mode; parent_id: string | null; replies: Response[]; status: string;
  shared_at: string | null; delivery: string | null;
  decision: { decision: "test" | "decline" | "defer"; reason: string; next: string; at: string } | null;
};
type Feed = { threads: Discussion[]; updates: (Post & { id: string })[]; off: boolean; active: boolean; can_consult: boolean; consultations: boolean; after_insight: string[] };
type Props = { projectId: string; locale: string; api: <T>(url: string, init?: RequestInit) => Promise<T>; onEvidence: (runId: string) => void };

function Avatar({ who }: { who: "mio" | "ren" | "lead" | "person" }) {
  const Icon = { mio: Lightbulb, ren: ShieldCheck, lead: Compass, person: UserRound }[who];
  return <span aria-hidden className={"tm-avatar tm-" + who}><Icon size={20} /></span>;
}

export function TeamTab({ projectId, locale, api, onEvidence }: Props) {
  const ja = locale.toLowerCase().startsWith("ja");
  const t = (a: string, b: string) => ja ? a : b;
  const endpoint = "/api/projects/" + projectId + "/team";
  const [feed, setFeed] = useState<Feed>();
  const [channel, setChannel] = useState<Channel>("all");
  const [mode, setMode] = useState<"question" | "insight">("question");
  const [reply, setReply] = useState<Discussion | null>(null);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const follow = useRef(true);
  const generation = useRef(0);
  const refresh = useCallback(async () => {
    const id = ++generation.current;
    try {
      const data = await api<Feed>(endpoint);
      if (id === generation.current) { setFeed(data); setOffline(false); }
    } catch { if (id === generation.current) setOffline(true); }
  }, [api, endpoint]);
  useEffect(() => {
    let active = true;
    let timer: number;
    async function poll() {
      if (document.visibilityState !== "hidden") await refresh();
      if (active) timer = window.setTimeout(poll, 3500);
    }
    void poll();
    return () => { active = false; window.clearTimeout(timer); };
  }, [refresh]);
  useEffect(() => {
    if (follow.current && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [feed, channel]);
  const lead = t("主担当", "Lead");
  const roles = {
    lead: [lead, t("分析・意思決定", "Analysis & decisions")],
    mio: ["Mio", t("現場・仮説", "Domain & hypotheses")],
    ren: ["Ren", t("反証・評価", "Validation & critique")],
    person: [t("人間", "Human"), ""]
  };
  const channels = { all: t("研究室", "Research"), reviews: t("ディスカッション", "Discussions"), lead: t("主担当の報告", "Lead updates") };
  const labels = { question: t("質問", "Question"), insight: t("インサイト", "Insight"), review: t("実験レビュー", "Experiment review"), consult: t("相談", "Consultation") };
  const decisions = { test: t("検証する", "Test"), decline: t("見送り", "Decline"), defer: t("保留", "Defer") };
  const time = (d: string) => new Date(d).toLocaleTimeString(ja ? "ja-JP" : "en-US", { hour: "2-digit", minute: "2-digit" });
  const threads = feed?.threads ?? [];
  const updates = feed?.updates ?? [];
  const posts: (Discussion | (Post & { id: string }))[] = [...(channel === "reviews" ? [] : updates), ...(channel === "lead" ? [] : threads)]
    .sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const counts = { all: threads.length + updates.length, reviews: threads.length, lead: updates.length };
  const busy = threads.some(item => ["queued", "running"].includes(item.status));
  const blocked = !feed || feed.off || sending || offline;
  function switchChannel(key: Channel) {
    setChannel(key); follow.current = true;
    if (key === "lead") setReply(null);
  }
  function jump(id: string) {
    const el = document.getElementById("tm-" + id);
    if (el) { follow.current = false; el.scrollIntoView({ block: "center" }); el.focus({ preventScroll: true }); }
  }
  async function send(kind: "question" | "insight" | "review") {
    if (blocked || (kind !== "review" && !draft.trim())) return;
    setSending(true); setError("");
    try {
      await api(endpoint, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: kind, message: kind === "review" ? "" : draft.trim(),
          parent_id: kind === "question" ? reply?.id : undefined, locale }) });
      if (kind !== "review") { setDraft(""); setMode("question"); setReply(null); }
      switchChannel(channel === "lead" ? "reviews" : channel);
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : t("送信できませんでした", "Could not post")); }
    finally { setSending(false); }
  }
  async function toggleConsultations() {
    if (!feed?.can_consult || blocked) return;
    setSending(true); setError("");
    try {
      await api(endpoint + "/consultations", { method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: !feed.consultations }) });
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : t("変更できませんでした", "Could not save")); }
    finally { setSending(false); }
  }
  function message(who: keyof typeof roles, post: Post, badge = "", model?: string | null, refs?: Evidence[]) {
    const content = <p>{post.message.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) =>
      part.startsWith("**") ? <strong key={i}>{part.slice(2,-2)}</strong> :
      part.startsWith("`") ? <code key={i}>{part.slice(1,-1)}</code> : part)}</p>;
    return <div className="tm-post" key={who + post.at}>
      <Avatar who={who} />
      <div>
        <div className="tm-by"><strong>{roles[who][0]}</strong><span>{badge || roles[who][1]}</span>
          <time title={new Date(post.at).toLocaleString()} dateTime={post.at}>{time(post.at)}</time>
          {model && <small>{model}</small>}</div>
        {post.message.length > 540 ? <details><summary>{post.message.slice(0, 94).replace(/[*#]/g,"")}…</summary>{content}</details> : content}
        {refs && refs.length > 0 && <div className="tm-refs">{refs.map(r =>
          <button key={r.run_id} onClick={() => onEvidence(r.run_id)} title={r.run_id + " · " + r.replay_status}>
            <span>{r.run_id.slice(-6)}</span> {r.metric} {r.value?.toFixed(5) ?? "–"} <ArrowUpRight size={12} />
          </button>)}</div>}
      </div>
    </div>;
  }
  function discussion(item: Discussion) {
    const parent = threads.find(a => a.id === item.parent_id);
    const d = item.decision;
    return <>
      {parent && <button className="tm-link" onClick={() => jump(parent.id)}><Reply size={14} />{parent.message.slice(0, 54) || labels[parent.mode]} · {time(parent.at)}</button>}
      {item.mode === "review" ?
        <div className="tm-divider"><MessagesSquare size={15}/>{labels.review} · {time(item.at)}</div> :
        message(item.mode === "consult" ? "lead" : "person", item, labels[item.mode])}
      {item.shared_at && <small className="tm-notice">{t("主担当へ共有済み", "Shared with lead")} · {time(item.shared_at)}</small>}
      {item.replies.map(r => message(r.role, r, "", r.model, r.references))}
      {["running", "queued"].includes(item.status) && <div className="tm-state" role="status">
        <Loader2 size={15} className="tm-spin"/>{item.status === "queued" ? t("待機中", "Queued") : item.replies.length ? t("Ren が検討中", "Ren is reviewing") : t("Mio が検討中", "Mio is reviewing")}
      </div>}
      {["failed", "cancelled"].includes(item.status) && <div className="tm-state">{item.status === "failed" ? t("レビューに失敗しました", "Review failed") : t("キャンセル済み", "Cancelled")}</div>}
      {item.delivery === "ended" && <div className="tm-state">{t("セッション終了のため回答は未配信", "Session ended before replies could be delivered")}</div>}
      {item.delivery === "review" && !d && <div className="tm-state">{t("回答を主担当に配信済み · 判断の記録なし", "Delivered to lead · No decision recorded")}</div>}
      {d && message("lead", {at: d.at, message: d.reason + "\n" + t("次に確かめること　","Next step · ") + d.next}, decisions[d.decision])}
      <button className="tm-link tm-reply" onClick={() => { setReply(item); setMode("question"); input.current?.focus(); }}><MessageCircle size={14}/>{t("この話題で質問", "Ask a follow-up")}</button>
    </>;
  }
  return <section className="tm-room" aria-label={t("研究チーム", "Research team")}>
    <aside>
      <h2><Users size={18}/> {t("研究チーム", "Research team")}</h2>
      <h3>{t("チャンネル", "Channels")}</h3>
      <nav>{(Object.keys(channels) as Channel[]).map(k =>
        <button key={k} aria-pressed={channel === k} onClick={() => switchChannel(k)}>
          <Hash size={15}/>{channels[k]}<small>{counts[k]}</small></button>)}</nav>
      <h3>{t("メンバー", "Members")}</h3>
      <div className="tm-members">{(["lead","mio","ren"] as const).map(key =>
        <div key={key}><Avatar who={key}/><div><strong>{roles[key][0]}</strong><small>{roles[key][1]}</small></div></div>)}</div>
      {threads.some(row => row.shared_at) && <details className="tm-audit">
        <summary>{t("共有後に開始した実験", "Runs since first insight")} · {feed?.after_insight.length}</summary>
        {feed?.after_insight.map(r => <div key={r}>{r}</div>)}</details>}
    </aside>
    <div className="tm-main">
      <header><h2><Hash size={19}/>{channels[channel]}</h2>
        <button disabled={blocked || busy} onClick={() => void send("review")} title={t("チーム内で直近の実験を検討します", "Discuss recent experiments in the team only")}>
          <MessagesSquare size={16}/>{t("レビューを依頼", "Request review")}</button>
      </header>
      {feed?.can_consult && !feed.off && <div className="tm-consent">
        <label><input type="checkbox" checked={feed.consultations} disabled={blocked} onChange={() => void toggleConsultations()}/>
          {t("主担当からの相談を許可", "Allow lead consultations")}</label>
        <small>{t("今回の Full Auto のみ · 相談ごとに2人が回答します", "This Full Auto session only · 2 replies per consultation")}</small>
      </div>}
      <div className="tm-log" ref={log} onScroll={e => {const a = e.currentTarget; follow.current = a.scrollHeight - a.scrollTop - a.clientHeight < 56;}}>
        {!posts.length && <div className="tm-empty"><MessagesSquare size={32}/><strong>{!feed ? t("読み込み中", "Loading") :
          channel === "lead" ? t("主担当の公開報告はまだありません", "No public updates yet") : t("チームに最初の質問を送れます", "Ask the team a question")}</strong></div>}
        {posts.map((p,i) => <article key={p.id} id={"tm-" + p.id} tabIndex={-1}>
          {(!i || new Date(p.at).toDateString() !== new Date(posts[i-1].at).toDateString()) && <div className="tm-date">{new Date(p.at).toLocaleDateString(ja ? "ja-JP" : "en-US")}</div>}
          {"mode" in p ? discussion(p) : message("lead",p)}
        </article>)}
      </div>
      {(error || offline) && <div className="tm-error" role="alert">{error || t("接続を再試行中", "Reconnecting")}</div>}
      {feed?.off ? <div className="tm-state">{t("エージェントは停止中です", "Agents are powered off")}</div> :
      <form onSubmit={e => {e.preventDefault(); void send(mode);}}>
        {reply && <button type="button" className="tm-link" onClick={() => setReply(null)}><Reply size={14}/>{reply.message.slice(0, 42) || labels[reply.mode]} · {time(reply.at)}<X size={14}/></button>}
        <textarea ref={input} maxLength={2000} rows={2} disabled={sending} value={draft} onChange={e => setDraft(e.target.value)}
          onKeyDown={e => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && !e.nativeEvent.isComposing) { e.preventDefault(); void send(mode); } }}
          aria-label={labels[mode]} placeholder={mode === "insight" ? t("気づいたことと、その根拠を書く…", "Share an observation and the evidence…") : t("Mio と Ren に質問する…", "Ask Mio and Ren…")}/>
        <div className="tm-toolbar">
          <label><select disabled={sending} value={mode} onChange={e => setMode(e.target.value === "question" ? "question" : "insight")}>
            <option value="question">{labels.question}</option>
            <option value="insight" disabled={!feed?.active || !!reply}>{t("インサイトを共有", "Share insight")}</option>
          </select><ChevronDown size={14}/></label>
          <small>{mode === "insight" ? t("主担当にも届き、人間の介入として記録されます", "Sent to lead and logged as human input") :
            feed?.active ? t("チーム内のみ · 主担当には届きません", "Team only · Not sent to lead") : t("チーム内のみ · 主担当が稼働中は共有も可能です", "Team only · Sharing requires an active lead")}</small>
          <button className="tm-send" disabled={blocked || !draft.trim() || (mode === "insight" && !feed?.active)}><Send size={15}/>{mode === "insight" ? t("共有", "Share") : t("送信", "Send")}</button>
        </div>
      </form>}
    </div>
  </section>;
}
