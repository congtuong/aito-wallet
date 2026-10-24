// Barrel for the design-system primitives package.
// Re-exports every public name the ui primitives package exposes.

export { Badge, badgeVariants } from '@/components/members/ui/badge'
export type { BadgeProps } from '@/components/members/ui/badge'
export { Button, buttonVariants } from '@/components/members/ui/button'
export { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle, cardVariants } from '@/components/cash-out/ui/card'
export type { CardProps } from '@/components/cash-out/ui/card'
export { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/finance/ui/dialog'
export {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from '@/components/parts/ui/dropdown-menu'
export { EmptyState } from '@/components/members/ui/empty-state'
export { Input } from '@/components/settings/ui/input'
export type { InputProps } from '@/components/settings/ui/input'
export { Label } from '@/components/settings/ui/label'
export { MemberActionDialog } from '@/components/members/ui/member-action-dialog'
export { MemberInitialAvatar } from './member-initial-avatar'
export type { MemberInitialAvatarProps, MemberInitialAvatarSize } from './member-initial-avatar'
export { OtpInput } from './otp-input'
export type { OtpInputProps } from './otp-input'
export { PaginationControls } from '@/components/finance/ui/pagination-controls'
export { PinInput } from '@/components/settings/ui/pin-input'
export type { PinInputProps } from '@/components/settings/ui/pin-input'
export { QrModal } from '@/components/transactions/ui/qr-modal'
export type { QrModalProps } from '@/components/transactions/ui/qr-modal'
export { ScrollArea, ScrollBar } from './scroll-area'
export {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectScrollDownButton,
  SelectScrollUpButton,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from '@/components/transactions/ui/select'
export { Separator } from '@/components/settings/ui/separator'
export {
  Sheet,
  SheetClose,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '@/components/cash-out/ui/sheet'
export { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from '@/components/members/ui/side-panel'
export {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/members/ui/table'
export { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/members/ui/tabs'
export { Textarea } from '@/components/events/ui/textarea'
export type { TextareaProps } from '@/components/events/ui/textarea'
