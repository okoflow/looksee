"use client";

import { Trash2Icon } from "lucide-react";
import { useState } from "react";
import { cn } from "@/shared/lib/cn";
import { formatBytes } from "@/shared/lib/format-bytes";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { TableCell, TableRow } from "@/shared/ui/table";
import type { LibraryModel } from "@/entities/inference-model";
import { InstallModelButton, RemoveModelDialog } from "@/features/models/manage-models";

export interface ModelRowData {
  classCount: number;
  description: string;
  id: string;
  library: LibraryModel | null;
  name: string;
}

function DownloadProgress({ model }: { model: LibraryModel }) {
  const percent = model.size_bytes > 0 ? Math.min(100, (model.downloaded_bytes / model.size_bytes) * 100) : 0;

  return (
    <div className="flex min-w-40 flex-col gap-1">
      <div
        aria-label={`Downloading ${model.name}`}
        aria-valuemax={100}
        aria-valuemin={0}
        aria-valuenow={Math.round(percent)}
        className="bg-muted h-1.5 overflow-hidden rounded-full"
        role="progressbar"
      >
        <div className="bg-primary h-full transition-[width]" style={{ width: `${percent}%` }} />
      </div>

      <span className="text-muted-foreground text-xs">
        {formatBytes(model.downloaded_bytes)} of {formatBytes(model.size_bytes)}
      </span>
    </div>
  );
}

function ModelStatus({ installed, library }: { installed: boolean; library: LibraryModel | null }) {
  if (library?.state === "downloading") {
    return <DownloadProgress model={library} />;
  }

  if (installed) {
    return <Badge variant="secondary">Installed</Badge>;
  }

  if (library?.locked) {
    return <span className="text-muted-foreground text-xs">Requires Enterprise</span>;
  }

  if (library?.state === "failed") {
    return <span className="text-destructive text-xs">{library.error ?? "Download failed"}</span>;
  }

  return <span className="text-muted-foreground text-xs">Not installed</span>;
}

interface ModelRowProps {
  canManage: boolean;
  row: ModelRowData;
}

export function ModelRow({ canManage, row }: ModelRowProps) {
  const [isRemoveOpen, setIsRemoveOpen] = useState(false);

  const { library } = row;

  const isInstalled = library === null || library.state === "installed";
  const isLocked = !isInstalled && library.locked;
  const canInstall = canManage && !(isInstalled || isLocked) && library.state !== "downloading";

  return (
    <TableRow className={cn({ "text-muted-foreground": isLocked })}>
      <TableCell className="whitespace-normal">
        <div className="font-medium">{row.name}</div>

        {row.description ? <div className="text-muted-foreground text-xs">{row.description}</div> : null}
      </TableCell>

      <TableCell>{row.classCount}</TableCell>

      <TableCell>{library ? formatBytes(library.size_bytes) : "—"}</TableCell>

      <TableCell>
        <ModelStatus installed={isInstalled} library={library} />
      </TableCell>

      <TableCell className="text-right">
        {canInstall ? <InstallModelButton model={library} /> : null}

        {canManage && isInstalled ? (
          <Button
            aria-label={`Remove ${row.name}`}
            onClick={() => {
              setIsRemoveOpen(true);
            }}
            size="icon-sm"
            variant="ghost"
          >
            <Trash2Icon />
          </Button>
        ) : null}
      </TableCell>

      <RemoveModelDialog modelId={row.id} name={row.name} onOpenChange={setIsRemoveOpen} open={isRemoveOpen} />
    </TableRow>
  );
}
