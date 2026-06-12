import type { ReactNode } from "react"
import "./globals.css"

export const metadata = {
  title: "Music to Suno Prompt",
  description: "Analyze an MP3/WAV and generate a Suno AI prompt.",
}

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
