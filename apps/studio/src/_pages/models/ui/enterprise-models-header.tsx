import { ExternalLinkIcon, LockIcon } from "lucide-react";
import { Button } from "@/shared/ui/button";

const PRICING_URL = "https://looksee.okoflow.com/pricing";

interface EnterpriseModelsHeaderProps {
  isLicensed: boolean;
}

export function EnterpriseModelsHeader({ isLicensed }: EnterpriseModelsHeaderProps) {
  return (
    <div className="flex items-end justify-between gap-4">
      <div className="flex flex-col gap-0.5">
        <h2 className="flex items-center gap-2 text-sm font-medium">
          {isLicensed ? null : <LockIcon className="size-3.5" />}
          Enterprise models
        </h2>

        <p className="text-muted-foreground text-xs">
          {isLicensed
            ? "Included with your Enterprise license."
            : "Larger detectors trained by the Looksee team. Download them with an Enterprise license."}
        </p>
      </div>

      {isLicensed ? null : (
        <Button
          nativeButton={false}
          render={<a href={PRICING_URL} rel="noopener" target="_blank" />}
          size="sm"
          variant="outline"
        >
          Get Enterprise
          <ExternalLinkIcon data-icon="inline-end" />
        </Button>
      )}
    </div>
  );
}
