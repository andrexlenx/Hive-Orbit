// The map, with the fleet, the windows about what is on it and the messages.

import { memo, useCallback, useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n/index.ts";
import type { Player } from "../player.ts";
import type { RingState } from "../protocol.ts";
import { Scene } from "../scene.ts";
import type { Soundscape } from "../soundscape.ts";
import type { Frame, Selection, World } from "../world.ts";
import { Cards, same, type Thing } from "./Cards.tsx";
import { Fleet } from "./Fleet.tsx";
import { Messages } from "./Messages.tsx";

const PANELS_MS = 150; // panels do not need 60 Hz

export const MapView = memo(function MapView({ world, sound, player, ring, visible, animations }: {
  world: World; sound: Soundscape; player: Player; ring: RingState | null; visible: boolean; animations: boolean;
}) {
  const { bodyName } = useI18n();
  const host = useRef<HTMLDivElement>(null);
  const [scene, setScene] = useState<Scene | null>(null);
  const [frame, setFrame] = useState<Frame | null>(null);
  const [selection, setSelection] = useState<Selection>(null);
  const [following, setFollowing] = useState(false);
  const [pins, setPins] = useState<Thing[]>([]);
  const [fleet, setFleet] = useState(true);
  const [messages, setMessages] = useState(true);

  useEffect(() => {
    let alive = true, last = 0, created: Scene | null = null;
    void Scene.create(host.current!, (s) => { if (s) player.play("select"); setSelection(s); }, (f) => {
      const now = performance.now();
      if (now - last < PANELS_MS) return;
      last = now;
      setSelection((s) => world.current(s));
      setPins((p) => (p.some((x) => world.current(x) !== x) ? p.map((x) => world.current(x) ?? x) : p));
      setFrame(f);
      setFollowing(created?.following ?? false);
    }).then((s) => {
      if (!alive) { s.destroy(); return; }
      created = s;
      s.load(world, sound);
      setScene(s);
    });
    return () => {
      alive = false;
      created?.destroy();
    };
  }, [world, sound, player]);

  useEffect(() => { scene?.setLabels(bodyName); }, [scene, bodyName]);
  useEffect(() => { scene?.setRunning(visible); }, [scene, visible]);
  useEffect(() => { if (scene) scene.animated = animations; }, [scene, animations]);
  useEffect(() => { scene?.select(selection); }, [scene, selection]);
  useEffect(() => { if (scene) scene.pinned = pins; }, [scene, pins]);

  const select = useCallback((s: Selection) => setSelection(s), []);
  const follow = (x: Thing) => {
    if (!same(x, selection)) setSelection(x);
    scene?.select(x);
    scene?.zoomToSelection();
  };
  return (
    <div className={fleet ? "map" : "map fleet-closed"} hidden={!visible}>
      <div ref={host} className="scene" />
      {frame && (
        <>
          <Fleet world={world} frame={frame} ring={ring} selection={selection} open={fleet} onOpen={setFleet} onSelect={select}
            onShowAll={() => { setSelection(null); scene?.showAll(); }} />
          <Cards world={world} frame={frame} ring={ring} selection={selection} pins={pins} following={following} onPins={setPins} onSelect={select} onFollow={follow} />
          <Messages world={world} selection={selection} open={messages} onOpen={setMessages} />
        </>
      )}
    </div>
  );
});
