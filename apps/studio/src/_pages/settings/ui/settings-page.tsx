"use client";

import { SidebarTrigger } from "@/shared/ui/sidebar";
import { useRetentionSettings } from "@/entities/retention";
import { useSessionUser } from "@/entities/session";
import { RetentionForm } from "@/features/settings/edit-retention";

function RetentionSection() {
  const settings = useRetentionSettings();
  const session = useSessionUser();

  if (settings.isPending || session.isPending) {
    return <p className="text-muted-foreground text-sm">Loading…</p>;
  }

  if (settings.isError) {
    return <p className="text-muted-foreground text-sm">Couldn't load retention settings.</p>;
  }

  return <RetentionForm editable={session.data?.role === "owner"} settings={settings.data} />;
}

export function SettingsPage() {
  return (
    <div className="flex flex-col">
      <header className="flex h-12 shrink-0 items-center gap-2 border-b px-3">
        <SidebarTrigger className="-ml-1" />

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
