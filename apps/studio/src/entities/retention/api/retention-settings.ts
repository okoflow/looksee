import { api } from "@/shared/api";
import type { RetentionSettings } from "../model/schema";
import { retentionSettingsSchema } from "../model/schema";

export const retentionSettings = {
  async get(): Promise<RetentionSettings> {
    const payload: unknown = await api.get("settings/retention").json();

    return retentionSettingsSchema.parse(payload);
  },

  async update(input: Partial<RetentionSettings>): Promise<RetentionSettings> {
    const payload: unknown = await api.patch("settings/retention", { json: input }).json();

    return retentionSettingsSchema.parse(payload);
  },
};
