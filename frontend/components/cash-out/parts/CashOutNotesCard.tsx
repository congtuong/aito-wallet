import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Send, X, Link as LinkIcon } from "lucide-react";
import { toIntlLocale } from "@/lib/i18n";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";
import type { NoteResponse } from "@/components/cash-out/types/note";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutNotesCardProps {
  notes: NoteResponse[];
  currentTenantMember: MemberResponse | null;
  newNoteContent: string;
  newNoteAttachmentUrl: string;
  isSubmittingNote: boolean;
  getMemberName: (memberId: string) => string;
  onNewNoteContentChange: (value: string) => void;
  onNewNoteAttachmentUrlChange: (value: string) => void;
  onAddNote: (e: React.FormEvent) => void;
  onDeleteNote: (noteId: string) => void;
  t: Translate;
}

/** Notes card — the discussion thread plus the new-note composer. */
export function CashOutNotesCard({
  notes,
  currentTenantMember,
  newNoteContent,
  newNoteAttachmentUrl,
  isSubmittingNote,
  getMemberName,
  onNewNoteContentChange,
  onNewNoteAttachmentUrlChange,
  onAddNote,
  onDeleteNote,
  t,
}: CashOutNotesCardProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    <Card className="animate-content-right border border-border flex flex-col max-h-[600px]">
      <CardHeader className="pb-3">
        <CardTitle className="text-base font-medium flex items-center justify-between">
          {t("cashOut.detail.notes")}
          <Badge variant="secondary" className="text-[10px] rounded-md">
            {notes.length}
          </Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 flex-1 overflow-hidden flex flex-col">
        <form onSubmit={onAddNote} className="space-y-2">
          <Input
            aria-label={t("cashOut.detail.notePlaceholder")}
            placeholder={t("cashOut.detail.notePlaceholder")}
            value={newNoteContent}
            onChange={(e) => onNewNoteContentChange(e.target.value)}
            disabled={isSubmittingNote || !currentTenantMember}
            className="rounded-lg h-9"
          />
          <div className="flex gap-2">
            <Input
              aria-label={t("cashOut.detail.attachmentPlaceholder")}
              placeholder={t("cashOut.detail.attachmentPlaceholder")}
              value={newNoteAttachmentUrl}
              onChange={(e) => onNewNoteAttachmentUrlChange(e.target.value)}
              disabled={isSubmittingNote || !currentTenantMember}
              className="rounded-lg h-9 text-xs"
            />
            <Button
              type="submit"
              size="icon"
              disabled={
                isSubmittingNote ||
                !newNoteContent.trim() ||
                !currentTenantMember
              }
              className="shrink-0 h-9 w-9 rounded-lg"
              aria-label="Send note"
              title="Send note"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </form>

        <div className="space-y-3 overflow-y-auto pr-1 custom-scrollbar flex-1">
          {notes.length === 0 ? (
            <p className="text-center py-6 text-xs text-muted-foreground italic">
              {t("cashOut.detail.noDiscussion")}
            </p>
          ) : (
            notes.map((note) => {
              const canManageNote =
                !!currentTenantMember &&
                (note.author_member_id === currentTenantMember.id ||
                  currentTenantMember.role === "owner" ||
                  currentTenantMember.role === "admin");
              return (
                <div
                  key={note.id}
                  className="group relative flex flex-col gap-1 rounded-md bg-muted/30 p-3 hover:bg-muted/50 transition-colors border border-transparent hover:border-border"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-primary">
                      {getMemberName(note.author_member_id)}
                    </span>
                    <span className="text-[10px] text-muted-foreground">
                      {new Date(note.created_at).toLocaleDateString(intlLocale)}
                    </span>
                  </div>
                  <p className="text-sm leading-relaxed text-foreground">
                    {note.content}
                  </p>
                  {note.attachment_url && (
                    <a
                      href={note.attachment_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 flex items-center gap-1.5 text-xs text-primary hover:underline"
                    >
                      <LinkIcon className="h-3 w-3" />
                      {t("cashOut.detail.attachment") || "Attachment"}
                    </a>
                  )}
                  {canManageNote && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="absolute -top-1 -right-1 h-6 w-6 rounded-md opacity-0 transition-opacity hover:text-destructive focus-visible:opacity-100 group-hover:opacity-100"
                      onClick={() => onDeleteNote(note.id)}
                      aria-label="Delete note"
                      title="Delete note"
                    >
                      <X className="h-3 w-3" aria-hidden="true" />
                    </Button>
                  )}
                </div>
              );
            })
          )}
        </div>
      </CardContent>
    </Card>
  );
}
