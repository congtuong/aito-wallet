// Frontend API types — canonical mirror of the backend schemas.

// --- Cash Out Notes ---
export interface NoteCreate {
  content: string
  attachment_url?: string | null
}

export interface NoteResponse {
  id: string
  cash_out_id: string
  author_member_id: string
  content: string
  attachment_url?: string | null
  created_at: string
}
