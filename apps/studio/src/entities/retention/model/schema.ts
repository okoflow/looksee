import { z } from "zod";

export const MAX_RETENTION_DAYS = 3650;

const retentionDaysSchema = z.number().int().min(0).max(MAX_RETENTION_DAYS);

export const retentionSettingsSchema = z.object({
  snapshots_days: retentionDaysSchema,
  alerts_days: retentionDaysSchema,
  deliveries_days: retentionDaysSchema,
});

export type RetentionSettings = z.infer<typeof retentionSettingsSchema>;
