"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, events } from "@/lib/api";
import { tidy } from "@/lib/reply";
import type { ChatEvent, Order, Preview } from "@/lib/types";
import { canListen, canSpeak, hush, listen, speak } from "@/lib/voice";
import { DishImage } from "./DishImage";
import { Icon } from "./Icons";

type Tool = { name: string; summary?: string; ok?: boolean };
type Message = { role: "user" | "genie" | "status"; text: string; tools: Tool[]; preview?: Preview; error?: string };

const SUGGESTIONS = [
  { text: "Something spicy under 300 that arrives in 30 minutes", dish: "Schezwan Fried Rice" },
  { text: "What should I eat right now?", dish: "Millet Khichdi" },
  { text: "Kuch teekha, 250 ke andar", dish: "Pav Bhaji" },
];

/** A message handed over from another page: typed into the box, or sent at once. */
export type Draft = { id: number; text: string; send: boolean };

type Props = {
  token: string;
  visible: boolean;
  draft: Draft | null;
  onChange: () => void;
  onSignedOut: () => void;
};

export function Chat({ token, visible, draft, onChange, onSignedOut }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [voice, setVoice] = useState({ listen: false, speak: false }); // what this browser can do
  const [aloud, setAloud] = useState(false);
  const [listening, setListening] = useState(false);
  const [trouble, setTrouble] = useState("");
  const silenced = useRef(false); // turned off, or left the page, while Genie was still answering
  const stopListening = useRef<(() => void) | null>(null);
  const conversation = useRef<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const handled = useRef(0);
  const followers = useRef(new Set<AbortController>());
  // Status lines can arrive after a preview, so the newest reply is not always the last message.
  const latest = messages.findLastIndex((m) => m.role === "genie");

  function unfollow() {
    followers.current.forEach((stop) => stop.abort());
    followers.current.clear();
  }

  useEffect(() => {
    setVoice({ listen: canListen(), speak: canSpeak() });
    return () => {
      unfollow();
      quiet();
    };
  }, []);

  useEffect(() => {
    silenced.current = !visible;
    if (!visible) quiet();
  }, [visible]);

  /** Stop talking and stop listening. */
  function quiet() {
    stopListening.current?.();
    stopListening.current = null;
    setListening(false);
    hush();
  }

  function talk() {
    if (listening) return quiet();
    quiet(); // or it would hear itself
    setTrouble("");
    setListening(true);
    stopListening.current = listen({
      onWords: setInput,
      onDone: (text, problem) => {
        stopListening.current = null;
        setListening(false);
        setTrouble(problem ?? "");
        if (!text) return;
        silenced.current = false;
        if (voice.speak) setAloud(true); // spoken to, so answer out loud
        void send(text, undefined, voice.speak);
      },
    });
  }

  /** Post each status change of an order into the chat as the server pushes it. */
  async function follow(order: Order) {
    const stop = new AbortController();
    followers.current.add(stop);
    let last = order.status;
    try {
      const path = `/api/orders/${order.order_id}/events`;
      for await (const next of events<Order>(path, token, { signal: stop.signal })) {
        if (next.status === last) continue;
        last = next.status;
        const text = `Your order from ${next.restaurant_name} is now ${next.status.replaceAll("_", " ").toLowerCase()}.`;
        setMessages((all) => [...all, { role: "status", text, tools: [] }]);
        onChange();
      }
    } catch {
      // The Orders panel still shows the status.
    } finally {
      followers.current.delete(stop);
    }
  }

  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [messages, visible]);

  useEffect(() => {
    if (!draft || draft.id === handled.current) return;
    handled.current = draft.id;
    if (draft.send && !busy) void send(draft.text);
    else {
      setInput(draft.text);
      field.current?.focus();
    }
  });

  async function send(text: string, confirmId?: string, answerAloud = aloud) {
    if (!text.trim() || busy) return;
    quiet();
    setTrouble("");
    setBusy(true);
    setInput("");
    let reply: Message = { role: "genie", text: "", tools: [] };
    setMessages((all) => [...all, { role: "user", text, tools: [] }, reply]);
    const update = (change: Partial<Message>) => {
      const previous = reply;
      reply = { ...reply, ...change };
      const next = reply;
      setMessages((all) => all.map((m) => (m === previous ? next : m)));
    };
    try {
      const body = JSON.stringify({ message: text, conversation_id: conversation.current, confirm_id: confirmId });
      for await (const event of events<ChatEvent>("/api/chat", token, { method: "POST", body })) {
        if (event.type === "conversation") conversation.current = event.conversation_id;
        else if (event.type === "text") update({ text: reply.text + event.text });
        else if (event.type === "tool_call") update({ tools: [...reply.tools, { name: event.name }] });
        else if (event.type === "tool_result") {
          const index = reply.tools.findIndex((t) => t.name === event.name && t.ok === undefined);
          const done = { name: event.name, ok: event.ok, summary: event.summary };
          update({ tools: reply.tools.map((t, i) => (i === index ? done : t)) });
          onChange();
        } else if (event.type === "preview") update({ preview: event });
        else if (event.type === "order") {
          void follow(event.order);
          onChange();
        }
        else if (event.type === "error") update({ error: event.message });
      }
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 401) onSignedOut();
      update({ error: (problem as Error).message });
    } finally {
      setBusy(false);
      onChange();
      if (answerAloud && !silenced.current) speak(reply.error ?? reply.text);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void send(input);
  }

  function newChat() {
    unfollow();
    quiet();
    conversation.current = null;
    setMessages([]);
  }

  return (
    <section className="card flex h-[calc(100dvh-14rem)] min-h-[26rem] flex-col lg:h-[calc(100dvh-10.5rem)] xl:h-[calc(100dvh-7.5rem)]">
      <div className="mb-2 flex items-center justify-between border-b border-edge pb-3">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-2xl bg-leaf text-night">
            <Icon name="chat" />
          </span>
          <div>
            <h2 className="leading-tight font-bold">Genie</h2>
            <p className="text-xs text-sage">Orders only after you say yes</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {voice.speak && (
            <button
              className={`btn-quiet px-2.5 py-2 ${aloud ? "border-leaf/60 text-leaf" : ""}`}
              onClick={() => (hush(), (silenced.current = aloud), setAloud(!aloud))}
              aria-pressed={aloud}
              aria-label="Read replies aloud"
              title={aloud ? "Stop reading replies aloud" : "Read replies aloud"}
            >
              <Icon name={aloud ? "sound" : "mute"} className="size-4" />
            </button>
          )}
          <button className="btn-quiet" onClick={newChat} disabled={busy || !messages.length}>
            New chat
          </button>
        </div>
      </div>
      <div ref={box} className="flex-1 space-y-4 overflow-y-auto py-2" aria-live="polite">
        {!messages.length && (
          <div className="pt-4 text-center">
            <p className="text-lg font-bold">What would you like to eat?</p>
            <div className="mx-auto mt-4 grid max-w-xl gap-3 sm:grid-cols-3">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s.text}
                  className="overflow-hidden rounded-2xl text-left bg-raised ring-1 ring-edge transition hover:-translate-y-1 hover:ring-leaf/60"
                  onClick={() => void send(s.text)}
                >
                  <DishImage dish={s.dish} width={320} height={200} className="h-20 w-full sm:h-28" />
                  <span className="block p-3 text-xs font-medium">{s.text}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, index) =>
          m.role === "status" ? (
            <p key={index} className="mx-auto w-fit rounded-full bg-leaf/15 px-3 py-1 text-xs text-leaf">
              {m.text}
            </p>
          ) : m.role === "user" ? (
            <p key={index} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-leaf px-4 py-2 text-sm text-night">
              {m.text}
            </p>
          ) : (
            <div key={index} className="max-w-[92%] space-y-2 text-sm">
              {m.tools.map((t, i) => (
                <p key={i} className={`font-mono text-xs ${t.ok === false ? "text-rose-300" : "text-sage"}`}>
                  {t.ok === undefined ? "…" : t.ok ? "✓" : "✕"} {t.name}
                  {t.summary ? ` · ${t.summary}` : ""}
                </p>
              ))}
              {m.text && <Reply text={m.text} />}
              {busy && index === latest && !m.text && <p className="text-sage">Thinking…</p>}
              {m.preview && (
                <PreviewCard
                  preview={m.preview}
                  active={index === latest && !busy}
                  onConfirm={() => void send("Confirm order", m.preview!.confirmation_id)}
                  onDecline={() => void send("No, don't place it")}
                />
              )}
              {m.error && (
                <p role="alert" className="text-rose-300">
                  {m.error}
                </p>
              )}
            </div>
          ),
        )}
      </div>
      {trouble && (
        <p role="alert" className="pt-1 text-xs text-rose-300">
          {trouble}
        </p>
      )}
      <form onSubmit={submit} className="flex gap-2 pt-2">
        {voice.listen && (
          <button
            type="button"
            className={`grid size-10 shrink-0 place-items-center rounded-full border transition disabled:opacity-40 ${
              listening ? "animate-pulse border-gold bg-gold text-night" : "border-edge bg-raised hover:border-leaf/60"
            }`}
            onClick={talk}
            disabled={busy}
            aria-pressed={listening}
            aria-label={listening ? "Stop listening" : "Speak your order"}
            title={listening ? "Stop listening" : "Speak your order"}
          >
            <Icon name="mic" />
          </button>
        )}
        <input
          ref={field}
          className="field"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={1000}
          placeholder={listening ? "Listening…" : "Ask in English or Hinglish"}
          aria-label="Message to Genie"
        />
        <button className="btn flex items-center gap-2 max-sm:px-3.5" disabled={busy || !input.trim()} aria-label="Send">
          <Icon name="send" className="size-4" />
          <span className="max-sm:hidden">Send</span>
        </button>
      </form>
    </section>
  );
}

/** Text only, with **bold**. Nothing from the model is ever treated as HTML. */
function Reply({ text }: { text: string }) {
  return (
    <p className="whitespace-pre-wrap leading-relaxed">
      {tidy(text).split("**").map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))}
    </p>
  );
}

type CardProps = { preview: Preview; active: boolean; onConfirm: () => void; onDecline: () => void };

function PreviewCard({ preview, active, onConfirm, onDecline }: CardProps) {
  return (
    <div className="rounded-2xl border border-leaf/50 bg-raised p-4">
      <p className="font-medium">
        {preview.second_confirmation ? "Please confirm once more" : `Order preview · ${preview.restaurant_name}`}
      </p>
      <ul className="my-1">
        {preview.lines?.map((line) => (
          <li key={line.dish_id} className="flex items-center justify-between gap-2 py-1">
            <DishImage dish={line.name} width={100} height={100} className="size-10 shrink-0 rounded-lg" />
            <span className="flex-1">
              {line.quantity} × {line.name}
            </span>
            <span>₹{line.line_total}</span>
          </li>
        ))}
      </ul>
      <p className="flex justify-between border-t border-edge pt-1 font-medium">
        <span>Total</span>
        <span>₹{preview.total}</span>
      </p>
      {preview.delivery_address && (
        <p className="text-xs text-sage">
          To {preview.delivery_address.line1}, {preview.delivery_address.city} · about {preview.eta_minutes} min
        </p>
      )}
      {preview.second_confirmation_reasons?.map((reason) => (
        <p key={reason} className="mt-1 text-xs text-rose-300">
          {reason}
        </p>
      ))}
      {active && (
        <div className="mt-2 flex gap-2">
          <button className="btn" onClick={onConfirm}>
            Confirm order
          </button>
          <button className="btn-quiet" onClick={onDecline}>
            Not now
          </button>
        </div>
      )}
    </div>
  );
}
