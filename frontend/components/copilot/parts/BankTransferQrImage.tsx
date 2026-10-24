interface BankTransferQrImageProps {
  dataUrl: string
}

export function BankTransferQrImage({ dataUrl }: BankTransferQrImageProps) {
  return (
    <div className="overflow-hidden rounded-2xl border bg-white p-4">
      <img src={dataUrl} alt="Bank transfer QR" className="mx-auto h-56 w-56" />
    </div>
  )
}
