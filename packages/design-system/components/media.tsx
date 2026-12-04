"use client";
import { useEffect, useRef, useState } from "react";
import { Button } from "./ui/button";
import { Alert, AlertDescription } from "./ui/alert";
/** Share of the video that must really have played (not skipped) before `onWatched` fires. */
const WATCHED_SHARE = 0.9;

export function PrivateVideo({
  resolve,
  title,
  retryLabel,
  onWatched,
  className,
}: {
  resolve: () => Promise<string>;
  title: string;
  retryLabel: string;
  /** Extra classes for the frame, e.g. to sit flush at the top of a card. */
  className?: string;
  /** Called once after ~90% of the video actually played; seeking forward does not count. */
  onWatched?: () => void;
}) {
  const ref = useRef<HTMLVideoElement>(null),
    played = useRef({ seconds: 0, last: 0, done: false }),
    [url, setUrl] = useState(""),
    [failed, setFailed] = useState(false);
  function track(ended = false) {
    const video = ref.current,
      p = played.current;
    if (!video || p.done || !onWatched || !Number.isFinite(video.duration))
      return;
    const delta = video.currentTime - p.last;
    if (delta > 0 && delta < 1.5) p.seconds += delta; // normal playback; jumps are ignored
    p.last = video.currentTime;
    if (ended && p.last >= video.duration - 0.5) p.seconds += 0.25; // last frame after the final timeupdate
    if (p.seconds >= video.duration * WATCHED_SHARE) {
      p.done = true;
      onWatched();
    }
  }
  async function refresh() {
    const time = ref.current?.currentTime || 0;
    try {
      setUrl(await resolve());
      setFailed(false);
      if (ref.current)
        ref.current.onloadedmetadata = () => {
          if (ref.current) ref.current.currentTime = time;
        };
    } catch {
      setFailed(true);
    }
  }
  useEffect(() => {
    void refresh();
  }, [resolve]); // Signed URL renewal retains the playback position.
  return (
    <div
      className={`overflow-hidden rounded-xl border bg-black ${className ?? ""}`}
    >
      <video
        ref={ref}
        src={url || undefined}
        controls
        playsInline
        preload="metadata"
        aria-label={title}
        className="aspect-video w-full"
        onError={() => setFailed(true)}
        onTimeUpdate={() => track()}
        onSeeked={() => {
          played.current.last = ref.current?.currentTime || 0;
        }}
        onEnded={() => track(true)}
      />
      {failed && (
        <Alert>
          <AlertDescription>
            <Button onClick={refresh} variant="outline">
              {retryLabel}
            </Button>
          </AlertDescription>
        </Alert>
      )}
    </div>
  );
}
