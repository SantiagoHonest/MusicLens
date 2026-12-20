import { Dialog } from 'quasar'

/** Ask before a destructive action. Resolves to true only on explicit confirmation. */
export function confirmAction(title: string, message: string, action: string): Promise<boolean> {
  return new Promise((resolve) => {
    Dialog.create({
      title, message, persistent: false, class: 'dialog confirm',
      ok: { label: action, unelevated: true, noCaps: true, class: 'btn danger' },
      cancel: { label: 'Cancelar', flat: true, noCaps: true, class: 'btn quiet' },
    }).onOk(() => resolve(true)).onCancel(() => resolve(false)).onDismiss(() => resolve(false))
  })
}
