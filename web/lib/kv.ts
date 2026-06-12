import { kv } from "@vercel/kv"

export type JobStatus = "queued" | "processing" | "done" | "error"

export type Job = {
  jobId: string
  status: JobStatus
  audioKey: string
  audioUrl: string
  createdAt: number
  updatedAt: number
  options: {
    separateStems: boolean
    extractChords: boolean
    extractKey: boolean
  }
  promptText?: string
  resultJsonUrl?: string
  error?: string
}

const keyFor = (jobId: string) => `job:${jobId}`

export async function saveJob(job: Job) {
  job.updatedAt = Date.now()
  // Keep jobs for 7 days.
  await kv.set(keyFor(job.jobId), job, { ex: 60 * 60 * 24 * 7 })
}

export async function getJob(jobId: string): Promise<Job | null> {
  return (await kv.get<Job>(keyFor(jobId))) ?? null
}

export async function patchJob(jobId: string, patch: Partial<Job>) {
  const current = await getJob(jobId)
  if (!current) return null
  const next = { ...current, ...patch, updatedAt: Date.now() }
  await saveJob(next)
  return next
}
