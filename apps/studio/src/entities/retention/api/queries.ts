import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiMutationOptions } from "@/shared/api";
import type { RetentionSettings } from "../model/schema";
import { retentionSettings } from "./retention-settings";

const retentionQuery = queryOptions({
  queryKey: ["settings", "retention"] as const,
  queryFn: retentionSettings.get,
  staleTime: 0,
  refetchOnWindowFocus: true,
});

export function useRetentionSettings() {
  return useQuery(retentionQuery);
}

export function useUpdateRetentionSettings(
  options: ApiMutationOptions<RetentionSettings, Partial<RetentionSettings>> = {}
) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: retentionSettings.update,
    ...options,
    onSuccess: async (saved, ...args) => {
      await queryClient.cancelQueries({ queryKey: retentionQuery.queryKey });
      queryClient.setQueryData(retentionQuery.queryKey, saved);

      return options.onSuccess?.(saved, ...args);
    },
  });
}
