import type { Metadata } from 'next'
import { PT_Serif } from 'next/font/google'
import { Toaster } from 'sonner'
import { AuthProvider } from '@/lib/auth'
import { CopilotKit } from '@copilotkit/react-core'
import { getCopilotRuntimeUrl, getAgentName } from '@/lib/copilot'
import './globals.css'

const ptSerif = PT_Serif({
  variable: '--font-serif',
  subsets: ['latin'],
  weight: ['400', '700'],
})

export const metadata: Metadata = {
  title: 'CourtPay - Badminton Fee Management',
  description: 'Group expense management for badminton groups',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html
      lang="vi"
      className={`${ptSerif.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-background text-foreground">
        <CopilotKit runtimeUrl={getCopilotRuntimeUrl()} agent={getAgentName()}>
          <AuthProvider>
            {children}
            <Toaster position="top-right" richColors />
          </AuthProvider>
        </CopilotKit>
      </body>
    </html>
  )
}
