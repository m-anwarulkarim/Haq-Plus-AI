"use client"

import { useActionState, useState, useTransition } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import {
  probeOllamaAction,
  updateLlmSettingsAction,
} from "@/features/admin/system/actions/llm-actions"
import type { OllamaModelsResponse, SystemInfo } from "@/features/admin/system/types"

const API_PRESETS = [
  "google_genai:gemini-2.5-flash",
  "google_genai:gemini-2.5-pro",
  "anthropic:claude-sonnet-4-5",
]

const OLLAMA_PRESETS = ["qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b"]

export function LlmSettingsCard({ system }: { system: SystemInfo }) {
  const isInitiallyOllama = system.llm_model.startsWith("ollama:")
  const [mode, setMode] = useState<"api" | "ollama">(isInitiallyOllama ? "ollama" : "api")
  const [apiModel, setApiModel] = useState(
    isInitiallyOllama ? "google_genai:gemini-2.5-flash" : system.llm_model,
  )
  const [ollamaModel, setOllamaModel] = useState(
    isInitiallyOllama ? system.llm_model.slice("ollama:".length) : "qwen2.5:3b",
  )
  const [ollamaUrl, setOllamaUrl] = useState(
    system.ollama_base_url || "http://host.docker.internal:11434",
  )
  const [fallbacks, setFallbacks] = useState(system.llm_fallback_models.join(", "))
  const [probe, setProbe] = useState<OllamaModelsResponse | null>(null)
  const [probing, startProbe] = useTransition()
  const [state, formAction, pending] = useActionState(updateLlmSettingsAction, IDLE_RESULT)

  const activeModel = mode === "ollama" ? `ollama:${ollamaModel.trim()}` : apiModel.trim()
  const apiKeys = system.api_keys_configured ?? {}

  function handleProbe() {
    startProbe(async () => {
      const res = await probeOllamaAction(ollamaUrl)
      setProbe(res)
    })
  }

  return (
    <Card className="lg:col-span-2">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>AI Provider Switcher (API / Ollama)</CardTitle>
            <CardDescription>
              Switch between Cloud API (Gemini / Claude) and your self-hosted Ollama server without restarting.
            </CardDescription>
          </div>
          <ToneBadge tone={system.llm_source === "database" ? "green" : "neutral"}>
            {system.llm_source === "database" ? "Admin override active" : "Using .env default"}
          </ToneBadge>
        </div>
      </CardHeader>
      <CardContent>
        <form action={formAction} className="flex flex-col gap-4">
          <input type="hidden" name="llm_model" value={activeModel} />

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant={mode === "api" ? "default" : "outline"}
              onClick={() => setMode("api")}
            >
              Cloud API (Gemini / Claude)
            </Button>
            <Button
              type="button"
              variant={mode === "ollama" ? "default" : "outline"}
              onClick={() => setMode("ollama")}
            >
              Ollama (Self-Hosted / VPS)
            </Button>
          </div>

          {mode === "api" ? (
            <div className="grid gap-3 rounded-lg border p-3 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5 sm:col-span-2">
                <Label htmlFor="api-model">API Model (provider:model)</Label>
                <Input
                  id="api-model"
                  value={apiModel}
                  onChange={(e) => setApiModel(e.target.value)}
                  placeholder="google_genai:gemini-2.5-flash"
                />
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {API_PRESETS.map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setApiModel(preset)}
                      className="rounded-md border px-2 py-0.5 font-mono text-xs hover:bg-muted"
                    >
                      {preset}
                    </button>
                  ))}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs sm:col-span-2">
                <span className="text-muted-foreground">API Keys in env:</span>
                <ToneBadge tone={apiKeys.google_genai ? "green" : "amber"}>
                  GOOGLE_API_KEY: {apiKeys.google_genai ? "Set" : "Missing"}
                </ToneBadge>
                <ToneBadge tone={apiKeys.anthropic ? "green" : "amber"}>
                  ANTHROPIC_API_KEY: {apiKeys.anthropic ? "Set" : "Missing"}
                </ToneBadge>
              </div>
              <input type="hidden" name="ollama_base_url" value={ollamaUrl} />
            </div>
          ) : (
            <div className="grid gap-3 rounded-lg border p-3 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="ollama-url">Ollama Base URL</Label>
                <div className="flex gap-2">
                  <Input
                    id="ollama-url"
                    name="ollama_base_url"
                    value={ollamaUrl}
                    onChange={(e) => setOllamaUrl(e.target.value)}
                    placeholder="http://127.0.0.1:11434"
                  />
                  <Button type="button" variant="outline" onClick={handleProbe} disabled={probing}>
                    {probing ? "Checking..." : "Check"}
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">
                  Use <code className="font-mono">http://127.0.0.1:11434</code> or{" "}
                  <code className="font-mono">http://ollama:11434</code> on VPS, or{" "}
                  <code className="font-mono">http://host.docker.internal:11434</code> from Docker Desktop.
                </p>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="ollama-model">Ollama Model Name</Label>
                <Input
                  id="ollama-model"
                  value={ollamaModel}
                  onChange={(e) => setOllamaModel(e.target.value)}
                  placeholder="qwen2.5:3b"
                />
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {(probe?.models.length ? probe.models : OLLAMA_PRESETS).map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setOllamaModel(m)}
                      className="rounded-md border px-2 py-0.5 font-mono text-xs hover:bg-muted"
                    >
                      {m}
                    </button>
                  ))}
                </div>
              </div>
              {probe && (
                <div className="flex items-center gap-2 text-xs sm:col-span-2">
                  <ToneBadge tone={probe.reachable ? "green" : "red"}>
                    {probe.reachable
                      ? `Connected (${probe.models.length} models found)`
                      : "Unreachable at this URL"}
                  </ToneBadge>
                </div>
              )}
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="fallback-models">Fallback Models (optional, comma-separated)</Label>
            <Input
              id="fallback-models"
              name="llm_fallback_models"
              value={fallbacks}
              onChange={(e) => setFallbacks(e.target.value)}
              placeholder="e.g. ollama:qwen2.5:3b, google_genai:gemini-2.5-flash"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-muted-foreground">
              Will save: <code className="font-mono text-foreground">{activeModel}</code>
            </div>
            <Button type="submit" disabled={pending}>
              {pending ? "Saving..." : "Save & Apply"}
            </Button>
          </div>

          {state.status !== "idle" && state.message && (
            <p
              className={`text-sm ${
                state.status === "success" ? "text-emerald-600" : "text-destructive"
              }`}
            >
              {state.message}
            </p>
          )}
        </form>
      </CardContent>
    </Card>
  )
}
