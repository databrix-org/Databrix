"use client";
import { useLocale } from "next-intl";
import { useState } from "react";
import { type Course, mutate } from "@repo/api-client";
import { Button } from "@repo/design-system/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@repo/design-system/components/ui/card";
import { Input } from "@repo/design-system/components/ui/input";
import { useResource, useText } from "@/lib/hooks";
import { useUser } from "@/components/providers";
import { PageTitle, Loading, Failure } from "@/components/common";
import { Form, Field, LevelSelect, string } from "@/components/forms";
import { LevelSections } from "./dashboard";
export function Catalog() {
  const t = useText(),
    locale = useLocale(),
    user = useUser(),
    r = useResource<Course[]>("courses/");
  const [search, setSearch] = useState(""),
    [create, setCreate] = useState(false);
  return (
    <>
      <PageTitle title={t.courses} description={t.tagline}>
        {(user.is_instructor || user.is_admin) && (
          <Button onClick={() => setCreate(!create)}>{t.create}</Button>
        )}
      </PageTitle>
      {create && (
        <Card className="mb-8 max-w-lg">
          <CardContent>
            <Form
              onSubmit={async (d) => {
                await mutate("courses/", {
                  title: string(d, "title"),
                  description: string(d, "description"),
                  difficulty_level: Number(string(d, "difficulty_level")),
                });
                setCreate(false);
                await r.reload();
              }}
            >
              <Field name="title" label={t.title} required />
              <Field name="description" label={t.description} />
              <LevelSelect />
            </Form>
          </CardContent>
        </Card>
      )}
      <Input
        aria-label={t.courses}
        placeholder={locale === "de" ? "Kurse durchsuchen…" : "Search courses…"}
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="mb-8 max-w-sm"
      />
      {r.error ? (
        <Failure error={r.error} retry={r.reload} />
      ) : !r.data ? (
        <Loading />
      ) : (
        <LevelSections
          courses={r.data.filter((c) =>
            c.title.toLowerCase().includes(search.toLowerCase()),
          )}
        />
      )}
    </>
  );
}
export function Enroll({
  course,
  onDone,
}: {
  course: Course;
  onDone: () => void;
}) {
  const t = useText();
  return (
    <Card className="my-8 max-w-lg">
      <CardHeader>
        <CardTitle>
          <h2>{t.joinCourse}</h2>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="mb-5 text-sm text-muted-foreground">
          {course.requires_key ? t.joinCourseKeyText : t.joinCourseText}
        </p>
        <Form
          label={t.joinCourse}
          onSubmit={async (d) => {
            await mutate(`courses/${course.id}/enroll/`, {
              key: string(d, "key"),
            });
            onDone();
          }}
        >
          {course.requires_key && (
            <Field
              name="key"
              label={t.enrollmentKey}
              type="password"
              autoComplete="off"
              required
            />
          )}
        </Form>
      </CardContent>
    </Card>
  );
}
