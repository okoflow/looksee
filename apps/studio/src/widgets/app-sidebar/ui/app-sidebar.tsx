"use client";

import { BookOpenIcon, BoxIcon, KeyRoundIcon, LogOutIcon, SettingsIcon, StarIcon, WorkflowIcon } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { getDocsUrl, getGithubUrl } from "@/shared/config";
import logomark from "@/shared/ui/logomark.svg";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/shared/ui/sidebar";
import { useLogout, useSessionUser } from "@/entities/session";
import { stopAllWebcamSessions } from "@/features/camera/publish-webcam";
import { formatStars, useGithubStars } from "../lib/use-github-stars";
import { GithubMarkIcon } from "./github-mark-icon";

export function AppSidebar() {
  const pathname = usePathname();
  const router = useRouter();

  const githubUrl = getGithubUrl();

  const stars = useGithubStars(githubUrl);

  const session = useSessionUser();

  const logout = useLogout({
    onSuccess: () => {
      stopAllWebcamSessions();

      router.push("/login");
      router.refresh();
    },
  });

  useEffect(() => {
    return stopAllWebcamSessions;
  }, []);

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton render={<Link href="/" />} tooltip="Looksee">
              <Image alt="Looksee" className="size-5 shrink-0" src={logomark} />

              <span className="font-semibold">Looksee</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton
                  isActive={pathname === "/" || pathname.startsWith("/workflows/")}
                  render={<Link href="/" />}
                  tooltip="Workflows"
                >
                  <WorkflowIcon />

                  <span>Workflows</span>
                </SidebarMenuButton>
              </SidebarMenuItem>

              <SidebarMenuItem>
                <SidebarMenuButton
                  isActive={pathname.startsWith("/credentials")}
                  render={<Link href="/credentials" />}
                  tooltip="Credentials"
                >
                  <KeyRoundIcon />

                  <span>Credentials</span>
                </SidebarMenuButton>
              </SidebarMenuItem>

              <SidebarMenuItem>
                <SidebarMenuButton
                  isActive={pathname.startsWith("/models")}
                  render={<Link href="/models" />}
                  tooltip="Models"
                >
                  <BoxIcon />

                  <span>Models</span>
                </SidebarMenuButton>
              </SidebarMenuItem>

              {session.data?.role === "owner" ? (
                <SidebarMenuItem>
                  <SidebarMenuButton
                    isActive={pathname.startsWith("/settings")}
                    render={<Link href="/settings" />}
                    tooltip="Settings"
                  >
                    <SettingsIcon />

                    <span>Settings</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ) : null}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              render={<a href={getDocsUrl()} rel="noreferrer" target="_blank" />}
              tooltip="Documentation"
            >
              <BookOpenIcon />

              <span>Documentation</span>
            </SidebarMenuButton>
          </SidebarMenuItem>

          <SidebarMenuItem>
            <SidebarMenuButton render={<a href={githubUrl} rel="noreferrer" target="_blank" />} tooltip="GitHub">
              <GithubMarkIcon />

              <span>GitHub</span>

              {typeof stars.data === "number" ? (
                <span className="text-muted-foreground ml-auto flex items-center gap-1 text-xs">
                  <StarIcon className="size-3" />

                  {formatStars(stars.data)}
                </span>
              ) : null}
            </SidebarMenuButton>
          </SidebarMenuItem>

          {session.data ? (
            <SidebarMenuItem>
              <SidebarMenuButton className="pointer-events-none" tooltip={session.data.email}>
                <span className="bg-primary/15 text-primary flex size-4 shrink-0 items-center justify-center rounded-full text-[10px] font-medium uppercase">
                  {session.data.name.charAt(0)}
                </span>

                <span className="truncate">{session.data.name}</span>
              </SidebarMenuButton>

              <SidebarMenuAction aria-label="Sign out" onClick={() => logout.mutate()} title="Sign out">
                <LogOutIcon />
              </SidebarMenuAction>
            </SidebarMenuItem>
          ) : null}
        </SidebarMenu>
      </SidebarFooter>

      <SidebarRail />
    </Sidebar>
  );
}
