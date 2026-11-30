import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiMutationOptions } from "@/shared/api";
import type { LibraryModel } from "../model/schema";
import { listInferenceModels } from "./inference-models";
import { modelLibrary } from "./library";

const INFERENCE_MODEL_REFETCH_INTERVAL_MS = 15_000;
const DOWNLOAD_PROGRESS_INTERVAL_MS = 1000;

const inferenceModelQueryKeys = {
  root: ["inference-models"] as const,
  list: () => {
    return [...inferenceModelQueryKeys.root, "list"] as const;
  },
  library: () => {
    return [...inferenceModelQueryKeys.root, "library"] as const;
  },
};

const inferenceModelQueries = {
  list: () => {
    return queryOptions({
      queryKey: inferenceModelQueryKeys.list(),
      queryFn: listInferenceModels,
      refetchInterval: INFERENCE_MODEL_REFETCH_INTERVAL_MS,
      refetchOnWindowFocus: true,
    });
  },
  library: () => {
    return queryOptions({
      queryKey: inferenceModelQueryKeys.library(),
      queryFn: modelLibrary.list,
      refetchInterval: (query) => {
        const downloading = query.state.data?.some((model) => {
          return model.state === "downloading";
        });

        return downloading ? DOWNLOAD_PROGRESS_INTERVAL_MS : false;
      },
    });
  },
};

export function useInferenceModels() {
  return useQuery(inferenceModelQueries.list());
}

export function useModelLibrary() {
  return useQuery(inferenceModelQueries.library());
}

function useModelMutation<TData>(
  mutationFn: (id: string) => Promise<TData>,
  options: ApiMutationOptions<TData, string>
) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn,
    ...options,
    onSuccess: async (...args) => {
      await queryClient.invalidateQueries({ queryKey: inferenceModelQueryKeys.root });

      options.onSuccess?.(...args);
    },
  });
}

export function useInstallModel(options: ApiMutationOptions<LibraryModel, string> = {}) {
  return useModelMutation(modelLibrary.install, options);
}

export function useRemoveModel(options: ApiMutationOptions<void, string> = {}) {
  return useModelMutation(modelLibrary.remove, options);
}
