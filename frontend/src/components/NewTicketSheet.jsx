import { X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { Dialog } from 'radix-ui'
import { NewTicketForm } from '@/components/NewTicketForm'
import { useTickets } from '@/lib/tickets-context'

export function NewTicketSheet({ open, onOpenChange }) {
  const { reload } = useTickets()
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <AnimatePresence>
        {open && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div
                className="fixed inset-0 z-40 bg-ink/30 backdrop-blur-[2px]"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount>
              <motion.div
                initial={{ x: '100%' }}
                animate={{ x: 0 }}
                exit={{ x: '100%' }}
                transition={{ type: 'spring', stiffness: 340, damping: 36 }}
                className="fixed inset-y-0 right-0 z-50 flex w-[min(34rem,100vw)] flex-col border-l bg-sheet shadow-[var(--shadow-pop)]"
              >
                <div className="flex items-start justify-between gap-4 border-b px-6 py-5">
                  <div>
                    <Dialog.Title className="text-xl font-semibold">New ticket</Dialog.Title>
                    <Dialog.Description className="mt-1 text-sm text-ink-soft">
                      Paste a customer message. The copilot triages it, searches the help articles and drafts a reply
                      for you to check.
                    </Dialog.Description>
                  </div>
                  <Dialog.Close className="-mr-2 grid size-8 shrink-0 place-items-center rounded-md text-ink-soft hover:bg-accent hover:text-ink">
                    <X className="size-4" />
                    <span className="sr-only">Close</span>
                  </Dialog.Close>
                </div>
                <motion.div
                  className="flex-1 overflow-y-auto px-6 py-6"
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.12, duration: 0.35 }}
                >
                  <NewTicketForm
                    bare
                    onCancel={() => onOpenChange(false)}
                    onCreated={() => {
                      onOpenChange(false)
                      reload()
                    }}
                  />
                </motion.div>
              </motion.div>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  )
}
