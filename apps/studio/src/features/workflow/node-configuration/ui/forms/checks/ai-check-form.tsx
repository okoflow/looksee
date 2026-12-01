"use client";

import type { ChangeEventHandler } from "react";
import { Button } from "@/shared/ui/button";
import { Field, FieldDescription, FieldLabel } from "@/shared/ui/field";
import { HintedFieldLabel } from "@/shared/ui/hint";
import { Input } from "@/shared/ui/input";
import { Textarea } from "@/shared/ui/textarea";
import type { AiCheckOnError } from "@/entities/workflow";
import { TEXT_LIMITS } from "@/entities/workflow";
import { SUGGESTED_AI_QUESTIONS } from "../../../config/ai-check-questions";
import { CredentialSelectField } from "../../fields/credential-select-field";
import type { SelectOption } from "../../fields/select-field";
import { SelectField } from "../../fields/select-field";
import type { NodeFormProps } from "../../form-props";

const ON_ERROR_OPTIONS: readonly SelectOption<AiCheckOnError>[] = [
  { label: "Stop here", value: "stop", description: "The event goes nowhere; the failure is logged." },
  { label: "Continue as Yes", value: "yes", description: "Better an extra alert than a missed one." },
  { label: "Continue as No", value: "no" },
];

export function AiCheckForm({ data, onChange }: NodeFormProps<"ai_check">) {
  const handleQuestionChange: ChangeEventHandler<HTMLTextAreaElement> = (event) => {
    onChange({ ...data, question: event.currentTarget.value });
  };

  const handleModelChange: ChangeEventHandler<HTMLInputElement> = (event) => {
    onChange({ ...data, model: event.currentTarget.value });
  };

  const handleOnErrorChange = (on_error: AiCheckOnError) => {
    onChange({ ...data, on_error });
  };

  const modelSummary = data.model.trim() === "" ? "No model yet" : data.model.trim();

  return (
    <>
      <Field>
        <FieldLabel htmlFor="ai-check-question">Question</FieldLabel>

        <Textarea
          id="ai-check-question"
          maxLength={TEXT_LIMITS.aiQuestion}
          onChange={handleQuestionChange}
          placeholder="Is every person wearing a hard hat?"
          rows={4}
          value={data.question}
        />

        <div className="flex flex-wrap gap-1.5">
          {SUGGESTED_AI_QUESTIONS.map((suggestion) => {
            return (
              <Button
                className="rounded-full"
                key={suggestion.label}
                onClick={() => {
                  onChange({ ...data, question: suggestion.question });
                }}
                size="xs"
                type="button"
                variant="outline"
              >
                {suggestion.label}
              </Button>
            );
          })}
        </div>

        <FieldDescription className="text-xs">
          Ask a yes/no question about the event frame. The model's one-line description goes to alerts as{" "}
          {"{ai_description}"}.
        </FieldDescription>
      </Field>

      <section aria-labelledby="ai-check-model-heading" className="rounded-lg border">
        <div className="flex items-center justify-between gap-2 px-3 py-2">
          <h3 className="text-sm font-medium" id="ai-check-model-heading">
            Model
          </h3>

          <span className="text-muted-foreground truncate text-xs">{modelSummary}</span>
        </div>

        <div className="flex flex-col gap-4 border-t p-3">
          <CredentialSelectField
            id="ai-check-credential"
            onChange={(credentialId) => {
              onChange({ ...data, credential_id: credentialId });
            }}
            type="openai_compatible"
            value={data.credential_id}
          />

          <Field>
            <HintedFieldLabel
              hint="From the API container, a model on the host is at http://host.docker.internal:11434/v1."
              htmlFor="ai-check-model"
            >
              Model
            </HintedFieldLabel>

            <Input
              className="font-mono"
              id="ai-check-model"
              maxLength={TEXT_LIMITS.aiModel}
              onChange={handleModelChange}
              placeholder="llava"
              value={data.model}
            />

            <FieldDescription className="text-xs">Any vision model the connection serves.</FieldDescription>
          </Field>

          <SelectField
            description="Timeout, network error, or an answer that is neither yes nor no."
            id="ai-check-on-error"
            label="If the model doesn't answer"
            onValueChange={handleOnErrorChange}
            options={ON_ERROR_OPTIONS}
            value={data.on_error}
          />
        </div>
      </section>
    </>
  );
}
