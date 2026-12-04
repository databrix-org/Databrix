"use client";
import { useState } from "react";
import { Lock, LockOpen, Plus, UserRound, X } from "lucide-react";
import { type Course, mutate } from "@repo/api-client";
import { Badge } from "@repo/design-system/components/ui/badge";
import { Button } from "@repo/design-system/components/ui/button";
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@repo/design-system/components/ui/card";
import { Input } from "@repo/design-system/components/ui/input";
import { Failure, Loading, Notice, PageTitle } from "@/components/common";
import { useResource, useText } from "@/lib/hooks";
import { openNotebookLab } from "@/lib/notebook";

type Person = { id: number; first_name: string; last_name: string };
type Team = {
  id: number;
  number: number | null;
  name: string;
  members: Person[];
  free: number;
};
type Lobby = {
  team_size: number;
  locked: boolean;
  my_team: number | null;
  manage: boolean;
  teams: Team[];
  looking: Person[];
  solo: Person[];
};

const initials = (p: Person) =>
  `${p.first_name[0] ?? ""}${p.last_name[0] ?? ""}`.toUpperCase() || "?";

function Seat({
  person,
  onRemove,
}: {
  person?: Person;
  onRemove?: () => void;
}) {
  if (!person)
    return (
      <li className="flex h-10 items-center gap-3 rounded-md border border-dashed px-3 text-sm text-muted-foreground">
        <UserRound className="size-4" aria-hidden /> —
      </li>
    );
  return (
    <li className="flex h-10 items-center gap-3 rounded-md bg-muted/60 px-3 text-sm">
      <span
        aria-hidden
        className="flex size-7 items-center justify-center rounded-full bg-primary text-[11px] font-semibold text-primary-foreground"
      >
        {initials(person)}
      </span>
      <span className="flex-1 truncate">
        {person.first_name} {person.last_name}
      </span>
      {onRemove && (
        <Button variant="ghost" size="icon" aria-label="×" onClick={onRemove}>
          <X />
        </Button>
      )}
    </li>
  );
}

export function Teams({ course }: { course: number }) {
  const t = useText(),
    c = useResource<Course>(`courses/${course}/`),
    r = useResource<Lobby>(`courses/${course}/lobby/`),
    [message, setMessage] = useState(""),
    [newName, setNewName] = useState("");
  async function run(action: () => Promise<unknown>) {
    setMessage("");
    try {
      await action();
      await r.reload();
    } catch (e) {
      setMessage(e instanceof Error ? e.message : String(e));
    }
  }
  if (r.error) return <Failure error={r.error} retry={r.reload} />;
  if (!r.data) return <Loading />;
  const lobby = r.data,
    open = !lobby.locked,
    title = (team: Team) => team.name || `Team ${team.number ?? ""}`;
  return (
    <>
      <PageTitle title={t.lobby} description={c.data?.title}>
        <Badge
          variant={lobby.locked ? "secondary" : "outline"}
          className="gap-1"
        >
          {lobby.locked ? (
            <Lock className="size-3" />
          ) : (
            <LockOpen className="size-3" />
          )}
          {t.teamSize}: {lobby.team_size}
        </Badge>
      </PageTitle>
      <Notice message={message || (lobby.locked ? t.teamsLocked : "")} />

      {lobby.manage && (
        <Card className="mb-8">
          <CardContent className="flex flex-wrap items-end gap-4">
            <form
              className="flex items-end gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                const size = Number(new FormData(e.currentTarget).get("size"));
                run(() =>
                  mutate(`courses/${course}/`, { max_members: size }, "PATCH"),
                );
              }}
            >
              <label className="text-sm">
                {t.teamSize}
                <Input
                  name="size"
                  type="number"
                  min={1}
                  max={100}
                  defaultValue={lobby.team_size}
                  className="mt-1 w-24"
                />
              </label>
              <Button type="submit" variant="outline">
                {t.save}
              </Button>
            </form>
            <Button
              variant="outline"
              onClick={() =>
                run(() =>
                  mutate(
                    `courses/${course}/`,
                    { teams_locked: !lobby.locked },
                    "PATCH",
                  ),
                )
              }
            >
              {lobby.locked ? <LockOpen /> : <Lock />}
              {lobby.locked ? t.unlockTeams : t.lockTeams}
            </Button>
            <Button onClick={() => run(() => mutate("groups/", { course }))}>
              <Plus />
              {t.createTeam}
            </Button>
          </CardContent>
        </Card>
      )}

      {!lobby.manage && open && lobby.my_team === null && (
        <form
          className="mb-8 flex max-w-md items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => mutate("groups/", { course, name: newName }));
            setNewName("");
          }}
        >
          <label className="flex-1 text-sm">
            {t.teamName}
            <Input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              maxLength={60}
              className="mt-1"
            />
          </label>
          <Button type="submit">
            <Plus />
            {t.createTeam}
          </Button>
        </form>
      )}

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        {lobby.teams.map((team) => {
          const mine = team.id === lobby.my_team;
          return (
            <Card
              key={team.id}
              className={mine ? "ring-2 ring-primary" : undefined}
            >
              <CardHeader className="flex-row items-center justify-between gap-2">
                <CardTitle className="truncate text-lg">
                  {title(team)}
                </CardTitle>
                {mine ? (
                  <Badge>{t.yourTeam}</Badge>
                ) : team.free === 0 ? (
                  <Badge variant="secondary">{t.full}</Badge>
                ) : (
                  <Badge variant="outline">
                    {team.free} {t.seatsFree}
                  </Badge>
                )}
              </CardHeader>
              <CardContent>
                <ul className="space-y-2" aria-label={title(team)}>
                  {team.members.map((m) => (
                    <Seat
                      key={m.id}
                      person={m}
                      onRemove={
                        lobby.manage
                          ? () =>
                              run(() =>
                                mutate(`groups/${team.id}/leave/`, {
                                  user_id: m.id,
                                }),
                              )
                          : undefined
                      }
                    />
                  ))}
                  {Array.from({ length: team.free }, (_, i) => (
                    <Seat key={`free-${i}`} />
                  ))}
                </ul>
                {(lobby.manage || (mine && open)) && (
                  <form
                    className="mt-4 flex gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const name = String(
                        new FormData(e.currentTarget).get("name") || "",
                      );
                      run(() =>
                        mutate(`groups/${team.id}/`, { name }, "PATCH"),
                      );
                    }}
                  >
                    <Input
                      name="name"
                      aria-label={t.teamName}
                      defaultValue={team.name}
                      maxLength={60}
                      placeholder={t.teamName}
                    />
                    <Button type="submit" variant="outline">
                      {t.rename}
                    </Button>
                  </form>
                )}
              </CardContent>
              <CardFooter className="flex-wrap gap-2">
                {!lobby.manage &&
                  open &&
                  lobby.my_team === null &&
                  team.free > 0 && (
                    <Button
                      onClick={() =>
                        run(() => mutate(`groups/${team.id}/join/`))
                      }
                    >
                      {t.join}
                    </Button>
                  )}
                {!lobby.manage && open && mine && (
                  <Button
                    variant="outline"
                    onClick={() =>
                      run(() => mutate(`groups/${team.id}/leave/`))
                    }
                  >
                    {t.leave}
                  </Button>
                )}
                {lobby.manage && (
                  <>
                    <Button
                      variant="outline"
                      onClick={() =>
                        run(async () => {
                          const status = await openNotebookLab(course, {
                            team: team.id,
                          });
                          if (status !== "ready") setMessage(t.pendingLab);
                        })
                      }
                    >
                      {t.openWorkspace}
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() =>
                        confirm(`${t.delete}?`) &&
                        run(() => mutate(`groups/${team.id}/`, {}, "DELETE"))
                      }
                    >
                      {t.delete}
                    </Button>
                  </>
                )}
              </CardFooter>
            </Card>
          );
        })}
      </div>
      {!lobby.teams.length && (
        <p className="text-muted-foreground">{t.noRecords}</p>
      )}

      <section aria-labelledby="looking" className="mt-12">
        <h2 id="looking" className="mb-4 text-lg font-semibold">
          {t.lookingForTeam} ({lobby.looking.length})
        </h2>
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {lobby.looking.map((p) => (
            <li
              key={p.id}
              className="flex items-center gap-3 rounded-md border px-3 py-2 text-sm"
            >
              <span
                aria-hidden
                className="flex size-7 items-center justify-center rounded-full bg-muted text-[11px] font-semibold"
              >
                {initials(p)}
              </span>
              <span className="flex-1 truncate">
                {p.first_name} {p.last_name}
              </span>
              {lobby.manage && lobby.teams.length > 0 && (
                <select
                  aria-label={`${t.assignTo}: ${p.first_name} ${p.last_name}`}
                  defaultValue=""
                  className="h-8 rounded-md border bg-background px-2 text-sm"
                  onChange={(e) =>
                    e.target.value &&
                    run(() =>
                      mutate(`groups/${e.target.value}/assign/`, {
                        user_id: p.id,
                      }),
                    )
                  }
                >
                  <option value="" disabled>
                    {t.assignTo}
                  </option>
                  {lobby.teams.map((team) => (
                    <option
                      key={team.id}
                      value={team.id}
                      disabled={team.free === 0}
                    >
                      {title(team)}
                    </option>
                  ))}
                </select>
              )}
            </li>
          ))}
        </ul>
      </section>

      {lobby.solo.length > 0 && (
        <section aria-labelledby="solo" className="mt-12">
          <h2 id="solo" className="mb-4 text-lg font-semibold">
            {t.workingAlone} ({lobby.solo.length})
          </h2>
          <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {lobby.solo.map((p) => (
              <li
                key={p.id}
                className="flex items-center gap-3 rounded-md border px-3 py-2 text-sm"
              >
                <span
                  aria-hidden
                  className="flex size-7 items-center justify-center rounded-full bg-muted text-[11px] font-semibold"
                >
                  {initials(p)}
                </span>
                <span className="flex-1 truncate">
                  {p.first_name} {p.last_name}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
