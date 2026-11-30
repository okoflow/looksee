"use client";

import { DownloadIcon, RotateCcwIcon } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/shared/ui/button";
import type { LibraryModel } from "@/entities/inference-model";
import { useInstallModel } from "@/entities/inference-model";

interface InstallModelButtonProps {
  model: LibraryModel;
}

export function InstallModelButton({ model }: InstallModelButtonProps) {
  const install = useInstallModel({
    onError: (error) => {
      toast.error(error.message);
    },
  });

  const retry = model.state === "failed";

  return (
    <Button
      disabled={install.isPending}
      onClick={() => {
        install.mutate(model.id);
      }}
      size="sm"
      variant="outline"
    >
      {retry ? <RotateCcwIcon data-icon="inline-start" /> : <DownloadIcon data-icon="inline-start" />}
      {retry ? "Retry" : "Download"}
    </Button>
  );
}
