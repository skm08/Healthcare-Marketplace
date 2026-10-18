import js from '@eslint/js';
import tseslint from 'typescript-eslint';
import hooks from 'eslint-plugin-react-hooks';
export default tseslint.config({ignores:['.tools','dist','node_modules','playwright-report','test-results']},js.configs.recommended,...tseslint.configs.recommended,{files:['**/*.{ts,tsx}'],plugins:{'react-hooks':hooks},rules:{'react-hooks/rules-of-hooks':'error','@typescript-eslint/no-explicit-any':'error'},languageOptions:{globals:{document:'readonly',window:'readonly',fetch:'readonly',FormData:'readonly',URLSearchParams:'readonly',File:'readonly',console:'readonly',process:'readonly',AbortSignal:'readonly'}}});

