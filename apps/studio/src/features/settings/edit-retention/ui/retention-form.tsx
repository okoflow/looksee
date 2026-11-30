"use client";

import type { FormEventHandler } from "react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/shared/ui/button";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/shared/ui/field";
import { Input } from "@/shared/ui/input";
import type { RetentionSettings } from "@/entities/retention";
import { MAX_RETENTION_DAYS, useUpdateRetentionSettings } from "@/entities/retention";

type RetentionKey = keyof RetentionSettings;

const RETENTION_FIELDS: { description: string; key: RetentionKey; label: string }[] = [
  { key: "snapshots_days", label: "Snapshots", description: "Frames saved with alerts." },
  { key: "alerts_days", label: "Alerts", description: "Alert history shown in the monitor." },
  {
    key: "deliveries_days",
    label: "Notification deliveries",
    description: "Sent and failed deliveries. Pending ones are never removed.",
  },
];

interface RetentionFormProps {
  editable: boolean;
  settings: RetentionSettings;
}

function toDraft(settings: RetentionSettings): Record<RetentionKey, string> {
  return {
    snapshots_days: String(settings.snapshots_days),
    alerts_days: String(settings.alerts_days),
    deliveries_days: String(settings.deliveries_days),
  };
}

export function RetentionForm({ editable, settings }: RetentionFormProps) {
  const [draft, setDraft] = useState(() => {
    return toDraft(settings);
  });

  const update = useUpdateRetentionSettings({
    onSuccess: (saved) => {
      setDraft(toDraft(saved));
      toast.success("Retention saved");
    },
    onError: (error) => {
      toast.error(error.message);
    },
  });

  const handleSubmit: FormEventHandler<HTMLFormElement> = (event) => {
    event.preventDefault();
    update.mutate({
      snapshots_days: Number(draft.snapshots_days),
      alerts_days: Number(draft.alerts_days),
      deliveries_days: Number(draft.deliveries_days),
    });
  };

  return (
    <form className="flex max-w-md flex-col gap-4" onSubmit={handleSubmit}>
      <FieldGroup>
        {RETENTION_FIELDS.map((field) => {
          const id = `retention-${field.key}`;

          return (
            <Field key={field.key}>
              <FieldLabel htmlFor={id}>{field.label}, days</FieldLabel>

              <Input
                disabled={!editable}
                id={id}
                inputMode="numeric"
                max={MAX_RETENTION_DAYS}
                min={0}
                onChange={(event) => {
                  const { value } = event.currentTarget;

                  setDraft((current) => {
                    return { ...current, [field.key]: value };
                  });
                }}
                required
                step={1}
                type="number"
                value={draft[field.key]}
              />

              <FieldDescription>{field.description}</FieldDescription>
            </Field>
          );
        })}
      </FieldGroup>

      <FieldDescription>Records older than this are deleted within an hour. 0 keeps them forever.</FieldDescription>

      {editable ? (
        <div>
          <Button disabled={update.isPending} type="submit">
            Save
          </Button>
        </div>
      ) : (
        <FieldDescription>Only the owner can change retention.</FieldDescription>
      )}
    </form>
  );
}
