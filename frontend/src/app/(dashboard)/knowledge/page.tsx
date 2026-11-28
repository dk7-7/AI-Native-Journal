"use client";

import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { knowledgeApi } from "@/lib/api-client";
import type { KnowledgeSource } from "@/types";
import { DocumentUploader } from "@/components/knowledge/DocumentUploader";
import { DocumentList } from "@/components/knowledge/DocumentList";
import { KnowledgeChat } from "@/components/knowledge/KnowledgeChat";
import { SourcePanel } from "@/components/knowledge/SourcePanel";

export default function KnowledgeAssistantPage() {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [activeSource, setActiveSource] = useState<KnowledgeSource | null>(null);

  useEffect(() => {
    document.documentElement.classList.add("scroll-hidden");
    document.body.classList.add("scroll-hidden");
    return () => {
      document.documentElement.classList.remove("scroll-hidden");
      document.body.classList.remove("scroll-hidden");
    };
  }, []);

  const { data, refetch } = useQuery({
    queryKey: ["knowledge-documents"],
    queryFn: () => knowledgeApi.listDocuments(),
    refetchInterval: (query) => {
      const items = query.state.data?.items || [];
      const hasInProgress = items.some(
        (d) =>
          d.index_status === "pending" ||
          d.index_status === "indexing" ||
          d.index_status === "indexing_embeddings"
      );
      return hasInProgress ? 2000 : false;
    },
  });

  const documents = data?.items || [];
  const selectedDocuments = documents.filter((d) => selectedIds.includes(d.id));

  function handleToggleSelect(id: string) {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="border-b border-neutral-200 pb-4">
        <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
          AI Knowledge Assistant
        </h1>
        <p className="mt-1 text-sm text-neutral-500">
          Upload PDF, TXT, or Markdown documents and ask grounded questions with
          page-level citations.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-5">
          <DocumentUploader onUploaded={() => refetch()} />
          <DocumentList
            documents={documents}
            selectedIds={selectedIds}
            onToggleSelect={handleToggleSelect}
            onRefresh={() => refetch()}
          />
        </div>

        <div className="lg:col-span-7">
          <KnowledgeChat
            selectedDocuments={selectedDocuments}
            onSelectSource={(src) => setActiveSource(src)}
          />
        </div>
      </div>

      <SourcePanel
        source={activeSource}
        onClose={() => setActiveSource(null)}
      />
    </div>
  );
}
