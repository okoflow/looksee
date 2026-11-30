import { api } from "@/shared/api";
import type { LibraryModel } from "../model/schema";
import { libraryModelSchema, libraryModelsSchema } from "../model/schema";

export const modelLibrary = {
  async list(): Promise<LibraryModel[]> {
    const payload: unknown = await api.get("models/library").json();

    return libraryModelsSchema.parse(payload);
  },

  async install(id: string): Promise<LibraryModel> {
    const payload: unknown = await api.post(`models/library/${id}/install`).json();

    return libraryModelSchema.parse(payload);
  },

  async remove(id: string): Promise<void> {
    await api.delete(`models/${id}`);
  },
};
