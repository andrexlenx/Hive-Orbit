// The question before the simulation under way ends: what has not been saved cannot come back.

import { useEffect, useRef } from "react";
import { useI18n } from "../i18n/index.ts";

export function LossDialog({ title, action, silent, onCancel, onConfirm }: {
  title: string; action: string; silent: boolean; onCancel: () => void; onConfirm: () => void; // silent: what it does has its own sound
}) {
  const { t } = useI18n(), dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return (
    <dialog ref={dialog} className="card loss" aria-labelledby="loss-title" aria-describedby="loss-note" onClose={onCancel}>
      <h2 id="loss-title">{title}</h2>
      <p id="loss-note">{t.lossNote}</p>
      <div>
        <button onClick={onCancel}>{t.cancel}</button>
        <button className="primary" data-sound={silent ? "none" : undefined} onClick={onConfirm}>{action}</button>
      </div>
    </dialog>
  );
}
