"use server"

import { revalidatePath } from "next/cache"

import type { ActionResult } from "@/features/admin/shared/action-result"
import type { OllamaModelsResponse, SystemInfo } from "@/features/admin/system/types"
import { adminApi } from "@/lib/admin-api"

export async function updateLlmSettingsAction(
  _prev: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const llmModel = String(formData.get("llm_model") ?? "").trim()
  const ollamaBaseUrl = String(formData.get("ollama_base_url") ?? "").trim()
  const fallbackRaw = String(formData.get("llm_fallback_models") ?? "")
  const fallbacks = fallbackRaw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)

  if (!llmModel.includes(":")) {
    return {
      status: "error",
      message: "Model must be in provider:model format (e.g. ollama:qwen2.5:3b).",
      nonce: Date.now(),
    }
  }

  try {
    await adminApi<SystemInfo>("/admin/system/llm", {
      method: "PUT",
      body: JSON.stringify({
        llm_model: llmModel,
        llm_fallback_models: fallbacks,
        ollama_base_url: ollamaBaseUrl || "http://host.docker.internal:11434",
      }),
    })
    revalidatePath("/admin/system")
    return {
      status: "success",
      message: `Active model switched to ${llmModel}.`,
      nonce: Date.now(),
    }
  } catch (err) {
    return {
      status: "error",
      message: err instanceof Error ? err.message : "Failed to update LLM settings.",
      nonce: Date.now(),
    }
  }
}

export async function probeOllamaAction(baseUrl: string): Promise<OllamaModelsResponse> {
  try {
    const query = baseUrl.trim() ? `?base_url=${encodeURIComponent(baseUrl.trim())}` : ""
    return await adminApi<OllamaModelsResponse>(`/admin/system/ollama-models${query}`)
  } catch {
    return { reachable: false, base_url: baseUrl, models: [] }
  }
}
