/**
 * useCopilotChat — encapsulates copilot chat state and TanStack mutation.
 *
 * Extracted from CopilotPage to keep the page focused on layout / UI
 * while making the chat logic testable and reusable.
 */

import { useState, useRef, useCallback } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  fetchSessionMessages,
  fetchSessions,
  sendChatMessage,
  type ChatResponse,
  type QueryResult,
} from '@/api/copilot'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  sql?: string | null
  result?: QueryResult | null
  follow_up_suggestions?: string[]
}

function stripMetaComment(content: string): { clean: string; sql: string | null } {
  const match = content.match(/\n*\s*<!--\s*meta:([\s\S]*?)\s*-->\s*$/)
  if (!match) return { clean: content, sql: null }
  let sql: string | null = null
  try {
    const parsed = JSON.parse(match[1])
    if (typeof parsed.sql === 'string') sql = parsed.sql
  } catch {
    // ignore malformed meta comment
  }
  return { clean: content.slice(0, match.index).trimEnd(), sql }
}

export function useCopilotChat() {
  const queryClient = useQueryClient()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const sessionsQuery = useQuery({
    queryKey: ['copilot-sessions'],
    queryFn: () => fetchSessions(20),
  })

  const chatMutation = useMutation({
    mutationFn: (question: string) =>
      sendChatMessage({ question, session_id: sessionId }),
    onSuccess: (data: ChatResponse) => {
      setSessionId(data.session_id)
      queryClient.invalidateQueries({ queryKey: ['copilot-sessions'] })
      const assistantMsg: Message = {
        id: data.message_id || crypto.randomUUID(),
        role: 'assistant',
        content: data.answer,
        timestamp: new Date(),
        sql: data.sql,
        result: data.result,
        follow_up_suggestions: data.follow_up_suggestions,
      }
      setMessages((prev) => [...prev, assistantMsg])
    },
    onError: (err: unknown) => {
      const errMsg: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content:
          err instanceof Error && err.message
            ? `Query issue: ${err.message}`
            : 'Something went wrong. Please try again.',
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, errMsg])
    },
  })

  const send = useCallback(
    (question: string = input.trim()) => {
      if (!question || chatMutation.isPending) return
      setInput('')

      const userMsg: Message = {
        id: crypto.randomUUID(),
        role: 'user',
        content: question,
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, userMsg])
      chatMutation.mutate(question)
    },
    [input, chatMutation],
  )

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault()
        send()
      }
    },
    [send],
  )

  const newChat = useCallback(() => {
    setMessages([])
    setSessionId(null)
    setInput('')
    inputRef.current?.focus()
  }, [])

  const loadSession = useCallback(async (id: string) => {
    const items = await fetchSessionMessages(id)
    setSessionId(id)
    setMessages(
      items.map((m, idx) => {
        const { clean, sql } =
          m.role === 'assistant' ? stripMetaComment(m.content) : { clean: m.content, sql: null }
        return {
          id: `${id}-${idx}`,
          role: m.role,
          content: clean,
          timestamp: m.timestamp ? new Date(m.timestamp) : new Date(),
          sql,
        }
      }),
    )
  }, [])

  return {
    messages,
    input,
    setInput,
    sessionId,
    sessions: sessionsQuery.data ?? [],
    inputRef,
    isPending: chatMutation.isPending,
    send,
    handleKeyDown,
    newChat,
    loadSession,
  }
}
