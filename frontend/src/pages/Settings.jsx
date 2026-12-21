import { motion } from 'motion/react'
import { useCallback, useEffect, useState } from 'react'
import { PageBody, PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/api'
import { useHealth } from '@/lib/health-context'
import { capitalize } from '@/lib/labels'
import { EASE } from '@/lib/motion'
import { cn } from '@/lib/utils'

const OTHER = 'other'
const PROVIDER_NAME = { openai: 'OpenAI', anthropic: 'Anthropic' }

function gigabytes(bytes) {
  return bytes ? `${(bytes / 1e9).toFixed(1)} GB` : null
}

function describeModel(chat) {
  const provider = chat.split('/')[0]
  const where = provider.startsWith('ollama') ? 'local, Ollama' : `paid API, ${PROVIDER_NAME[provider] ?? provider}`
  return `${chat} (${where})`
}

export function Settings() {
  const { refresh: refreshHealth } = useHealth()
  const [config, setConfig] = useState(null)
  const [models, setModels] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [choice, setChoice] = useState(null)
  const [other, setOther] = useState('')
  const [saving, setSaving] = useState(false)
  const [result, setResult] = useState(null)

  const load = useCallback(
    () =>
      Promise.all([api.config(), api.models()])
        .then(([cfg, available]) => {
          setConfig(cfg)
          setModels(available)
          const local = available.ollama.models.some((m) => m.chat === cfg.model.chat)
          setChoice((prev) => prev ?? (local ? cfg.model.chat : OTHER))
          if (!local) setOther((prev) => prev || cfg.model.chat)
          setLoadError('')
        })
        .catch((err) => setLoadError(err.message)),
    [],
  )

  useEffect(() => {
    load()
  }, [load])

  async function switchTo(chat) {
    setSaving(true)
    setResult(null)
    try {
      const cfg = await api.switchModel(chat)
      setConfig(cfg)
      const local = models.ollama.models.some((m) => m.chat === chat)
      setChoice(local ? chat : OTHER)
      if (!local) setOther(chat)
      setResult({ tone: 'done', text: `New tickets now use ${describeModel(chat)}.` })
      refreshHealth()
    } catch (err) {
      const text =
        err.status === 409
          ? 'A ticket is being processed. Switch the model when it has finished.'
          : `Could not switch the model: ${err.message}`
      setResult({ tone: 'alert', text })
    } finally {
      setSaving(false)
    }
  }

  if (loadError) {
    return (
      <Page>
        <p role="alert" className="rounded-md border border-oxblood/30 bg-oxblood-wash px-4 py-3 text-oxblood">
          {loadError}
        </p>
      </Page>
    )
  }
  if (!config || !models) {
    return (
      <Page>
        <p className="text-ink-soft">Loading settings…</p>
      </Page>
    )
  }

  const current = config.model.chat
  const fallback = config.model.default_chat
  const target = choice === OTHER ? other.trim() : choice
  const unchanged = !target || target === current

  return (
    <Page>
      <motion.section
        aria-labelledby="model-heading"
        className="tile p-5 md:p-7"
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: EASE }}
      >
        <h2 id="model-heading" className="text-xl font-semibold">
          Chat model
        </h2>
        <dl className="mt-3 grid gap-x-6 gap-y-1 sm:grid-cols-[12rem_minmax(0,1fr)]">
          <dt className="text-ink-soft">In use now</dt>
          <dd className="font-semibold">{describeModel(current)}</dd>
          <dt className="text-ink-soft">Default in config.yaml</dt>
          <dd>{describeModel(fallback)}</dd>
        </dl>

        <form
          className="mt-8 grid gap-6"
          onSubmit={(e) => {
            e.preventDefault()
            if (!unchanged) switchTo(target)
          }}
        >
          <fieldset>
            <legend className="font-semibold">Local models on this computer</legend>
            {!models.ollama.reachable ? (
              <p className="mt-2 text-sm text-oxblood">
                Ollama is not reachable, so local models cannot be listed. Start it with: ollama serve
              </p>
            ) : models.ollama.models.length === 0 ? (
              <p className="mt-2 text-sm text-ink-soft">No chat models are pulled yet. Pull one with: ollama pull qwen2.5:3b</p>
            ) : (
              <ul className="mt-3 divide-y rounded-md border bg-sheet">
                {models.ollama.models.map((m) => (
                  <li key={m.chat}>
                    <label className="flex cursor-pointer items-start gap-3 px-4 py-3">
                      <input
                        type="radio"
                        name="model"
                        value={m.chat}
                        checked={choice === m.chat}
                        onChange={() => setChoice(m.chat)}
                        className="mt-1 size-4 accent-fern"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="flex flex-wrap items-baseline justify-between gap-x-4">
                          <span className="font-semibold">{m.name}</span>
                          {m.chat === current && <span className="text-sm text-fern-deep">In use</span>}
                        </span>
                        <span className="block text-sm text-ink-soft">
                          {[m.parameter_size && `${m.parameter_size} parameters`, m.quantization, gigabytes(m.size_bytes)]
                            .filter(Boolean)
                            .join(', ')}
                        </span>
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-2 text-sm text-ink-soft">
              Embedding models are not listed. To add another chat model, run <code className="font-mono text-[0.8125rem]">ollama pull &lt;model&gt;</code> and reload this page.
            </p>
          </fieldset>

          <fieldset>
            <legend className="font-semibold">Paid API</legend>
            <div className="mt-3 rounded-md border bg-sheet px-4 py-3">
              <label className="flex cursor-pointer items-start gap-3">
                <input
                  type="radio"
                  name="model"
                  value={OTHER}
                  checked={choice === OTHER}
                  onChange={() => setChoice(OTHER)}
                  className="mt-1 size-4 accent-fern"
                />
                <span className="font-semibold">Another provider’s model</span>
              </label>
              <div className="mt-3 pl-7">
                <label htmlFor="other-model" className="text-sm text-ink-soft">
                  Model name as LiteLLM expects it, for example openai/&lt;model&gt; or anthropic/&lt;model&gt;
                </label>
                <Input
                  id="other-model"
                  value={other}
                  onChange={(e) => {
                    setOther(e.target.value)
                    setChoice(OTHER)
                  }}
                  spellCheck={false}
                  autoComplete="off"
                  className="mt-1.5 bg-sheet"
                />
                <ul className="mt-3 grid gap-1 text-sm">
                  {models.providers.map((p) => (
                    <li key={p.provider}>
                      {p.key_set ? (
                        <span className="text-fern-deep">{PROVIDER_NAME[p.provider] ?? p.provider} key found in .env.</span>
                      ) : (
                        <span className="text-ink-soft">
                          {PROVIDER_NAME[p.provider] ?? p.provider} key not found. Add {p.env_var} to .env and restart the API.
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-sm text-ink-soft">
                  Keys stay in .env on the server; this page never asks for them or shows them. Paid APIs charge per token
                  and receive the ticket text, so set a spending limit with the provider. The model name is only checked
                  when a ticket runs, so a wrong name makes that run fail.
                </p>
              </div>
            </div>
          </fieldset>

          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={saving || unchanged}>
              {saving ? 'Switching…' : 'Use this model'}
            </Button>
            {current !== fallback && (
              <Button type="button" variant="outline" disabled={saving} onClick={() => switchTo(fallback)}>
                Go back to the default
              </Button>
            )}
          </div>
          <p
            role="status"
            className={cn('text-sm empty:hidden', result?.tone === 'alert' ? 'text-oxblood' : 'text-fern-deep')}
          >
            {result?.text}
          </p>
        </form>

        <h3 className="mt-10 font-semibold">How a switch applies</h3>
        <ul className="mt-2 grid max-w-[68ch] list-disc gap-1.5 pl-5 text-ink-soft">
          <li>New tickets use the chosen model. Tickets already processed keep the model they ran with.</li>
          <li>The switch lasts until the API restarts. To change the model for good, edit model.chat in config.yaml.</li>
          <li>You cannot switch while a ticket is being processed.</li>
          <li>
            Evaluation runs ignore this page. Pass --model to run_eval, so every saved result names the model it used.
          </li>
        </ul>
      </motion.section>

      <motion.section
        aria-labelledby="pipeline-heading"
        className="tile p-5 md:p-7"
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: EASE, delay: 0.12 }}
      >
        <h2 id="pipeline-heading" className="text-xl font-semibold">
          Pipeline settings
        </h2>
        <p className="mt-1 max-w-[68ch] text-ink-soft">
          Fixed for evaluation, so results from different runs stay comparable. To change one, edit config.yaml, restart
          the API and run the evaluation again.
        </p>
        <dl className="mt-4 grid gap-x-6 gap-y-2 rounded-md border bg-sheet px-4 py-3 sm:grid-cols-[19rem_minmax(0,1fr)]">
          <dt className="text-ink-soft">Embedding model</dt>
          <dd>{config.model.embedding}</dd>
          <dt className="text-ink-soft">Temperature</dt>
          <dd className="tabular-nums">{config.model.temperature}</dd>
          <dt className="text-ink-soft">Passages retrieved per ticket</dt>
          <dd className="tabular-nums">{config.pipeline.retrieval_top_k}</dd>
          <dt className="text-ink-soft">Escalate when the best search score is below</dt>
          <dd className="tabular-nums">{config.pipeline.min_retrieval_score}</dd>
          <dt className="text-ink-soft">Reviewer</dt>
          <dd>{config.pipeline.reviewer_enabled ? 'On' : 'Off'}</dd>
          <dt className="text-ink-soft">Categories</dt>
          <dd>{config.categories.map(capitalize).join(', ')}</dd>
        </dl>
      </motion.section>
    </Page>
  )
}

function Page({ children }) {
  return (
    <PageBody>
      <PageHeader title="Settings" description="Choose the model the copilot uses for new tickets." />
      <div className="mt-6 grid max-w-3xl gap-6">{children}</div>
    </PageBody>
  )
}
