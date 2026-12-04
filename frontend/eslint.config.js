import js from '@eslint/js';
import prettier from 'eslint-config-prettier';
import { defineConfig, globalIgnores } from 'eslint/config';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import tseslint from 'typescript-eslint';
import {
  noClientArithmeticFiles,
  noClientArithmeticIgnores,
  noClientArithmeticRules,
} from './eslint/no-client-arithmetic.js';

export default defineConfig([
  globalIgnores(['dist/', 'coverage/', 'src/api/generated/']),
  {
    linterOptions: { reportUnusedDisableDirectives: 'error' },
  },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    files: ['src/**/*.{ts,tsx}'],
    extends: [reactHooks.configs.flat['recommended-latest']],
    languageOptions: { globals: globals.browser },
  },
  {
    files: ['*.{js,ts}', 'scripts/**/*.mjs', 'eslint/**/*.{js,ts}'],
    languageOptions: { globals: globals.node },
  },
  {
    // Plan §7: no client-side business arithmetic (see eslint/no-client-arithmetic.js).
    files: noClientArithmeticFiles,
    ignores: noClientArithmeticIgnores,
    rules: noClientArithmeticRules,
  },
  prettier,
]);
