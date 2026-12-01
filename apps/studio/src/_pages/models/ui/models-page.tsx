"use client";

import type { PropsWithChildren } from "react";
import { SidebarTrigger } from "@/shared/ui/sidebar";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/shared/ui/table";
import { useInferenceModels, useModelLibrary } from "@/entities/inference-model";
import { useSessionUser } from "@/entities/session";
import { EnterpriseModelsHeader } from "./enterprise-models-header";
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

function ModelsTable({ children }: PropsWithChildren) {
  return (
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

        <TableBody>{children}</TableBody>
      </Table>
    </div>
  );
}

function ModelTables() {
  const library = useModelLibrary();
  const installed = useInferenceModels();

  const session = useSessionUser();

  if (!(library.data && installed.data)) {
    return (
      <ModelsTable>
        <MessageRow>{library.isError || installed.isError ? "Couldn't load models." : "Loading…"}</MessageRow>
      </ModelsTable>
    );
  }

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

  const freeRows = rows.filter((row) => {
    return !row.library?.requires_license;
  });
  const enterpriseRows = rows.filter((row) => {
    return row.library?.requires_license;
  });

  const canManage = session.data?.role === "owner";
  const isLicensed = enterpriseRows.every((row) => {
    return !row.library?.locked;
  });

  return (
    <div className="flex flex-col gap-6">
      <ModelsTable>
        {freeRows.map((row) => {
          return <ModelRow canManage={canManage} key={row.id} row={row} />;
        })}
      </ModelsTable>

      {enterpriseRows.length > 0 ? (
        <section className="flex flex-col gap-3">
          <EnterpriseModelsHeader isLicensed={isLicensed} />

          <ModelsTable>
            {enterpriseRows.map((row) => {
              return <ModelRow canManage={canManage} key={row.id} row={row} />;
            })}
          </ModelsTable>
        </section>
      ) : null}
    </div>
  );
}

export function ModelsPage() {
  return (
    <div className="flex flex-col">
      <header className="flex h-12 shrink-0 items-center gap-2 border-b pr-3 pl-2">
        <SidebarTrigger />

        <h1 className="text-sm font-medium">Models</h1>
      </header>

      <div className="p-4">
        <ModelTables />
      </div>
    </div>
  );
}
