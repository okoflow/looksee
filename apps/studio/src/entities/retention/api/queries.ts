import { queryOptions, useQuery } from "@tanstack/react-query";
import type { ApiMutationOptions } from "@/shared/api";
import { useInvalidatingMutation } from "@/shared/api";
import type { RetentionSettings } from "../model/schema";
import { retentionSettings } from "./retention-settings";

export const retentionSettingsQueryKeys = {
  root: ["settings", "retention"] as const,
};

const retentionSettingsQueries = {
  current: () => {
    return queryOptions({ queryKey: retentionSettingsQueryKeys.root, queryFn: retentionSettings.get });
  },
};

export function useRetentionSettings() {
  return useQuery(retentionSettingsQueries.current());
}

export function useUpdateRetentionSettings(options: ApiMutationOptions<RetentionSettings, RetentionSettings> = {}) {
  return useInvalidatingMutation(retentionSettings.update, retentionSettingsQueryKeys.root, options);
}
