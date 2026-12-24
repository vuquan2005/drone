import { fileURLToPath } from 'node:url'

export default {
  server: {
    allowedHosts: ['slidev.vuquan.id.vn'],
    fs: {
      allow: [
        fileURLToPath(new URL('.', import.meta.url)),
        fileURLToPath(new URL('../report/figures', import.meta.url)),
      ],
    },
  },
}
