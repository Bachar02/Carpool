/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Resolved and validated in vite.config.ts; never undefined at runtime. */
  readonly VITE_API_MODE: 'http' | 'mock';
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
