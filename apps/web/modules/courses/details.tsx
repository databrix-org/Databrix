"use client";
import { useCallback, useEffect, useState } from "react";
import { useLocale } from "next-intl";
import {
  CalendarDays,
  Clock,
  Gauge,
  GraduationCap,
  BarChart3,
  Monitor,
  Users,
  BookOpen,
} from "lucide-react";
import { type Course } from "@repo/api-client";
import { Badge } from "@repo/design-system/components/ui/badge";
import { Card, CardContent } from "@repo/design-system/components/ui/card";
import { PrivateVideo } from "@repo/design-system/components/media";
import { useText } from "@/lib/hooks";
import { assetURL } from "@/modules/learning/assets";
import { levelName } from "./dashboard";

function dateRange(course: Course, locale: string) {
  const format = (d: string) =>
    new Date(d + "T00:00:00").toLocaleDateString(locale, {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  if (course.start_date && course.end_date)
    return `${format(course.start_date)} – ${format(course.end_date)}`;
  return course.start_date
    ? format(course.start_date)
    : course.end_date
      ? format(course.end_date)
      : "";
}

/** A private course image (signed URL); nothing while it loads or when there is none. */
export function CourseImage({
  id,
  className,
}: {
  id: string | null | undefined;
  className?: string;
}) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    let live = true;
    if (id)
      assetURL(id)
        .then((u) => live && setUrl(u))
        .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [id]);
  // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL, not optimisable
  return url ? <img src={url} alt="" className={className} /> : null;
}

/** The intro video at the top of the course card; reports when it was really watched (students). */
function CardVideo({ id, onWatched }: { id: string; onWatched?: () => void }) {
  const t = useText(),
    resolve = useCallback(() => assetURL(id), [id]);
  return (
    <PrivateVideo
      resolve={resolve}
      title={t.stepVideo}
      retryLabel={t.retry}
      onWatched={onWatched}
      className="rounded-none border-0"
    />
  );
}

/**
 * Title, badges and description (left, plus `children` such as the next steps) with the course card (right):
 * intro video (or cover image), facts and "what you'll learn", like a university course page.
 */
export function CourseHero({
  course,
  onIntroWatched,
  children,
}: {
  course: Course;
  /** Given for enrolled students who have not watched the intro yet. */
  onIntroWatched?: () => void;
  children?: React.ReactNode;
}) {
  const t = useText(),
    locale = useLocale(),
    dates = dateRange(course, locale);
  const description =
    course.description && course.description !== "No description"
      ? course.description
      : course.summary;
  const outcomes = course.learning_outcomes
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  const facts: [React.ElementType, string, string][] = [
    [
      CalendarDays,
      t.duration,
      course.duration_weeks
        ? t.weeks.replace("{n}", String(course.duration_weeks))
        : "",
    ],
    [Clock, t.timeCommitment, course.weekly_hours],
    [Gauge, t.pace, course.pace ? t.paces[course.pace] : ""],
    [BarChart3, t.level, levelName(t, course.difficulty_level)],
    [GraduationCap, t.instructor, course.instructor_name],
    [CalendarDays, t.period, dates],
    [BookOpen, t.lessons, String(course.lesson_count || "")],
    [Users, t.teamSize, String(course.max_members)],
    [Monitor, t.platform, t.platformValue],
  ];
  return (
    <section className="mb-12 grid items-start gap-8 lg:grid-cols-[1fr_minmax(20rem,26rem)]">
      <div className="flex flex-col">
        <div className="mb-4 flex flex-wrap gap-2">
          <Badge variant="secondary">
            {levelName(t, course.difficulty_level)}
          </Badge>
          {dates && <Badge variant="outline">{dates}</Badge>}
        </div>
        <h1 className="text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
          {course.title}
        </h1>
        {description && (
          <p className="mt-5 max-w-2xl whitespace-pre-line text-lg text-muted-foreground">
            {description}
          </p>
        )}
        {children && <div className="mt-8">{children}</div>}
      </div>
      <Card className="overflow-hidden py-0 lg:sticky lg:top-20">
        {course.intro_video ? (
          <CardVideo id={course.intro_video} onWatched={onIntroWatched} />
        ) : (
          <CourseImage
            id={course.cover_image}
            className="aspect-video w-full object-cover"
          />
        )}
        <CardContent className="py-2">
          <dl className="divide-y text-sm">
            {facts
              .filter(([, , value]) => value)
              .map(([Icon, label, value]) => (
                <div key={label} className="flex items-center gap-3 py-3">
                  <Icon
                    className="size-4 shrink-0 text-muted-foreground"
                    aria-hidden
                  />
                  <dt className="w-32 shrink-0 font-medium">{label}</dt>
                  <dd className="text-muted-foreground">{value}</dd>
                </div>
              ))}
          </dl>
          {outcomes.length > 0 && (
            <div className="border-t py-4">
              <h2 className="mb-3 font-semibold">{t.whatYouLearn}</h2>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted-foreground">
                {outcomes.map((o) => (
                  <li key={o}>{o}</li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  );
}
