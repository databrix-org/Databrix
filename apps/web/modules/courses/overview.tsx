"use client";
import Link from "next/link";
import { useLocale } from "next-intl";
import {
  type Course,
  type Module,
  type Lesson,
  mutate,
} from "@repo/api-client";
import { Button } from "@repo/design-system/components/ui/button";
import { Loading, Failure } from "@/components/common";
import { useResource, useText } from "@/lib/hooks";
import { Enroll } from "./catalog";
import { CourseHero } from "./details";
import { GuidedSteps, LabStep } from "./steps";
export type Outline = { modules: Module[]; lessons: Lesson[] };

/** Course details for everyone; enrolled students get the guided start, staff the lab directly. */
export function Overview({ id }: { id: number }) {
  const t = useText(),
    locale = useLocale(),
    r = useResource<Course>(`courses/${id}/`),
    c = r.data;
  if (r.error) return <Failure error={r.error} retry={r.reload} />;
  if (!c) return <Loading />;
  const staff = c.capabilities.teach,
    student = c.enrolled && !staff;
  const watched = async () => {
    await mutate(`courses/${id}/intro-watched/`);
    await r.reload();
  };
  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <Link
          href={`/${locale}/courses`}
          className="text-sm text-muted-foreground"
        >
          ← {t.courses}
        </Link>
        {staff && (
          <Button variant="outline" asChild>
            <Link href={`/${locale}/courses/${id}/manage`}>{t.manage}</Link>
          </Button>
        )}
      </div>
      <CourseHero
        course={c}
        onIntroWatched={student && !c.intro_watched ? watched : undefined}
      >
        {!c.enrolled && !staff && <Enroll course={c} onDone={r.reload} />}
        {student && <GuidedSteps course={c} reload={r.reload} />}
      </CourseHero>
      {(student || staff) && (
        // Remount after the video/choice so the lab status is fetched again.
        <LabStep
          key={`${c.intro_watched}-${c.work_mode}`}
          course={c}
          staff={staff}
        />
      )}
    </>
  );
}
