"use client";
import Link from "next/link";
import { useLocale } from "next-intl";
import { ArrowUpRight, GraduationCap, Users } from "lucide-react";
import { type Course } from "@repo/api-client";
import { Badge } from "@repo/design-system/components/ui/badge";
import { Button } from "@repo/design-system/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@repo/design-system/components/ui/card";
import { Failure, Loading, PageTitle } from "@/components/common";
import { useUser } from "@/components/providers";
import { useResource, useText } from "@/lib/hooks";
import { CourseImage } from "./details";

export function levelName(t: ReturnType<typeof useText>, level: number) {
  return t.levels[level - 1] ?? t.otherLevel;
}

export function CourseCard({ course }: { course: Course }) {
  const t = useText(),
    locale = useLocale(),
    mine = course.enrolled || course.capabilities.teach;
  return (
    <Card className="flex flex-col overflow-hidden pt-0">
      <CourseImage
        id={course.cover_image}
        className="aspect-[2/1] w-full object-cover"
      />
      <CardHeader className="pt-6">
        <div className="mb-2 flex flex-wrap gap-2">
          <Badge variant="secondary">
            {levelName(t, course.difficulty_level)}
          </Badge>
          {!course.is_published && <Badge variant="outline">{t.draft}</Badge>}
        </div>
        <CardTitle className="text-lg">{course.title}</CardTitle>
        <CardDescription className="line-clamp-3">
          {course.summary || course.description}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2 text-sm text-muted-foreground">
        {course.instructor_name && (
          <p className="flex items-center gap-2">
            <GraduationCap className="size-4" aria-hidden />
            {t.instructor}: {course.instructor_name}
          </p>
        )}
        <p className="flex items-center gap-2">
          <Users className="size-4" aria-hidden />
          {t.teamSize}: {course.max_members}
        </p>
      </CardContent>
      <CardFooter className="mt-auto gap-2">
        <Button asChild variant={mine ? "default" : "outline"} size="sm">
          <Link href={`/${locale}/courses/${course.id}`}>
            {t.courseHome}
            <ArrowUpRight />
          </Link>
        </Button>
        {mine && (
          <Button asChild variant="outline" size="sm">
            <Link href={`/${locale}/courses/${course.id}/teams`}>
              {t.lobby}
            </Link>
          </Button>
        )}
      </CardFooter>
    </Card>
  );
}

/** Courses grouped Beginner → Intermediate → Advanced (retained legacy levels last). */
export function LevelSections({ courses }: { courses: Course[] }) {
  const t = useText();
  const groups = [1, 2, 3, 0]
    .map((level) => ({
      level,
      items: courses.filter((c) =>
        level ? c.difficulty_level === level : c.difficulty_level > 3,
      ),
    }))
    .filter((g) => g.items.length);
  return (
    <div className="space-y-10">
      {groups.map(({ level, items }) => (
        <section key={level} aria-labelledby={`level-${level}`}>
          <h3
            id={`level-${level}`}
            className="mb-4 text-sm font-semibold uppercase tracking-widest text-muted-foreground"
          >
            {level ? t.levels[level - 1] : t.otherLevel}
          </h3>
          <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
            {items.map((c) => (
              <CourseCard key={c.id} course={c} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

export function Dashboard() {
  const t = useText(),
    user = useUser(),
    r = useResource<Course[]>("courses/");
  if (r.error) return <Failure error={r.error} retry={r.reload} />;
  if (!r.data) return <Loading />;
  const mine = r.data.filter((c) => c.enrolled || c.capabilities.teach),
    others = r.data.filter((c) => !(c.enrolled || c.capabilities.teach));
  return (
    <>
      <PageTitle
        title={`${t.dashboard} · ${user.first_name}`.trim()}
        description={t.tagline}
      />
      <section aria-labelledby="my-courses" className="mb-14">
        <h2 id="my-courses" className="mb-5 text-xl font-semibold">
          {t.myCourses}
        </h2>
        {mine.length ? (
          <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
            {mine.map((c) => (
              <CourseCard key={c.id} course={c} />
            ))}
          </div>
        ) : (
          <p className="text-muted-foreground">{t.noCoursesYet}</p>
        )}
      </section>
      <section aria-labelledby="browse">
        <h2 id="browse" className="mb-5 text-xl font-semibold">
          {t.browseCourses}
        </h2>
        <LevelSections courses={others} />
      </section>
    </>
  );
}
