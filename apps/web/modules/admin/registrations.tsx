"use client";
import { useState } from "react";
import { type User, mutate } from "@repo/api-client";
import { Input } from "@repo/design-system/components/ui/input";
import {
  Table,
  TableHeader,
  TableHead,
  TableBody,
  TableRow,
  TableCell,
} from "@repo/design-system/components/ui/table";
import { PageTitle, Notice } from "@/components/common";
import { useText, useResource } from "@/lib/hooks";
import { useUser } from "@/components/providers";
import { AccountActions, AccountStatus } from "./accounts";

/** Administrators and authorised instructors: open registrations first, then student accounts. */
export function Registrations() {
  const t = useText(),
    self = useUser(),
    allowed = Boolean(self.can_review_registrations),
    r = useResource<User[]>(allowed ? "users/" : null),
    [message, setMessage] = useState(""),
    [query, setQuery] = useState("");
  if (!allowed) return <Notice message="403" />;
  const decide = async (id: number, method: "POST" | "DELETE") => {
    try {
      await mutate(`users/${id}/`, {}, method);
      setMessage("");
      await r.reload();
    } catch (e) {
      setMessage(e instanceof Error ? e.message : String(e));
    }
  };
  // Administrators also receive instructors/admins from the API; this page is about students.
  const students = (r.data ?? []).filter(
    (u) => !u.is_admin && !u.is_instructor,
  );
  const pending = students.filter((u) => u.approval_pending);
  const needle = query.trim().toLowerCase();
  const accounts = students.filter(
    (u) =>
      !u.approval_pending &&
      (!needle ||
        `${u.first_name} ${u.last_name} ${u.email}`
          .toLowerCase()
          .includes(needle)),
  );
  const rows = (list: User[]) =>
    list.map((u) => (
      <TableRow key={u.id}>
        <TableCell>
          {u.first_name} {u.last_name}
          <p className="text-xs text-muted-foreground">{u.email}</p>
        </TableCell>
        <TableCell>
          <AccountStatus u={u} />
        </TableCell>
        <TableCell>
          <div className="flex flex-wrap gap-2">
            <AccountActions u={u} selfId={self.id} decide={decide} />
          </div>
        </TableCell>
      </TableRow>
    ));
  const head = (
    <TableHeader>
      <TableRow>
        <TableHead>{t.profile}</TableHead>
        <TableHead>{t.status}</TableHead>
        <TableHead>{t.manage}</TableHead>
      </TableRow>
    </TableHeader>
  );
  return (
    <>
      <PageTitle title={t.registrations} />
      <Notice message={message || r.error} />
      <section className="mb-12">
        <h2 className="mb-4 text-xl font-semibold">
          {t.pendingRegistrations} ({pending.length})
        </h2>
        {pending.length ? (
          <Table>
            {head}
            <TableBody>{rows(pending)}</TableBody>
          </Table>
        ) : (
          <p className="text-muted-foreground">{t.noPendingRegistrations}</p>
        )}
      </section>
      <section>
        <h2 className="mb-4 text-xl font-semibold">{t.studentAccounts}</h2>
        <Input
          type="search"
          aria-label={t.searchAccounts}
          placeholder={t.searchAccounts}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="mb-4 max-w-sm"
        />
        <Table>
          {head}
          <TableBody>{rows(accounts)}</TableBody>
        </Table>
      </section>
    </>
  );
}
