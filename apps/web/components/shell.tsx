"use client";
import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useLocale } from "next-intl";
import { useTheme } from "next-themes";
import {
  BookOpen,
  LifeBuoy,
  Shield,
  UserRound,
  Moon,
  Sun,
  Languages,
  LogOut,
  GraduationCap,
  ChevronsUpDown,
  LayoutDashboard,
  UserCheck,
} from "lucide-react";
import {
  Sidebar,
  SidebarProvider,
  SidebarContent,
  SidebarHeader,
  SidebarFooter,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
  SidebarTrigger,
  SidebarInset,
  useSidebar,
} from "@repo/design-system/components/ui/sidebar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@repo/design-system/components/ui/dropdown-menu";
import { mutate, type User } from "@repo/api-client";
import { useText } from "@/lib/hooks";
import { UserProvider } from "./providers";
export function Shell({
  user,
  children,
}: {
  user: User;
  children: React.ReactNode;
}) {
  const t = useText(),
    locale = useLocale(),
    path = usePathname(),
    links = [
      { href: "", label: t.dashboard, icon: LayoutDashboard },
      { href: "courses", label: t.courses, icon: BookOpen },
      { href: "submissions", label: t.submissions, icon: GraduationCap },
      ...(user.can_review_registrations
        ? [{ href: "registrations", label: t.registrations, icon: UserCheck }]
        : []),
      ...(user.is_admin
        ? [{ href: "admin", label: t.admin, icon: Shield }]
        : []),
    ];
  return (
    <UserProvider user={user}>
      <SidebarProvider>
        <CloseOnNavigation />
        <Sidebar>
          <nav aria-label={t.learning} className="flex h-full flex-col">
            <SidebarHeader className="px-5 py-7">
              <Link
                href={`/${locale}`}
                className="text-xl font-bold tracking-tight"
              >
                databrix<span className="text-primary">.</span>
              </Link>
            </SidebarHeader>
            <SidebarContent>
              <SidebarMenu className="px-3">
                {links.map(({ href, label, icon: Icon }) => (
                  <SidebarMenuItem key={href}>
                    <SidebarMenuButton
                      asChild
                      isActive={
                        href ? path.includes("/" + href) : path === `/${locale}`
                      }
                    >
                      <Link href={href ? `/${locale}/${href}` : `/${locale}`}>
                        <Icon />
                        {label}
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarContent>
            <SidebarFooter className="p-3">
              <AccountMenu user={user} />
            </SidebarFooter>
          </nav>
        </Sidebar>
        <SidebarInset>
          <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b bg-background/95 px-6 backdrop-blur">
            <SidebarTrigger />
          </header>
          <main
            id="main-content"
            className="mx-auto w-full max-w-7xl p-5 sm:p-10"
          >
            {children}
          </main>
        </SidebarInset>
      </SidebarProvider>
    </UserProvider>
  );
}

function CloseOnNavigation() {
  const path = usePathname(),
    { setOpenMobile } = useSidebar();
  useEffect(() => setOpenMobile(false), [path, setOpenMobile]);
  return null;
}

function AccountMenu({ user }: { user: User }) {
  const t = useText(),
    locale = useLocale(),
    path = usePathname(),
    router = useRouter(),
    { resolvedTheme, setTheme } = useTheme(),
    { isMobile } = useSidebar();
  const name = `${user.first_name} ${user.last_name}`.trim() || user.email;
  const initials =
    name
      .split(/\s+/)
      .map((part) => part[0])
      .join("")
      .slice(0, 2)
      .toUpperCase() || "?";
  const dark = resolvedTheme === "dark";
  const otherLocale = locale === "de" ? "en" : "de";
  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <SidebarMenuButton
              size="lg"
              className="data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground"
            >
              <span
                aria-hidden
                className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary text-xs font-semibold text-primary-foreground"
              >
                {initials}
              </span>
              <span className="sr-only">{t.account}: </span>
              <span className="grid flex-1 text-left leading-tight">
                <span className="truncate text-sm font-medium">{name}</span>
                <span className="truncate text-xs text-muted-foreground">
                  {user.email}
                </span>
              </span>
              <ChevronsUpDown className="ml-auto" />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            side={isMobile ? "bottom" : "right"}
            align="end"
            className="w-(--radix-dropdown-menu-trigger-width) min-w-60"
          >
            <DropdownMenuLabel className="font-normal">
              <p className="truncate text-sm font-medium">{name}</p>
              <p className="truncate text-xs text-muted-foreground">
                {user.email}
              </p>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuItem asChild>
                <Link href={`/${locale}/profile`}>
                  <UserRound />
                  {t.profile}
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link href={`/${locale}/support`}>
                  <LifeBuoy />
                  {t.support}
                </Link>
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuItem
                onSelect={() => {
                  document.cookie = `locale=${otherLocale}; Path=/; SameSite=Lax`;
                  // Emails follow this choice; a failed save must not block switching the UI.
                  void mutate(
                    "session/change/",
                    { language: otherLocale },
                    "PATCH",
                  ).catch(() => undefined);
                  router.push(path.replace(/^\/(de|en)/, `/${otherLocale}`));
                }}
              >
                <Languages />
                {otherLocale === "de" ? "Deutsch" : "English"}
              </DropdownMenuItem>
              <DropdownMenuItem
                onSelect={() => setTheme(dark ? "light" : "dark")}
              >
                {dark ? <Sun /> : <Moon />}
                {dark ? t.lightTheme : t.darkTheme}
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              onSelect={async () => {
                await mutate("session/change/", {}, "DELETE");
                router.push(`/${locale}/login`);
                router.refresh();
              }}
            >
              <LogOut />
              {t.logout}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  );
}
