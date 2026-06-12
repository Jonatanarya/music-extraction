import { NextRequest, NextResponse } from "next/server"
import { v4 as uuid } from "uuid"
import { presignUpload, publicUrl } from "@/lib/r2"

export const runtime = "nodejs"

const ALLOWED = new Set(["audio/mpeg", "audio/wav", "audio/x-wav", "audio/wave"])

export async function POST(req: NextRequest) {
  try {
    const { filename, contentType } = await req.json()
    if (!filename || !contentType) {
      return NextResponse.json({ error: "filename and contentType required" }, { status: 400 })
    }
    if (!ALLOWED.has(contentType)) {
      return NextResponse.json({ error: `Unsupported contentType: ${contentType}` }, { status: 400 })
    }

    const ext = filename.toLowerCase().endsWith(".wav") ? "wav" : "mp3"
    const id = uuid()
    const key = `uploads/${id}.${ext}`

    const uploadUrl = await presignUpload(key, contentType)

    return NextResponse.json({
      key,
      uploadUrl,
      publicUrl: publicUrl(key),
    })
  } catch (e: any) {
    return NextResponse.json({ error: e?.message ?? "failed" }, { status: 500 })
  }
}
