import { NextRequest, NextResponse } from "next/server"
import { patchJob } from "@/lib/kv"

export const runtime = "nodejs"

export async function POST(req: NextRequest) {
  const secret = req.headers.get("x-worker-secret")
  if (secret !== (process.env.WORKER_SHARED_SECRET || "")) {
    return NextResponse.json({ error: "unauthorized" }, { status: 401 })
  }

  try {
    const body = await req.json()
    const { jobId, status, promptText, resultJsonUrl, error } = body
    if (!jobId || !status) {
      return NextResponse.json({ error: "jobId and status required" }, { status: 400 })
    }

    const updated = await patchJob(jobId, {
      status,
      promptText,
      resultJsonUrl,
      error,
    })
    if (!updated) return NextResponse.json({ error: "job not found" }, { status: 404 })

    return NextResponse.json({ ok: true })
  } catch (e: any) {
    return NextResponse.json({ error: e?.message ?? "failed" }, { status: 500 })
  }
}
