import { z } from "zod";

export const EVENT_KIND_MAX_LENGTH = 64;

export const modelIdSchema = z
  .string()
  .min(1)
  .max(64)
  .regex(/^[a-z0-9_-]+$/u);

export const eventKindSchema = z
  .string()
  .min(1)
  .max(EVENT_KIND_MAX_LENGTH)
  .regex(/^[A-Z][A-Z0-9_]*$/u);

const inferenceModelClassSchema = z.object({
  label: z.string().min(1).max(128),
  event_kind: eventKindSchema.nullable(),
});

const inferenceModelSchema = z.object({
  id: modelIdSchema,
  name: z.string().min(1).max(128),
  classes: z.array(inferenceModelClassSchema),
  recommended_confidence_threshold: z.number().min(0).max(1).nullable(),
});

export const inferenceModelsSchema = z.array(inferenceModelSchema);

export type InferenceModel = z.infer<typeof inferenceModelSchema>;

const libraryModelStateSchema = z.enum(["available", "downloading", "installed", "failed"]);

export const libraryModelSchema = z.object({
  id: modelIdSchema,
  name: z.string(),
  description: z.string(),
  class_count: z.number().int().nonnegative(),
  size_bytes: z.number().int().nonnegative(),
  license: z.string(),
  requires_license: z.boolean(),
  locked: z.boolean(),
  state: libraryModelStateSchema,
  downloaded_bytes: z.number().int().nonnegative(),
  error: z.string().nullable(),
});

export const libraryModelsSchema = z.array(libraryModelSchema);

export type LibraryModel = z.infer<typeof libraryModelSchema>;
