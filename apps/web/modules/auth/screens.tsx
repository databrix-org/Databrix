"use client";
import Link from "next/link";
import { useLocale } from "next-intl";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { ApiError, mutate, type Session } from "@repo/api-client";
import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "@repo/design-system/components/ui/alert";
import { CircleCheck, Circle, Hourglass } from "lucide-react";
import { Button } from "@repo/design-system/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@repo/design-system/components/ui/card";
import { Field, Form, string } from "@/components/forms";
import { useText, useResource } from "@/lib/hooks";
import { Notice, PageTitle } from "@/components/common";
import { useUser } from "@/components/providers";
/** Email + password sign-in; shows the pending-acceptance card when the API says so. */
function LoginForm({
  email = "",
  pendingShown = false,
}: {
  email?: string;
  /** The page already shows the pending card; answer a pending sign-in with a short message instead. */
  pendingShown?: boolean;
}) {
  const t = useText(),
    locale = useLocale(),
    router = useRouter(),
    [pending, setPending] = useState(false);
  return (
    <>
      {pending && <PendingApproval emailConfirmed />}
      <Form
        label={t.login}
        onSubmit={async (data) => {
          try {
            await mutate("session/change/", {
              email: string(data, "email"),
              password: string(data, "password"),
              locale,
            });
          } catch (e) {
            if (e instanceof ApiError && e.code === "approval_pending") {
              if (pendingShown) throw new Error(t.pendingText);
              setPending(true);
              return;
            }
            if (e instanceof ApiError && e.code === "email_unconfirmed")
              throw new Error(t.confirmEmailFirst);
            throw e;
          }
          router.push(`/${locale}`);
          router.refresh();
        }}
      >
        <Field
          name="email"
          type="email"
          label={t.email}
          required
          autoComplete="email"
          defaultValue={email}
        />
        <Field
          name="password"
          type="password"
          label={t.password}
          required
          autoComplete="current-password"
          autoFocus={Boolean(email)}
        />
      </Form>
    </>
  );
}

/** Two-step status for self-registered accounts: confirm the email, then an administrator accepts. */
function PendingApproval({ emailConfirmed }: { emailConfirmed: boolean }) {
  const t = useText();
  const steps = [
    { label: t.stepConfirmEmail, done: emailConfirmed },
    { label: t.stepAdminAccepts, done: false },
  ];
  return (
    <Alert role="status" className="mb-6">
      <Hourglass />
      <AlertTitle>{t.pendingTitle}</AlertTitle>
      <AlertDescription>
        <p>{t.pendingText}</p>
        <ol className="mt-3 space-y-1.5">
          {steps.map((step) => (
            <li key={step.label} className="flex items-center gap-2">
              {step.done ? (
                <CircleCheck aria-hidden className="size-4 text-primary" />
              ) : (
                <Circle aria-hidden className="size-4" />
              )}
              <span>{step.label}</span>
              <span className="sr-only">: {step.done ? t.done : t.open}</span>
            </li>
          ))}
        </ol>
      </AlertDescription>
    </Alert>
  );
}

export function Login() {
  const t = useText(),
    locale = useLocale();
  const session = useResource<Session>("session/");
  return (
    <main className="mx-auto max-w-md px-6 py-20">
      <Link href={`/${locale}`} className="text-2xl font-bold">
        databrix.
      </Link>
      <Card className="mt-10">
        <CardHeader>
          <CardTitle>
            <h1>{t.login}</h1>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <LoginForm />
          {session.data?.sso_enabled && (
            <Button asChild variant="outline" className="mt-5 w-full">
              <button
                type="button"
                onClick={() =>
                  window.location.assign(
                    new URL(
                      "/auth/institutional/login/",
                      window.location.origin,
                    ).href,
                  )
                }
              >
                {t.institutional}
              </button>
            </Button>
          )}
          <Link
            className="mt-6 block text-sm underline"
            href={`/${locale}/account/reset-password`}
          >
            {t.reset}
          </Link>
          <Link
            className="mt-3 block text-sm underline"
            href={`/${locale}/account/register`}
          >
            {t.noAccount}
          </Link>
        </CardContent>
      </Card>
    </main>
  );
}
export function Account({ mode }: { mode: string }) {
  const t = useText(),
    locale = useLocale(),
    params = useSearchParams();
  const [done, setDone] = useState("");
  const [verified, setVerified] = useState<{
    email: string;
    approval_pending: boolean;
  } | null>(null);
  const [registered, setRegistered] = useState("");
  return (
    <main className="mx-auto max-w-md px-6 py-16">
      <Link href={`/${locale}/login`}>← {t.login}</Link>
      <h1 className="my-8 text-3xl font-semibold">
        {mode === "invitation"
          ? t.accept
          : mode === "register"
            ? t.register
            : mode === "verify-email"
              ? t.verify
              : t.reset}
      </h1>
      {mode === "register" && !done && (
        <p className="mb-6 text-sm text-muted-foreground">{t.registerHint}</p>
      )}
      {done ? (
        <>
          <Notice message={done} />
          {registered && <PendingApproval emailConfirmed={false} />}
          {verified?.approval_pending && <PendingApproval emailConfirmed />}
          {verified && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>
                  <h2>{t.login}</h2>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <LoginForm
                  email={verified.email}
                  pendingShown={verified.approval_pending}
                />
              </CardContent>
            </Card>
          )}
        </>
      ) : (
        <Form
          label={
            mode === "register"
              ? t.register
              : mode === "verify-email"
                ? t.verify
                : undefined
          }
          onSubmit={async (data) => {
            if (mode === "register") {
              await mutate("session/register/", {
                first_name: string(data, "first_name"),
                last_name: string(data, "last_name"),
                email: string(data, "email"),
                password: string(data, "password"),
                locale,
              });
              setRegistered(string(data, "email"));
              setDone(t.registerDone.replace("{email}", string(data, "email")));
            } else if (mode === "invitation") {
              await mutate("invitations/accept/", {
                token: params.get("token"),
                first_name: string(data, "first_name"),
                last_name: string(data, "last_name"),
                password: string(data, "password"),
                locale,
              });
              setDone(
                locale === "de"
                  ? "Einladung angenommen. Bitte bestätige deine E-Mail, bevor du dich anmeldest."
                  : "Invitation accepted. Please verify your email before signing in.",
              );
            } else if (mode === "verify-email") {
              const result = await mutate<{
                email: string;
                approval_pending: boolean;
              }>("session/verify/", { key: params.get("key") });
              setVerified(result);
              setDone(
                result.approval_pending
                  ? t.emailConfirmed
                  : t.emailConfirmedSignIn,
              );
            } else {
              await mutate(
                params.has("key") ? "session/reset-confirm/" : "session/reset/",
                params.has("key")
                  ? {
                      key: params.get("key"),
                      password: string(data, "password"),
                    }
                  : { email: string(data, "email") },
              );
              setDone(
                locale === "de"
                  ? "Anfrage verarbeitet. Prüfe dein Postfach oder melde dich mit deinem neuen Passwort an."
                  : "Request processed. Check your inbox or sign in with your new password.",
              );
            }
          }}
        >
          {(mode === "invitation" || mode === "register") && (
            <>
              <Field
                name="first_name"
                label={t.firstName}
                autoComplete="given-name"
                required={mode === "register"}
              />
              <Field
                name="last_name"
                label={t.lastName}
                autoComplete="family-name"
                required={mode === "register"}
              />
            </>
          )}
          {mode === "register" && (
            <Field
              name="email"
              label={t.email}
              type="email"
              autoComplete="email"
              required
            />
          )}
          {mode !== "verify-email" &&
            (mode === "invitation" ||
            mode === "register" ||
            params.has("key") ? (
              <Field
                name="password"
                label={t.password}
                type="password"
                minLength={12}
                autoComplete="new-password"
                required
              />
            ) : (
              <Field name="email" label={t.email} type="email" required />
            ))}
        </Form>
      )}
    </main>
  );
}
export function Profile() {
  const t = useText(),
    user = useUser(),
    [message, setMessage] = useState("");
  return (
    <div className="max-w-xl">
      <PageTitle title={t.profile} />
      <p className="mb-8 text-muted-foreground">{user.email}</p>
      <Form
        onSubmit={async (d) => {
          await mutate(
            "session/change/",
            {
              first_name: string(d, "first_name"),
              last_name: string(d, "last_name"),
            },
            "PATCH",
          );
          setMessage(t.save + " ✓");
        }}
      >
        <Field
          label={t.firstName}
          name="first_name"
          defaultValue={user.first_name}
          required
        />
        <Field
          label={t.lastName}
          name="last_name"
          defaultValue={user.last_name}
          required
        />
      </Form>
      <Notice message={message} />
      <Button variant="outline" className="mt-6" asChild>
        <button
          type="button"
          onClick={() =>
            window.location.assign(
              new URL("/auth/institutional/login/", window.location.origin)
                .href,
            )
          }
        >
          {t.institutional}
        </button>
      </Button>
    </div>
  );
}
