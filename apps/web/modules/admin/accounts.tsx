"use client";
import { type User } from "@repo/api-client";
import { Button } from "@repo/design-system/components/ui/button";
import { useText } from "@/lib/hooks";

export type Decide = (id: number, method: "POST" | "DELETE") => void;

/** Pending (with email state), active or deactivated. */
export function AccountStatus({ u }: { u: User }) {
  const t = useText();
  if (u.approval_pending)
    return (
      <span className="text-sm">
        {t.awaitingApproval}
        {!u.email_verified && (
          <span className="block text-xs text-muted-foreground">
            {t.emailUnverified}
          </span>
        )}
      </span>
    );
  return u.is_active ? (
    <span className="text-sm">✓</span>
  ) : (
    <span className="text-sm text-muted-foreground">{t.deactivated}</span>
  );
}

/**
 * Accept/reject a registration, deactivate, reactivate or delete. The server decides what is allowed
 * (history-safe delete, reviewers limited to student accounts); this only offers the fitting buttons.
 */
export function AccountActions({
  u,
  selfId,
  decide,
}: {
  u: User;
  selfId: number;
  decide: Decide;
}) {
  const t = useText();
  const confirmed = (action: string) => confirm(`${action}: ${u.email}?`);
  if (u.approval_pending)
    return (
      <>
        <Button
          onClick={() => decide(u.id, "POST")}
          aria-label={`${t.approve}: ${u.email}`}
        >
          {t.approve}
        </Button>
        <Button
          variant="outline"
          onClick={() => confirmed(t.reject) && decide(u.id, "DELETE")}
          aria-label={`${t.reject}: ${u.email}`}
        >
          {t.reject}
        </Button>
      </>
    );
  if (u.is_active)
    return (
      <Button
        disabled={u.id === selfId}
        variant="ghost"
        aria-label={`${t.deactivate}: ${u.email}`}
        onClick={() => confirmed(t.deactivate) && decide(u.id, "DELETE")}
      >
        {t.deactivate}
      </Button>
    );
  return (
    <>
      <Button
        variant="outline"
        aria-label={`${t.activate}: ${u.email}`}
        onClick={() => decide(u.id, "POST")}
      >
        {t.activate}
      </Button>
      <Button
        variant="ghost"
        aria-label={`${t.deletePermanently}: ${u.email}`}
        onClick={() => confirmed(t.deletePermanently) && decide(u.id, "DELETE")}
      >
        {t.deletePermanently}
      </Button>
    </>
  );
}
