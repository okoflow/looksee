import { queryOptions, useQuery } from "@tanstack/react-query";
import type { ApiMutationOptions } from "@/shared/api";
import { useInvalidatingMutation } from "@/shared/api";
import type { LibraryModel } from "../model/schema";
import { listInferenceModels } from "./inference-models";
import { modelLibrary } from "./library";

const MODEL_REFETCH_INTERVAL_MS = 15_000;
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
      refetchInterval: MODEL_REFETCH_INTERVAL_MS,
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

        return downloading ? DOWNLOAD_PROGRESS_INTERVAL_MS : MODEL_REFETCH_INTERVAL_MS;
      },
      refetchOnWindowFocus: true,
    });
  },
};

export function useInferenceModels() {
  return useQuery(inferenceModelQueries.list());
}

export function useModelLibrary() {
  return useQuery(inferenceModelQueries.library());
}

export function useInstallModel(options: ApiMutationOptions<LibraryModel, string> = {}) {
  return useInvalidatingMutation(modelLibrary.install, inferenceModelQueryKeys.root, options);
}

export function useRemoveModel(options: ApiMutationOptions<void, string> = {}) {
  return useInvalidatingMutation(modelLibrary.remove, inferenceModelQueryKeys.root, options);
}
