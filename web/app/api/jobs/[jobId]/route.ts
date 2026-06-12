import { NextRequest, NextResponse } from "next/server"
import { getJob } from "@/lib/kv"

export const runtime = "nodejs"

export async function GET(
  _req: NextRequest,
  { params }: { params: { jobId: string } },
) {
  const job = await getJob(params.jobId)
  if (!job) return NextResponse.json({ error: "not found" }, { status: 404 })
  return NextResponse.json(job)
}
