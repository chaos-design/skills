"use client";

import { BookOpen, Bot, Clock, Github } from "lucide-react";
import { useSkills } from "@/components/skills-provider";
import { useI18n } from "@/lib/i18n";
import { repoMeta } from "@/lib/skills";

// Set at build time from BASE_PATH (see next.config.ts): GitHub Pages serves
// the site under /<repo>, so the public file URL has to carry the same prefix.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const FOOTER_LINK_CLASS =
  "inline-flex items-center gap-1.5 transition-colors hover:text-foreground";

export function SiteFooter() {
  const { t } = useI18n();
  // Comes from the live dataset, so it shows when the data was last synced —
  // not when the HTML was built.
  const { data } = useSkills();
  return (
    <footer className="mt-10 border-t border-border py-8">
      <div className="flex flex-col gap-4 font-mono text-xs text-ds-gray-600 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2">
          <span className="font-medium text-foreground">{repoMeta.repo}</span>
          <span aria-hidden="true">·</span>
          <span>{t("footer.apache")}</span>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <a href={repoMeta.repoUrl} target="_blank" rel="noreferrer" className={FOOTER_LINK_CLASS}>
            <Github className="h-3.5 w-3.5" aria-hidden="true" />
            {t("footer.github")}
          </a>
          <a
            href={`${repoMeta.repoUrl}#readme`}
            target="_blank"
            rel="noreferrer"
            className={FOOTER_LINK_CLASS}
          >
            <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
            {t("footer.readme")}
          </a>
          <a
            href={`${basePath}/llms.txt`}
            target="_blank"
            rel="noreferrer"
            className={FOOTER_LINK_CLASS}
            title={t("footer.llmsTitle")}
          >
            <Bot className="h-3.5 w-3.5" aria-hidden="true" />
            {t("footer.llms")}
          </a>
          <span className="inline-flex items-center gap-1.5 text-ds-gray-700">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {t("footer.synced", { date: data.generatedAt })}
          </span>
        </div>
      </div>
    </footer>
  );
}
