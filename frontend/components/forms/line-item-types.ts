/** The field-level errors a line item can carry. */
export interface LineItemFieldErrors {
  description?: boolean
  unitPrice?: boolean
  participants?: boolean
  splitType?: boolean
}
