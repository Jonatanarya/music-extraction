import { S3Client, PutObjectCommand, GetObjectCommand } from "@aws-sdk/client-s3"
import { getSignedUrl } from "@aws-sdk/s3-request-presigner"

const {
  R2_ACCOUNT_ID,
  R2_ACCESS_KEY_ID,
  R2_SECRET_ACCESS_KEY,
  R2_BUCKET,
  R2_ENDPOINT,
  R2_PUBLIC_BASE_URL,
} = process.env

export const r2Bucket = R2_BUCKET as string
export const r2PublicBase = (R2_PUBLIC_BASE_URL || "").replace(/\/$/, "")

export const r2 = new S3Client({
  region: "auto",
  endpoint: R2_ENDPOINT,
  credentials: {
    accessKeyId: R2_ACCESS_KEY_ID as string,
    secretAccessKey: R2_SECRET_ACCESS_KEY as string,
  },
})

/** Presigned URL the browser uses to PUT the audio file directly to R2. */
export async function presignUpload(key: string, contentType: string) {
  const cmd = new PutObjectCommand({
    Bucket: r2Bucket,
    Key: key,
    ContentType: contentType,
  })
  const url = await getSignedUrl(r2, cmd, { expiresIn: 60 * 10 })
  return url
}

/** Presigned GET URL (used if the bucket is private and the worker needs temporary read access). */
export async function presignDownload(key: string) {
  const cmd = new GetObjectCommand({ Bucket: r2Bucket, Key: key })
  return getSignedUrl(r2, cmd, { expiresIn: 60 * 30 })
}

/** Public URL for an object (requires a public R2 bucket or custom domain). */
export function publicUrl(key: string) {
  return `${r2PublicBase}/${key}`
}
