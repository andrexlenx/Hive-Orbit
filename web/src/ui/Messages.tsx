// The latest FIPA messages: of the agent selected, or of all, and only of the types that the person wants.

import { useRef, useState } from "react";
import { useI18n } from "../i18n/index.ts";
import type { Performative } from "../protocol.ts";
import { agentOf, contentText } from "../text.ts";
import type { Heard, Selection, World } from "../world.ts";
import { useDismiss } from "./controls.tsx";
import { Arrow } from "./icons.tsx";

const SHOWN = 40;
const TYPES: Performative[] = [
  "cfp", "propose", "refuse", "accept-proposal", "reject-proposal", "request", "agree", "inform", "failure", "cancel", "not-understood",
];

export function Messages({ world, selection, open, onOpen }: { world: World; selection: Selection; open: boolean; onOpen: (open: boolean) => void }) {
  const i18n = useI18n(), { t, number, agentName } = i18n;
  const [hidden, setHidden] = useState<ReadonlySet<Performative>>(new Set());
  const [menu, setMenu] = useState(false), filter = useRef<HTMLDivElement>(null);
  useDismiss(menu, filter, () => setMenu(false));
  const agent = agentOf(selection, world.init), latest: Heard[] = [];
  for (let k = world.messages.length - 1; open && k >= 0 && latest.length < SHOWN; k--) {
    const heard = world.messages[k]!, { performative, sender, receiver } = heard.message;
    if (!hidden.has(performative) && (!agent || sender === agent || receiver.includes(agent))) latest.push(heard);
  }
  const listeners = (names: string[]) => {
    const first = agent && names.includes(agent) ? agent : names[0] ?? "";
    return names.length > 1 ? `${agentName(first)}, ${t.others(number(names.length - 1))}` : agentName(first);
  };
  const flip = (p: Performative) => {
    const next = new Set(hidden);
    if (!next.delete(p)) next.add(p);
    setHidden(next);
  };
  return (
    <section className={open ? "card messages" : "card messages closed"} aria-label={t.messages}>
      <header>
        <h2>{agent ? t.messagesOf(agentName(agent)) : t.messages}</h2>
        {open && (
          <div ref={filter}>
            <button className="small" aria-expanded={menu} onClick={() => setMenu(!menu)}>
              {hidden.size === 0 ? t.allTypes : t.someTypes(number(TYPES.length - hidden.size), number(TYPES.length))}<Arrow to="down" size={10} />
            </button>
            {menu && (
              <div className="popup">
                <div><button className="small" onClick={() => setHidden(new Set())}>{t.all}</button><button className="small" onClick={() => setHidden(new Set(TYPES))}>{t.none}</button></div>
                {TYPES.map((p) => (
                  <label key={p}>
                    <input type="checkbox" checked={!hidden.has(p)} onChange={() => flip(p)} />
                    <span className={`dot ${p}`} /><span>{p === "inform" ? t.newsAndDone : t.performatives[p]}</span><small>{p}</small>
                  </label>
                ))}
              </div>
            )}
          </div>
        )}
        <button className="quiet square" aria-expanded={open} aria-label={open ? t.closeMessages : t.openMessages} title={open ? t.closeMessages : t.openMessages}
          onClick={() => { setMenu(false); onOpen(!open); }}><Arrow to={open ? "down" : "up"} /></button>
      </header>
      {open && latest.length === 0 && <p className="muted">{t.noMessages}</p>}
      {open && (
        <ol>
          {latest.map(({ tick, message: m }) => (
            <li key={m["reply-with"]}>
              <span className="muted">{number(tick)} · {agentName(m.sender)} → {listeners(m.receiver)}</span>
              <span><b className={m.performative}>{m.performative === "inform" && m.protocol ? t.done : t.performatives[m.performative]}</b> {contentText(m.content, world.init, i18n)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
