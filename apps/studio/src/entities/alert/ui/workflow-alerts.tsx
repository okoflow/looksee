"use client";

import { SparklesIcon, XIcon } from "lucide-react";
import { cn } from "@/shared/lib/cn";
import { formatClockTime } from "@/shared/lib/format-time";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { ScrollArea } from "@/shared/ui/scroll-area";
import { Skeleton } from "@/shared/ui/skeleton";
import { eventKindLabel } from "@/entities/inference-model/@x/alert";
import { useAlerts, useDeleteAlert } from "../api/queries";
import { resolveSnapshotUrl } from "../lib/snapshot-url";
import { SnapshotPreview } from "./snapshot-preview";

const ALERT_LIMIT = 50;

interface WorkflowAlertsProps {
  workflowId: string;
}

export function WorkflowAlerts({ workflowId }: WorkflowAlertsProps) {
  const alerts = useAlerts({ workflow_id: workflowId, limit: ALERT_LIMIT });

  const deleteAlert = useDeleteAlert();

  if (alerts.isPending) {
    return <Skeleton className="h-full w-full" />;
  }

  if (alerts.data === undefined) {
    return (
      <div className="text-muted-foreground flex h-full items-center justify-center text-sm">Couldn't load alerts.</div>
    );
  }

  if (alerts.data.length === 0) {
    return (
      <div className="text-muted-foreground flex h-full items-center justify-center p-6 text-center text-sm">
        No alerts yet. An Alert node records them here when the flow fires.
      </div>
    );
  }

  return (
    <ScrollArea className="h-full">
      <ul className="divide-y">
        {alerts.data.map((alert) => {
          const snapshotUrl = resolveSnapshotUrl(alert.payload.snapshot_url);
          const { ai_answer: aiAnswer, ai_description: aiDescription } = alert.payload;

          const hasAiDetails = aiAnswer !== undefined || Boolean(aiDescription);

          const handleDelete = () => {
            deleteAlert.mutate(alert.id);
          };

          return (
            <li
              className={cn("flex gap-2 px-3", {
                "items-center py-1.5": !hasAiDetails,
                "items-start py-2": hasAiDetails,
              })}
              key={alert.id}
            >
              <span className="text-muted-foreground shrink-0 font-mono text-xs">
                {formatClockTime(alert.created_at)}
              </span>

              <Badge variant={alert.severity === "critical" ? "destructive" : "outline"}>{alert.severity}</Badge>

              {snapshotUrl ? <SnapshotPreview caption={eventKindLabel(alert.kind)} url={snapshotUrl} /> : null}

              {hasAiDetails ? (
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <span className="truncate text-sm">{alert.message}</span>

                  <p className="text-muted-foreground line-clamp-2 text-xs leading-5" title={aiDescription}>
                    {aiAnswer === undefined ? null : (
                      <Badge
                        className="mr-1.5 bg-fuchsia-500/15 align-middle text-fuchsia-700"
                        title="Answer of the AI check"
                      >
                        <SparklesIcon data-icon="inline-start" />
                        AI: {aiAnswer}
                      </Badge>
                    )}

                    {aiDescription}
                  </p>
                </div>
              ) : (
                <span className="truncate text-sm">{alert.message}</span>
              )}

              <Button
                aria-label="Delete alert"
                className="ml-auto shrink-0"
                onClick={handleDelete}
                size="icon-xs"
                variant="ghost"
              >
                <XIcon />
              </Button>
            </li>
          );
        })}
      </ul>
    </ScrollArea>
  );
}
