"use client";

import { toast } from "sonner";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/shared/ui/alert-dialog";
import { useRemoveModel } from "@/entities/inference-model";

interface RemoveModelDialogProps {
  modelId: string;
  name: string;
  onOpenChange: (open: boolean) => void;
  open: boolean;
}

export function RemoveModelDialog({ modelId, name, onOpenChange, open }: RemoveModelDialogProps) {
  const remove = useRemoveModel({
    onSuccess: () => {
      toast.success(`Removed ${name}`);

      onOpenChange(false);
    },
    onError: (error) => {
      toast.error(error.message);
    },
  });

  return (
    <AlertDialog onOpenChange={onOpenChange} open={open}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Remove model “{name}”?</AlertDialogTitle>

          <AlertDialogDescription>
            Its files are deleted from the models folder. Workflows that use it must switch to another model first.
          </AlertDialogDescription>
        </AlertDialogHeader>

        <AlertDialogFooter>
          <AlertDialogCancel variant="ghost">Cancel</AlertDialogCancel>

          <AlertDialogAction
            disabled={remove.isPending}
            onClick={() => {
              remove.mutate(modelId);
            }}
            variant="destructive"
          >
            Remove
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
