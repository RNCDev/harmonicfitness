// The hooks' two rules alone: hooks called in order, and an effect's or callback's dependencies listed in full. Style
// is the stylesheet tests' and TypeScript's job (theme.test.ts, layers.test.ts, tsc), so nothing else is checked here.
import parser from "@typescript-eslint/parser";
import hooks from "eslint-plugin-react-hooks";

export default [
  {
    files: ["src/**/*.{ts,tsx}"],
    languageOptions: { parser, parserOptions: { ecmaFeatures: { jsx: true } } },
    plugins: { "react-hooks": hooks },
    rules: { "react-hooks/rules-of-hooks": "error", "react-hooks/exhaustive-deps": "error" },
  },
];
