"use client";
import { useState } from "react";
import Link from "next/link";
import { useLocale } from "next-intl";
import { CircleCheck, ExternalLink, Lock, User, Users } from "lucide-react";
import { type Course, mutate } from "@repo/api-client";
import { Button } from "@repo/design-system/components/ui/button";
import { Badge } from "@repo/design-system/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@repo/design-system/components/ui/card";
import { Notice } from "@/components/common";
import { useResource, useText } from "@/lib/hooks";
import { openNotebookLab, type LabStatus } from "@/lib/notebook";

function Step({
  n,
  title,
  done,
  locked,
  children,
}: {
  n: number;
  title: string;
  done?: boolean;
  locked?: boolean;
  children: React.ReactNode;
}) {
  const t = useText();
  return (
    <section
      aria-labelledby={`step-${n}`}
      className={locked ? "opacity-60" : undefined}
    >
      <div className="mb-3 flex items-center gap-3">
        <span
          aria-hidden
          className="flex size-8 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground"
        >
          {done ? <CircleCheck className="size-4" /> : n}
        </span>
        <h3 id={`step-${n}`} className="text-xl font-semibold">
          <span className="sr-only">{t.step.replace("{n}", String(n))}: </span>
          {title}
        </h3>
        {done && <Badge variant="secondary">{t.done}</Badge>}
        {locked && (
          <Lock className="size-4 text-muted-foreground" aria-hidden />
        )}
      </div>
      {children}
    </section>
  );
}

function ModeChoice({
  course,
  onChange,
}: {
  course: Course;
  onChange: () => void;
}) {
  const t = useText(),
    locale = useLocale(),
    [message, setMessage] = useState("");
  const option = (
    mode: "solo" | "team",
    Icon: React.ElementType,
    title: string,
    text: string,
    action: React.ReactNode,
  ) => (
    <Card
      className={
        course.work_mode === mode ? "border-primary ring-1 ring-primary" : ""
      }
    >
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Icon className="size-4" aria-hidden />
          {title}
          {course.work_mode === mode && (
            <Badge className="ml-auto">{t.yourChoice}</Badge>
          )}
        </CardTitle>
        <CardDescription>{text}</CardDescription>
      </CardHeader>
      <CardContent>{action}</CardContent>
    </Card>
  );
  return (
    <>
      <div className="grid max-w-4xl gap-4 sm:grid-cols-2">
        {option(
          "solo",
          User,
          t.workAlone,
          t.workAloneText,
          course.work_mode !== "solo" && (
            <Button
              variant="outline"
              onClick={async () => {
                try {
                  await mutate(`courses/${course.id}/work-alone/`);
                  setMessage("");
                  onChange();
                } catch (e) {
                  setMessage(e instanceof Error ? e.message : String(e));
                }
              }}
            >
              {t.workAlone}
            </Button>
          ),
        )}
        {option(
          "team",
          Users,
          t.workInTeam,
          t.workInTeamText,
          <Button variant="outline" asChild>
            <Link href={`/${locale}/courses/${course.id}/teams`}>
              {t.chooseTeam}
            </Link>
          </Button>,
        )}
      </div>
      <Notice message={message} />
    </>
  );
}

/** The lab inside the course page (named iframe), with a new-tab fallback. */
export function LabPanel({
  course,
  status,
}: {
  course: Course;
  status?: LabStatus;
}) {
  const t = useText(),
    frame = `databrix-lab-${course.id}`,
    [started, setStarted] = useState(false),
    [large, setLarge] = useState(false),
    [message, setMessage] = useState("");
  const open = async (inFrame: boolean) => {
    try {
      if (inFrame) setStarted(true);
      const result = await openNotebookLab(course.id, inFrame ? { frame } : {});
      if (result !== "ready") setMessage(t.labLocked);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : String(e));
    }
  };
  if (status && status !== "ready")
    return (
      <p className="text-sm text-muted-foreground">
        {status === "pending"
          ? t.pendingLab
          : status === "unconfigured"
            ? t.unconfiguredLab
            : t.labLocked}
      </p>
    );
  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-2">
        {!started && <Button onClick={() => open(true)}>{t.startLab}</Button>}
        <Button variant="outline" onClick={() => open(false)}>
          <ExternalLink />
          {t.openInNewTab}
        </Button>
        {started && (
          <Button variant="ghost" onClick={() => setLarge(!large)}>
            {large ? t.shrink : t.expand}
          </Button>
        )}
      </div>
      <Notice message={message} />
      {started && (
        <>
          <iframe
            name={frame}
            title={t.labFrameTitle}
            className={`w-full rounded-xl border bg-background ${large ? "h-[92vh]" : "h-[75vh]"}`}
            allow="clipboard-read; clipboard-write"
          />
          <p className="mt-2 text-xs text-muted-foreground">{t.labFrameHint}</p>
        </>
      )}
    </div>
  );
}

/** Steps 1–2 of the guided start (left column under the description); the video itself is in the card. */
export function GuidedSteps({
  course,
  reload,
}: {
  course: Course;
  reload: () => void;
}) {
  const t = useText(),
    hasVideo = Boolean(course.intro_video),
    watched = course.intro_watched,
    chosen = course.work_mode !== null;
  let n = 0;
  return (
    <section aria-labelledby="next-steps" className="space-y-8">
      <h2 id="next-steps" className="text-2xl font-semibold">
        {t.nextSteps}
      </h2>
      {hasVideo && (
        <Step n={++n} title={t.stepVideo} done={watched}>
          {!watched && (
            <p className="text-sm text-muted-foreground">{t.stepVideoCard}</p>
          )}
        </Step>
      )}
      <Step n={++n} title={t.stepMode} done={chosen} locked={!watched}>
        {watched ? (
          <ModeChoice course={course} onChange={reload} />
        ) : (
          <p className="text-sm text-muted-foreground">{t.stepVideoHint}</p>
        )}
      </Step>
      <Step n={++n} title={t.stepLab} locked={!watched || !chosen}>
        <p className="text-sm text-muted-foreground">
          {watched && chosen ? t.stepLabBelow : t.labLocked}
        </p>
      </Step>
    </section>
  );
}

/** The notebook, full width below the course header, once the guided steps are done (staff: always). */
export function LabStep({ course, staff }: { course: Course; staff: boolean }) {
  const t = useText(),
    lab = useResource<{ status: LabStatus }>(`courses/${course.id}/notebook/`),
    ready = staff || (course.intro_watched && course.work_mode !== null);
  if (!ready) return null;
  return (
    <section aria-labelledby="lab" className="mb-14 scroll-mt-20" id="notebook">
      <h2 id="lab" className="mb-2 text-2xl font-semibold">
        {t.stepLab}
      </h2>
      {!staff && (
        <p className="mb-4 text-sm text-muted-foreground">{t.handInHint}</p>
      )}
      <LabPanel course={course} status={lab.data?.status} />
    </section>
  );
}
