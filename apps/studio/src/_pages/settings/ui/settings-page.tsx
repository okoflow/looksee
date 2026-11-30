"use client";

import { SidebarTrigger } from "@/shared/ui/sidebar";
import { useRetentionSettings } from "@/entities/retention";
import { useSessionUser } from "@/entities/session";
import { RetentionForm } from "@/features/settings/edit-retention";

function RetentionSection() {
  const settings = useRetentionSettings();

  const session = useSessionUser();

  if (session.isPending || !settings.data) {
    return (
      <p className="text-muted-foreground text-sm">
        {settings.isError ? "Couldn't load retention settings." : "Loading…"}
      </p>
    );
  }

  return <RetentionForm editable={session.data?.role === "owner"} settings={settings.data} />;
}

export function SettingsPage() {
  return (
    <div className="flex flex-col">
      <header className="flex h-12 shrink-0 items-center gap-2 border-b pr-3 pl-2">
        <SidebarTrigger />

        <h1 className="text-sm font-medium">Settings</h1>
      </header>

      <section className="flex flex-col gap-4 p-4">
        <div>
          <h2 className="text-sm font-medium">Retention</h2>

          <p className="text-muted-foreground text-sm">How long Looksee keeps stored evidence.</p>
        </div>

        <RetentionSection />
      </section>
    </div>
  );
}
