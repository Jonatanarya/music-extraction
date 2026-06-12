"use client"

import { useCallback, useRef, useState } from "react"

type JobView = {
  jobId: string
  status: "queued" | "processing" | "done" | "error"
  promptText?: string
  resultJsonUrl?: string
  error?: string
}

export default function Home() {
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [log, setLog] = useState<string>("")
  const [job, setJob] = useState<JobView | null>(null)
  const [resultJson, setResultJson] = useState<any>(null)
  const [separateStems, setSeparateStems] = useState(false)
  const pollRef = useRef<any>(null)

  const append = (s: string) => setLog((p) => p + s + "\n")

  const poll = useCallback((jobId: string) => {
    clearInterval(pollRef.current)
    pollRef.current = setInterval(async () => {
      const r = await fetch("/api/jobs/" + jobId)
      if (!r.ok) return
      const j: JobView = await r.json()
      setJob(j)
      if (j.status === "done" || j.status === "error") {
        clearInterval(pollRef.current)
        setBusy(false)
        if (j.status === "done" && j.resultJsonUrl) {
          try {
            const jr = await fetch(j.resultJsonUrl)
            setResultJson(await jr.json())
          } catch (e) {}
        }
      }
    }, 2500)
  }, [])

  const onAnalyze = useCallback(async () => {
    if (!file) return
    setBusy(true)
    setLog("")
    setJob(null)
    setResultJson(null)
    try {
      const contentType = file.name.toLowerCase().endsWith(".wav")
        ? "audio/wav"
        : "audio/mpeg"

      append("Requesting upload URL...")
      const up = await fetch("/api/upload-url", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ filename: file.name, contentType }),
      }).then((r) => r.json())
      if (up.error) throw new Error(up.error)

      append("Uploading file to R2...")
      const putRes = await fetch(up.uploadUrl, {
        method: "PUT",
        headers: { "content-type": contentType },
        body: file,
      })
      if (!putRes.ok) throw new Error("upload failed")

      append("Creating analysis job...")
      const created = await fetch("/api/jobs", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          audioKey: up.key,
          audioUrl: up.publicUrl,
          options: { separateStems, extractChords: true, extractKey: true },
        }),
      }).then((r) => r.json())
      if (created.error) throw new Error(created.error)

      append("Job created: " + created.jobId)
      setJob({ jobId: created.jobId, status: "queued" })
      poll(created.jobId)
    } catch (e: any) {
      append("ERROR: " + (e?.message ?? e))
      setBusy(false)
    }
  }, [file, separateStems, poll])

  return (
    <main className="wrap">
      <h1 className="title">Music to Suno Prompt</h1>
      <p className="subtitle">
        Upload an MP3/WAV. The analyzer extracts BPM, key, chords, drum feel,
        energy, and mix descriptors, then writes an English Suno prompt.
      </p>

      <div className="card">
        <input
          type="file"
          accept=".mp3,.wav,audio/mpeg,audio/wav"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          disabled={busy}
        />
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={separateStems}
            onChange={(e) => setSeparateStems(e.target.checked)}
            disabled={busy}
          />{" "}
          Separate stems (demucs) — slower &amp; heavier, better drum/bass accuracy
        </label>
        <div className="row">
          <button onClick={onAnalyze} disabled={!file || busy} className="btn">
            {busy ? "Analyzing..." : "Analyze"}
          </button>
        </div>
      </div>

      {job && (
        <div className="card status-card">
          <h3>Status: {job.status}</h3>
          {job.error && <pre className="block error">{job.error}</pre>}
          {job.promptText && (
            <>
              <h3>Suno Prompt</h3>
              <pre className="block">{job.promptText}</pre>
            </>
          )}
          {resultJson && (
            <>
              <h3>Full feature JSON</h3>
              <pre className="block json">
                {JSON.stringify(resultJson, null, 2)}
              </pre>
            </>
          )}
        </div>
      )}

      {log && <pre className="block log">{log}</pre>}
    </main>
  )
}
