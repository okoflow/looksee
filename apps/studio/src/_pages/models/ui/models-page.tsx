"use client";

import type { PropsWithChildren } from "react";
import { SidebarTrigger } from "@/shared/ui/sidebar";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/shared/ui/table";
import { useInferenceModels, useModelLibrary } from "@/entities/inference-model";
import { useSessionUser } from "@/entities/session";
import type { ModelRowData } from "./model-row";
import { ModelRow } from "./model-row";

const COLUMN_COUNT = 5;

function MessageRow({ children }: PropsWithChildren) {
  return (
    <TableRow>
      <TableCell className="text-muted-foreground py-8 text-center" colSpan={COLUMN_COUNT}>
        {children}
      </TableCell>
    </TableRow>
  );
}

function ModelRows() {
  const library = useModelLibrary();
  const installed = useInferenceModels();
  const session = useSessionUser();

  if (library.isPending || installed.isPending) {
    return <MessageRow>Loading…</MessageRow>;
  }

  if (library.isError || installed.isError) {
    return <MessageRow>Couldn't load models.</MessageRow>;
  }

  const installedIds = new Set(
    installed.data.map((model) => {
      return model.id;
    })
  );
  const libraryIds = new Set(
    library.data.map((model) => {
      return model.id;
    })
  );

  const rows: ModelRowData[] = [
    ...library.data.map((model) => {
      return {
        id: model.id,
        name: model.name,
        description: model.description,
        classCount: model.class_count,
        library: model,
      };
    }),
    ...installed.data
      .filter((model) => {
        return !libraryIds.has(model.id);
      })
      .map((model) => {
        return {
          id: model.id,
          name: model.name,
          description: "Added to the models folder by hand.",
          classCount: model.classes.length,
          library: null,
        };
      }),
  ];

  const canManage = session.data?.role === "owner";

  return rows.map((row) => {
    const isInstalled = installedIds.has(row.id) || row.library?.state === "installed";

    return <ModelRow canManage={canManage} installed={isInstalled} key={row.id} row={row} />;
  });
}

export function ModelsPage() {
  return (
    <div className="flex flex-col">
      <header className="flex h-12 shrink-0 items-center gap-2 border-b px-3">
        <SidebarTrigger className="-ml-1" />

        <h1 className="text-sm font-medium">Models</h1>
      </header>

      <div className="p-4">
        <div className="rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>

                <TableHead>Classes</TableHead>

                <TableHead>Size</TableHead>

                <TableHead>Status</TableHead>

                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>

            <TableBody>
              <ModelRows />
            </TableBody>
          </Table>
        </div>
      </div>
    </div>
  );
}
