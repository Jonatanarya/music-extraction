import { NextRequest, NextResponse } from "next/server"
import { v4 as uuid } from "uuid"
import { saveJob, type Job } from "@/lib/kv"

export const runtime = "nodejs"

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { audioKey, audioUrl, options } = body
    if (!audioKey || !audioUrl) {
      return NextResponse.json({ error: "audioKey and audioUrl required" }, { status: 400 })
    }

    const jobId = uuid()
    const now = Date.now()
    const job: Job = {
      jobId,
      status: "queued",
      audioKey,
      audioUrl,
      createdAt: now,
      updatedAt: now,
      options: {
        separateStems: Boolean(options?.separateStems ?? false),
        extractChords: Boolean(options?.extractChords ?? true),
        extractKey: Boolean(options?.extractKey ?? true),
      },
    }
    await saveJob(job)

    const appUrl = process.env.NEXT_PUBLIC_APP_URL || ""
    const secret = process.env.WORKER_SHARED_SECRET || ""
    const callbackUrl = `${appUrl}/api/jobs/callback`

    // Fire the worker. We don't await processing; the worker calls us back.
    const workerRes = await fetch(`${process.env.WORKER_URL}/analyze`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "x-worker-secret": secret,
      },
      body: JSON.stringify({
        jobId,
        audioUrl,
        callbackUrl,
        options: job.options,
      }),
    })

    if (!workerRes.ok) {
      const text = await workerRes.text()
      await saveJob({ ...job, status: "error", error: `worker rejected: ${text}` })
      return NextResponse.json({ error: "worker rejected job", detail: text }, { status: 502 })
    }

    return NextResponse.json({ jobId, status: "queued" })
  } catch (e: any) {
    return NextResponse.json({ error: e?.message ?? "failed" }, { status: 500 })
  }
}
